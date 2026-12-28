"""Offline tests: the InfoTrie API is replaced by a mock transport.

The canned answers reproduce the shapes the production API returned on 2026-12-28, except
the article item, whose shape the public API description does not give.
"""

import inspect
import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app as backend  # noqa: E402

WIDGETS = json.loads((ROOT / "widgets.json").read_text(encoding="utf-8"))
APPS = json.loads((ROOT / "apps.json").read_text(encoding="utf-8"))

FORECAST = {
    "itrieId": "c_84", "name": "Apple Inc", "target": "sentiment", "model": "naive", "asOf": "2026-12-24",
    "history": [{"date": "2026-12-23", "value": 5.5}, {"date": "2026-12-24", "value": 5.4}],
    "points": [{"date": "2026-12-25", "horizon": 1, "q05": 5.1, "q25": 5.3, "q50": 5.4, "q75": 5.6, "q95": 5.8}],
    "backtest": {"origins": 5, "pinball": 0.1, "baselinePinball": 0.12, "skill": 0.167, "coverage50": 0.6, "coverage90": 1},
}
NOWCASTS = [
    {"key": "us-cpi", "country": "US", "target": "Inflation Rate|mom", "indicators": ["PPI|mom", "Import Prices|mom"], "frequency": "monthly"},
    {"key": "fr-gdp", "country": "FR", "target": "GDP Growth Rate|qoq", "indicators": ["Industrial Production|mom"], "frequency": "quarterly"},
]


def upstream(request: httpx.Request) -> httpx.Response:
    seen.append(request)
    if request.headers.get("x-api-key") != "itk_live_test":
        return httpx.Response(401, json={"message": "No API key found in request"})
    path = request.url.path
    q = request.url.params
    if path == "/api/companies/search":
        if q["q"] == "nothing":
            return httpx.Response(200, json={"query": "nothing", "results": []})
        return httpx.Response(200, json={"query": q["q"], "results": [
            {"ticker": "AAPL:AV", "name": "Apple Inc", "nameid": "c_84"},
            {"ticker": "AAPL:US", "name": "Apple Inc", "nameid": "c_84"},
        ]})
    if path == "/api/news/sentiment_history":
        if q["nameid"].startswith("in_"):
            return httpx.Response(200, json={"data": [{"name": "S&P 500", "sentiment_data": [
                {"date": "23-12-2026", "sentiment": 5.1, "high": 6, "low": 4, "buzz": 1.2, "volume": 40},
            ]}]})
        return httpx.Response(200, json={"data": [{"name": "Apple Inc", "sentiment": [
            {"date": "25-12-2026", "sentiment": None, "high": None, "low": None, "buzz": None, "volume": None},
            {"date": "24-12-2026", "sentiment": 5.5, "high": 5.5, "low": 5.5, "buzz": 0, "volume": 0, "no_articles": True},
            {"date": "23-12-2026", "sentiment": 6.2, "high": 7.0, "low": 5.0, "buzz": 1.4, "volume": 12},
        ]}]})
    if path == "/api/forecasts/companies/c_84":
        return httpx.Response(200, json=FORECAST)
    if path == "/api/news/articles":
        return httpx.Response(200, json={"opSuccess": True, "name": "Apple Inc", "data": [
            {"title": "Apple ships", "teaser": "A teaser.", "url": "https://example.com/a", "sentiment": 6.1,
             "relevance": 80, "source": "example.com", "published_at": "2026-12-23T10:00:00Z"},
        ]})
    if path == "/api/forecasts/nowcasts":
        return httpx.Response(200, json=NOWCASTS)
    if path == "/api/forecasts/nowcasts/us-cpi":
        return httpx.Response(200, json={
            "key": "us-cpi", "target": "Inflation Rate|mom", "quarter": "2026-12", "asOf": "2026-12-24", "model": "bridge",
            "q05": 0.1, "q25": 0.2, "q50": 0.25, "q75": 0.3, "q95": 0.4, "sentimentUsed": False,
            "contributions": [{"indicator": "PPI|mom", "estimate": 0.12, "slope": 0.4, "monthsKnown": 1}],
        })
    if path == "/api/forecasts/nowcasts/us-gdp":
        return httpx.Response(422, text="Not enough published quarters to evaluate a nowcast")
    return httpx.Response(404, text="not found")


seen: list[httpx.Request] = []


@pytest.fixture()
def client():
    seen.clear()
    backend.app.state.http = httpx.AsyncClient(
        base_url="https://api.infotrie.test", transport=httpx.MockTransport(upstream)
    )
    return TestClient(backend.app, headers={"X-API-Key": "itk_live_test"})


def test_manifests_are_consistent():
    routes = {r.path: r.endpoint for r in backend.app.routes if hasattr(r, "endpoint")}
    for wid, w in WIDGETS.items():
        assert w["name"] and w["description"]
        assert w["gridData"]["w"] <= 40 and w["gridData"]["h"] <= 100
        endpoint = routes["/" + w["endpoint"]]
        accepted = set(inspect.signature(endpoint).parameters) - {"request"}
        declared = {p["paramName"] for p in w.get("params", [])}
        assert declared <= accepted, f"{wid}: {declared - accepted} is not read by /{w['endpoint']}"
        for p in w.get("params", []):
            if "optionsEndpoint" in p:
                assert "/" + p["optionsEndpoint"] in routes
    for app_def in APPS:
        for tab in app_def["tabs"].values():
            for item in tab["layout"]:
                assert item["i"] in WIDGETS
                assert item["x"] + item["w"] <= 40
        for group in app_def["groups"]:
            for wid in group["widgetIds"]:
                assert group["paramName"] in {p["paramName"] for p in WIDGETS[wid]["params"]}


def test_manifests_are_served(client):
    assert client.get("/widgets.json").json() == WIDGETS
    assert client.get("/apps.json").json() == APPS


def test_sentiment_history_by_ticker(client):
    rows = client.get("/sentiment_history", params={"entity": "AAPL"}).json()
    assert [r["date"] for r in rows] == ["2026-12-23", "2026-12-24"]  # ISO, oldest first, null day dropped
    assert rows[1]["no_articles"] is True and rows[0]["no_articles"] is False
    call = next(r for r in seen if r.url.path == "/api/news/sentiment_history")
    assert call.url.params["nameid"] == "c_84"
    assert call.url.params["timezone"] == "America/New_York"


def test_sentiment_history_by_index_id_skips_the_search(client):
    rows = client.get("/sentiment_history", params={"entity": "in_9"}).json()
    assert rows[0]["name"] == "S&P 500" and rows[0]["date"] == "2026-12-23"
    assert all(r.url.path != "/api/companies/search" for r in seen)
    assert "timezone" not in seen[0].url.params


def test_forecast_rows_and_backtest(client):
    rows = client.get("/sentiment_forecast", params={"entity": "c_84", "horizon": 1}).json()
    assert [r["kind"] for r in rows] == ["observed", "observed", "forecast"]
    assert rows[-1]["q50"] == 5.4
    metrics = client.get("/sentiment_forecast_backtest", params={"entity": "c_84"}).json()
    assert metrics[0]["value"] == "naive" and metrics[1]["value"] == "0.167"
    assert all(isinstance(v, str) for m in metrics for v in m.values())


def test_forecast_refuses_what_is_not_a_company(client):
    assert client.get("/sentiment_forecast", params={"entity": "in_9"}).status_code == 400
    assert client.get("/sentiment_forecast", params={"entity": "c_84", "horizon": 11}).status_code == 422


def test_news_feed(client):
    item = client.get("/news", params={"entity": "AAPL"}).json()[0]
    assert item["title"] == "Apple ships" and item["author"] == "example.com"
    assert "https://example.com/a" in item["body"] and "Sentiment: 6.1" in item["body"]


def test_nowcasts(client):
    assert [r["key"] for r in client.get("/nowcasts", params={"country": "fr"}).json()] == ["fr-gdp"]
    assert client.get("/nowcast_options").json()[0] == {"label": "US · Inflation Rate|mom", "value": "us-cpi"}
    metrics = client.get("/nowcast", params={"key": "us-cpi"}).json()
    assert metrics[0] == {"label": "Inflation Rate|mom · 2026-12", "value": "0.25", "delta": "median"}
    assert metrics[1]["value"] == "0.10 to 0.40"
    assert client.get("/nowcast_contributions", params={"key": "us-cpi"}).json()[0]["months_known"] == 1


def test_upstream_refusals_pass_through(client):
    r = client.get("/nowcast", params={"key": "us-gdp"})
    assert r.status_code == 422 and "Not enough published quarters" in r.json()["detail"]
    assert client.get("/sentiment_history", params={"entity": "nothing"}).status_code == 404
    assert client.get("/nowcast", params={"key": "../admin"}).status_code == 400


def test_key_is_required_and_only_forwarded(client, monkeypatch):
    monkeypatch.setattr(backend, "FALLBACK_KEY", "")
    assert client.get("/nowcasts", headers={"X-API-Key": ""}).status_code == 401
    assert seen == []
    assert client.get("/nowcasts", headers={"X-API-Key": "wrong"}).status_code == 401
    assert seen[0].headers["x-api-key"] == "wrong"
