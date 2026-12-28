"""InfoTrie data backend for FINOS Workspace (formerly OpenBB Workspace).

A thin adapter: it serves `widgets.json` and `apps.json`, and one endpoint per widget that
reads the InfoTrie API and reshapes the answer for the widget. It stores nothing and holds
no key of its own: each request carries the user's InfoTrie key in `X-API-Key`, the
credential the user gives the connection in the Workspace, and the adapter passes it on to
`api.infotrie.com` only.

The Workspace has no built-in table or chart type, so every widget but the news feed is an
`html` widget: the plain request answers with a page, and `raw=true` with the rows behind it,
which is what the Workspace's Agent reads.

Prototype. See README.md for what was and was not tested.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse

import render

HERE = Path(__file__).parent
API_BASE = os.environ.get("INFOTRIE_API_BASE", "https://api.infotrie.com").rstrip("/")
# Local development only: used when a request carries no X-API-Key header.
FALLBACK_KEY = os.environ.get("INFOTRIE_API_KEY", "")

NAMEID = re.compile(r"^(c|in|cm|cr|fx)_[A-Za-z0-9]{1,12}$")
COMPANY_ID = re.compile(r"^c_[0-9]{1,9}$")
NOWCAST_KEY = re.compile(r"^[a-z0-9-]{1,40}$")

app = FastAPI(title="InfoTrie for FINOS Workspace", version="0.1.0")
# Tests replace this with a client on a mock transport.
app.state.http = None


def _client() -> httpx.AsyncClient:
    if app.state.http is None:
        app.state.http = httpx.AsyncClient(base_url=API_BASE, timeout=30.0)
    return app.state.http


async def infotrie(request: Request, path: str, params: dict[str, Any] | None = None) -> Any:
    """GET one InfoTrie API route with the caller's key; pass refusals through as they are."""
    key = request.headers.get("x-api-key") or FALLBACK_KEY
    if not key:
        raise HTTPException(401, "Give this connection your InfoTrie API key: key X-API-Key, location Header.")
    clean = {k: v for k, v in (params or {}).items() if v not in (None, "")}
    try:
        resp = await _client().get(path, params=clean, headers={"X-API-Key": key})
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"InfoTrie API unreachable: {type(exc).__name__}") from exc
    if resp.status_code >= 400:
        try:
            body = resp.json()
            message = body.get("message") or body.get("detail") or body.get("error") or resp.text
        except (ValueError, AttributeError):
            message = resp.text
        raise HTTPException(resp.status_code, f"InfoTrie API: {str(message)[:300]}")
    return resp.json()


async def resolve(request: Request, entity: str) -> str:
    """An InfoTrie id (c_84, in_9...) as given, or the id of the first listing a search finds."""
    entity = entity.strip()
    if NAMEID.match(entity):
        return entity
    if not 2 <= len(entity) <= 100:
        raise HTTPException(400, "Give a ticker, a company name or an InfoTrie id such as c_84.")
    # The route the InfoTrie MCP server's company_search uses. The newer listings search,
    # /api/companies/search, answered no result for any query on 2026-12-28.
    found = await infotrie(request, "/api/idata/search_company", {"query": entity})
    results = [r for r in found.get("Result") or [] if r.get("nameid")]
    if not results:
        raise HTTPException(404, f"No InfoTrie company matches '{entity}'.")
    exact = [r for r in results if (r.get("ticker") or "").split(":")[0].upper() == entity.upper()]
    return (exact or results)[0]["nameid"]


def iso_day(value: str | None) -> str | None:
    """The sentiment route writes days as dd-MM-yyyy; widgets want yyyy-MM-dd."""
    if not value:
        return None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return value


def fmt(value: Any, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def view(raw: bool, rows: list[dict[str, Any]], theme: str, body: str) -> Any:
    """The rows for `raw=true` (the Agent, and the card's rows button); the page otherwise."""
    return rows if raw else HTMLResponse(render.page(theme, body))


# --- What the Workspace reads first -------------------------------------------------------


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "InfoTrie for FINOS Workspace", "widgets": "/widgets.json", "apps": "/apps.json"}


@app.get("/widgets.json")
def widgets() -> JSONResponse:
    return JSONResponse(json.loads((HERE / "widgets.json").read_text(encoding="utf-8")))


@app.get("/apps.json")
def apps() -> JSONResponse:
    return JSONResponse(json.loads((HERE / "apps.json").read_text(encoding="utf-8")))


# --- Sentiment ----------------------------------------------------------------------------


@app.get("/sentiment_history", response_model=None)
async def sentiment_history(
    request: Request,
    entity: str = Query("AAPL"),
    start_date: date | None = None,
    end_date: date | None = None,
    theme: str = "dark",
    raw: bool = False,
) -> Any:
    """Daily news sentiment of one entity, oldest first. Days not yet computed are left out."""
    nameid = await resolve(request, entity)
    end = end_date or date.today()
    start = start_date or end - timedelta(days=90)
    body = await infotrie(
        request,
        "/api/news/sentiment_history",
        {
            "nameid": nameid,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            # The only day boundary rebuilt daily for companies.
            "timezone": "America/New_York" if nameid.startswith("c_") else None,
        },
    )
    rows = []
    for series in body.get("data", []):
        for point in series.get("sentiment") or series.get("sentiment_data") or []:
            if point.get("sentiment") is None:
                continue
            rows.append(
                {
                    "date": iso_day(point.get("date")),
                    "name": series.get("name"),
                    "sentiment": point.get("sentiment"),
                    "high": point.get("high"),
                    "low": point.get("low"),
                    "buzz": point.get("buzz"),
                    "volume": point.get("volume"),
                    # No article that day: the value is neutral by convention, not neutral news.
                    "no_articles": bool(point.get("no_articles")),
                }
            )
    rows.sort(key=lambda r: r["date"] or "")
    if raw:
        return rows
    if not rows:
        return view(raw, rows, theme, render.note(f"No sentiment published for {entity} between {start} and {end}."))
    points = [
        {
            "date": r["date"],
            "value": r["sentiment"],
            "low": r["low"],
            "high": r["high"],
            "tip": f"{r['date']}: {fmt(r['sentiment'])} (low {fmt(r['low'])}, high {fmt(r['high'])}), "
            + ("no article" if r["no_articles"] else f"{r['volume']} articles"),
        }
        for r in rows
    ]
    name = rows[-1]["name"] or entity
    empty = sum(1 for r in rows if r["no_articles"])
    caption = f"{name}: daily news sentiment, with the day's low to high as a band."
    if empty:
        caption += f" {empty} of {len(rows)} days had no article and read neutral by convention."
    chart = render.line_chart(theme, points, label=f"Daily news sentiment of {name}")
    return view(raw, rows, theme, chart + render.note(caption))


async def _forecast(request: Request, entity: str, target: str, horizon: int) -> dict[str, Any]:
    nameid = await resolve(request, entity)
    if not COMPANY_ID.match(nameid):
        raise HTTPException(400, "This forecast is served for companies (ids starting with c_).")
    return await infotrie(
        request, f"/api/forecasts/companies/{nameid}", {"target": target, "horizon": horizon}
    )


@app.get("/sentiment_forecast", response_model=None)
async def sentiment_forecast(
    request: Request,
    entity: str = Query("AAPL"),
    target: str = Query("sentiment", pattern="^(sentiment|buzz)$"),
    horizon: int = Query(10, ge=1, le=10),
    theme: str = "dark",
    raw: bool = False,
) -> Any:
    """Recent history, then the quantiles of each day ahead."""
    body = await _forecast(request, entity, target, horizon)
    rows = [
        {"date": h.get("date"), "kind": "observed", "value": h.get("value")}
        for h in body.get("history", [])
    ]
    rows += [
        {
            "date": p.get("date"),
            "kind": "forecast",
            "q05": p.get("q05"),
            "q25": p.get("q25"),
            "q50": p.get("q50"),
            "q75": p.get("q75"),
            "q95": p.get("q95"),
        }
        for p in body.get("points", [])
    ]
    if raw:
        return rows
    observed = [r for r in rows if r["kind"] == "observed"]
    points = [{"date": r["date"], "value": r["value"], "tip": f"{r['date']}: {fmt(r['value'])} observed"} for r in observed]
    points += [
        {
            "date": r["date"],
            "value": r["q50"],
            "low": r["q05"],
            "high": r["q95"],
            "tip": f"{r['date']}: median {fmt(r['q50'])}, 90 % interval {fmt(r['q05'])} to {fmt(r['q95'])}",
        }
        for r in rows
        if r["kind"] == "forecast"
    ]
    name = body.get("name") or entity
    chart = render.line_chart(theme, points, label=f"{target} forecast of {name}", dashed_from=len(observed))
    caption = (
        f"{name}: observed {target}, then the forecast median (dashed) and its 90 % interval (band). "
        f"Model served: {body.get('model', 'n/a')}, as of {body.get('asOf', 'n/a')}. "
        "A statistical estimate of news sentiment, not of price."
    )
    return view(raw, rows, theme, chart + render.note(caption))


@app.get("/sentiment_forecast_backtest", response_model=None)
async def sentiment_forecast_backtest(
    request: Request,
    entity: str = Query("AAPL"),
    target: str = Query("sentiment", pattern="^(sentiment|buzz)$"),
    theme: str = "dark",
    raw: bool = False,
) -> Any:
    """How the model served did on its rolling-origin backtest, against the naive baseline."""
    body = await _forecast(request, entity, target, 1)
    bt = body.get("backtest") or {}
    rows = [
        {"label": "Model served", "value": str(body.get("model", "n/a")), "delta": f"as of {body.get('asOf', 'n/a')}"},
        {"label": "Skill vs naive", "value": fmt(bt.get("skill"), 3), "delta": f"{bt.get('origins', 0)} origins"},
        {"label": "Coverage of the 50 % band", "value": fmt(bt.get("coverage50")), "delta": "target 0.50"},
        {"label": "Coverage of the 90 % band", "value": fmt(bt.get("coverage90")), "delta": "target 0.90"},
    ]
    return view(raw, rows, theme, render.cards(rows))


@app.get("/news")
async def news(
    request: Request,
    entity: str = Query("AAPL"),
    days: int = Query(30, ge=1, le=365),
    count: int = Query(20, ge=1, le=50),
) -> list[dict[str, Any]]:
    """Latest articles about one entity, as a news feed."""
    nameid = await resolve(request, entity)
    body = await infotrie(
        request, "/api/news/articles", {"class_nameid": nameid, "offset": days, "count": count}
    )
    items = body.get("data", []) if isinstance(body, dict) else body
    feed = []
    for a in items or []:
        # The route's item schema is not in the public API description: read it tolerantly.
        url = a.get("url") or a.get("link") or ""
        teaser = a.get("teaser") or a.get("summary") or ""
        sentiment = a.get("sentiment")
        notes = [f"Sentiment: {sentiment}"] if sentiment is not None else []
        if a.get("relevance") is not None:
            notes.append(f"relevance: {a['relevance']}")
        if url:
            notes.append(f"[Read the article]({url})")
        feed.append(
            {
                "title": a.get("title") or "(untitled)",
                "date": a.get("published_at") or a.get("publishedAt") or a.get("date") or a.get("timestamp_utc") or "",
                "author": a.get("source") or a.get("domain") or "",
                "excerpt": teaser,
                "body": "\n\n".join(x for x in (teaser, " · ".join(notes)) if x),
            }
        )
    return feed


# --- Macro nowcasts -----------------------------------------------------------------------


@app.get("/nowcasts", response_model=None)
async def nowcasts(
    request: Request, country: str = Query("", max_length=3), theme: str = "dark", raw: bool = False
) -> Any:
    """The nowcasts served, optionally for one country."""
    body = await infotrie(request, "/api/forecasts/nowcasts")
    rows = [
        {
            "key": n.get("key"),
            "country": n.get("country"),
            "target": n.get("target"),
            "frequency": n.get("frequency"),
            "indicators": ", ".join(n.get("indicators") or []),
        }
        for n in body
    ]
    if country:
        rows = [r for r in rows if (r["country"] or "").upper() == country.upper()]
    columns = [("key", "Key"), ("country", "Country"), ("target", "Target"), ("frequency", "Frequency"), ("indicators", "Indicators")]
    return view(raw, rows, theme, render.table(rows, columns))


@app.get("/nowcast_options")
async def nowcast_options(request: Request) -> list[dict[str, str]]:
    """Drop-down values for the nowcast widgets."""
    body = await infotrie(request, "/api/forecasts/nowcasts")
    return [{"label": f"{n.get('country')} · {n.get('target')}", "value": n.get("key")} for n in body]


@app.get("/nowcast", response_model=None)
async def nowcast(request: Request, key: str = Query("us-cpi"), theme: str = "dark", raw: bool = False) -> Any:
    """The nowcast of the period not yet published: median and 90 % interval."""
    if not NOWCAST_KEY.match(key):
        raise HTTPException(400, "Unknown nowcast key.")
    body = await infotrie(request, f"/api/forecasts/nowcasts/{key}")
    period = body.get("quarter") or "n/a"
    rows = [
        {"label": f"{body.get('target', key)} · {period}", "value": fmt(body.get("q50")), "delta": "median"},
        {"label": "90 % interval", "value": f"{fmt(body.get('q05'))} to {fmt(body.get('q95'))}", "delta": f"as of {body.get('asOf', 'n/a')}"},
        {"label": "Model served", "value": str(body.get("model", "n/a")), "delta": "with news sentiment" if body.get("sentimentUsed") else "without news sentiment"},
    ]
    return view(raw, rows, theme, render.cards(rows))


@app.get("/nowcast_contributions", response_model=None)
async def nowcast_contributions(
    request: Request, key: str = Query("us-cpi"), theme: str = "dark", raw: bool = False
) -> Any:
    """What each indicator adds to the nowcast."""
    if not NOWCAST_KEY.match(key):
        raise HTTPException(400, "Unknown nowcast key.")
    body = await infotrie(request, f"/api/forecasts/nowcasts/{key}")
    rows = [
        {
            "indicator": c.get("indicator"),
            "estimate": c.get("estimate"),
            "slope": c.get("slope"),
            "months_known": c.get("monthsKnown"),
        }
        for c in body.get("contributions") or []
    ]
    columns = [("indicator", "Indicator"), ("estimate", "Estimate"), ("slope", "Slope"), ("months_known", "Months known")]
    return view(raw, rows, theme, render.table(rows, columns))
