"""HTML documents for the `html` widgets: a themed page, cards, a table and a line chart.

FINOS Workspace has no built-in table or chart type: a backend draws them as HTML, in a
sandboxed frame, and offers the rows behind them with `raw=true`. Everything here is plain
HTML and SVG, with no script, and every value from the API is escaped.
"""

from __future__ import annotations

from html import escape
from typing import Any, Sequence

# The surfaces and inks of the Workspace's own themes (its reference backend uses the same),
# so a widget sits flush in the dashboard; one series colour, checked for contrast on each.
PALETTES = {
    "dark": {"surface": "#0b2432", "card": "#12313f", "text": "#e7f2f8", "muted": "#9db4c0", "grid": "#24475a", "series": "#338ced"},
    "light": {"surface": "#ffffff", "card": "#f2f6f8", "text": "#1a3248", "muted": "#5a7282", "grid": "#dbe6ec", "series": "#257de0"},
}


def page(theme: str, body: str) -> str:
    c = PALETTES.get(theme, PALETTES["dark"])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  html, body {{ height: 100%; }}
  body {{ margin: 0; padding: 12px 16px; box-sizing: border-box; display: flex; flex-direction: column; background: {c["surface"]}; color: {c["text"]}; font: 13px/1.4 system-ui, sans-serif; }}
  .muted {{ color: {c["muted"]}; font-size: 12px; }}
  p.muted {{ margin: 8px 0 0; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; }}
  .card {{ background: {c["card"]}; border-radius: 8px; padding: 10px 12px; }}
  .value {{ font-size: 20px; font-weight: 600; margin: 2px 0; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border-bottom: 1px solid {c["grid"]}; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ color: {c["muted"]}; font-weight: 500; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  svg {{ display: block; width: 100%; flex: 1 1 0; min-height: 0; }}
  svg text {{ fill: {c["muted"]}; font: 11px system-ui, sans-serif; }}
  svg text.end {{ fill: {c["text"]}; font-weight: 600; }}
  .hit:hover {{ fill: {c["text"]}; fill-opacity: 0.08; }}
</style>
</head>
<body>{body}</body>
</html>"""


def note(text: str) -> str:
    return f'<p class="muted">{escape(text)}</p>'


def cards(items: Sequence[dict[str, str]]) -> str:
    """One card per item: label, value, delta."""
    out = []
    for item in items:
        out.append(
            '<div class="card">'
            f'<div class="muted">{escape(item["label"])}</div>'
            f'<div class="value">{escape(item["value"])}</div>'
            f'<div class="muted">{escape(item.get("delta", ""))}</div>'
            "</div>"
        )
    return f'<div class="cards">{"".join(out)}</div>'


def table(rows: Sequence[dict[str, Any]], columns: Sequence[tuple[str, str]], digits: int = 3) -> str:
    """`columns` is (field, header); numbers are right-aligned."""
    if not rows:
        return note("No row.")
    numeric = {f for f, _ in columns if all(isinstance(r.get(f), (int, float)) and not isinstance(r.get(f), bool) for r in rows)}
    head = "".join(f'<th class="{"num" if f in numeric else ""}">{escape(h)}</th>' for f, h in columns)
    body = []
    for r in rows:
        cells = []
        for f, _ in columns:
            v = r.get(f)
            if f in numeric:
                text = f"{v:.{digits}f}" if isinstance(v, float) else str(v)
                cells.append(f'<td class="num">{text}</td>')
            else:
                cells.append(f"<td>{escape('' if v is None else str(v))}</td>")
        body.append(f"<tr>{''.join(cells)}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def line_chart(
    theme: str,
    points: Sequence[dict[str, Any]],
    *,
    label: str,
    dashed_from: int | None = None,
) -> str:
    """One series over days, with an optional band.

    Each point is {"date", "value", "low"?, "high"?, "tip"}. From index `dashed_from` on,
    the line is dashed (a forecast). Hovering a day shows its `tip`.
    """
    pts = [p for p in points if p.get("value") is not None]
    if len(pts) < 2:
        return note("Not enough days to draw a line.")
    c = PALETTES.get(theme, PALETTES["dark"])
    w, h, left, right, top, bottom = 520, 230, 40, 46, 10, 24
    values = [v for p in pts for v in (p["value"], p.get("low"), p.get("high")) if v is not None]
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        lo, hi = lo - 0.5, hi + 0.5
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    n = len(pts)

    def x(i: int) -> float:
        return left + (w - left - right) * i / (n - 1)

    def y(v: float) -> float:
        return top + (h - top - bottom) * (hi - v) / (hi - lo)

    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(label)}">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        out.append(f'<line x1="{left}" x2="{w - right}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{c["grid"]}" stroke-width="1"/>')
        out.append(f'<text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.2f}</text>')
    for i in sorted({0, (n - 1) // 2, n - 1}):
        anchor = "start" if i == 0 else "end" if i == n - 1 else "middle"
        out.append(f'<text x="{x(i):.1f}" y="{h - 8}" text-anchor="{anchor}">{escape(str(pts[i]["date"]))}</text>')

    band = [(i, p) for i, p in enumerate(pts) if p.get("low") is not None and p.get("high") is not None]
    if len(band) >= 2:
        upper = " ".join(f"{x(i):.1f},{y(p['high']):.1f}" for i, p in band)
        lower = " ".join(f"{x(i):.1f},{y(p['low']):.1f}" for i, p in reversed(band))
        out.append(f'<polygon points="{upper} {lower}" fill="{c["series"]}" fill-opacity="0.18"/>')

    split = n if dashed_from is None else max(1, min(dashed_from, n))
    solid = " ".join(f"{x(i):.1f},{y(p['value']):.1f}" for i, p in enumerate(pts[:split]))
    line = f'fill="none" stroke="{c["series"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"'
    if split >= 2:
        out.append(f"<polyline points=\"{solid}\" {line}/>")
    if split < n:
        dashed = " ".join(f"{x(i):.1f},{y(pts[i]['value']):.1f}" for i in range(split - 1, n))
        out.append(f'<polyline points="{dashed}" {line} stroke-dasharray="5 4"/>')
    last = pts[-1]
    out.append(f'<circle cx="{x(n - 1):.1f}" cy="{y(last["value"]):.1f}" r="4" fill="{c["series"]}" stroke="{c["surface"]}" stroke-width="2"/>')
    out.append(f'<text class="end" x="{x(n - 1) + 8:.1f}" y="{y(last["value"]) + 4:.1f}">{last["value"]:.2f}</text>')

    step = (w - left - right) / (n - 1)
    for i, p in enumerate(pts):
        out.append(
            f'<rect class="hit" x="{x(i) - step / 2:.1f}" y="{top}" width="{step:.1f}" height="{h - top - bottom}" fill="transparent">'
            f"<title>{escape(str(p.get('tip', '')))}</title></rect>"
        )
    out.append("</svg>")
    return "".join(out)
