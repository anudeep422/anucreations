"""Concept library (Investopedia-style) for the public site — education only.

Each concept is a Markdown file in content/concepts/<slug>.md with YAML front matter:
    title, category, summary, takeaways[list], formula (markdown, optional), chart (optional key),
    related[list of slugs], faq[list of {q, a}], tests (markdown, optional)
The body (Markdown) holds the sections. Charts are drawn from real NIFTY 50 daily data at build time,
so examples stay current.

    learn/concepts/index.html        A–Z index by category
    learn/concepts/<slug>.html       one page per concept
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import markdown
import numpy as np
import pandas as pd
import yaml

import diagrams as DG
import tested as TS

esc = html.escape
CONTENT = Path(__file__).resolve().parents[1] / "content" / "concepts"
CATEGORIES = ["Risk & money management", "Price levels", "Indicators", "Intraday concepts", "Testing & statistics"]
# category colour + icon (validated dark-mode categorical slots); used on cards, headers and tags
CAT_STYLE = {
    "Risk & money management": ("#eb6263", '<path d="M8 1.5l5.5 2v4.2c0 3.3-2.3 5.6-5.5 6.8-3.2-1.2-5.5-3.5-5.5-6.8V3.5z" fill="none" stroke="currentColor" stroke-width="1.6"/>'),
    "Price levels": ("#9887ef", '<path d="M2 4h12M2 8h12M2 12h12" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>'),
    "Indicators": ("#338ced", '<path d="M1.5 12l3.5-4 3 2.5 5.5-7" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'),
    "Intraday concepts": ("#e76624", '<circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 4.5V8l2.5 1.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>'),
    "Testing & statistics": ("#00a888", '<path d="M3 13V8M8 13V3M13 13V6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'),
}


def cat_icon(cat: str, size: int = 16) -> str:
    col, p = CAT_STYLE[cat]
    return f'<svg width="{size}" height="{size}" viewBox="0 0 16 16" aria-hidden="true" style="color:{col};flex:none">{p}</svg>'
C1, C2, C3 = "#338ced", "#e76624", "#00a888"   # validated categorical slots (dark): blue, orange, aqua
GOOD, BAD = "#338ced", "#eb6263"

CONCEPT_CSS = """
.prose{max-width:760px}.prose p{margin:12px 0}
.prose h2{margin-top:32px}
.prose table{margin:10px 0}.prose td,.prose th{white-space:normal}
.hero{border-radius:18px;padding:22px 22px 18px;margin:0 0 6px;border:1px solid var(--line);
background:linear-gradient(135deg,var(--cat-soft),rgba(30,41,59,.4) 60%)}
.chip-cat{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;letter-spacing:.04em;
text-transform:uppercase;padding:4px 10px;border-radius:999px;background:rgba(15,23,42,.6);border:1px solid var(--cat);color:var(--cat)}
.hero h1{margin:12px 0 6px}
.diagram{margin:18px 0;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px}
.diagram svg{display:block;width:100%;height:auto}
.diagram figcaption{color:var(--dim);font-size:13px;margin-top:6px;text-align:center}
.prose code{background:#0b1222;border:1px solid var(--line);border-radius:6px;padding:1px 6px;font-family:"JetBrains Mono",ui-monospace,monospace;font-size:13px}
.kicker{color:#c4b5fd;font-weight:700;font-size:13px;letter-spacing:.06em;text-transform:uppercase}
.lede{font-size:clamp(18px,3vw,21px);line-height:1.5;margin:8px 0 16px}
.simple{background:var(--card);border-left:4px solid var(--primary);border-radius:0 14px 14px 0;padding:14px 18px;margin:16px 0;font-size:17px;line-height:1.6}
.simple > b{display:block;color:#c4b5fd;font-size:13px;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px}
.takeaways{background:rgba(139,92,246,.08);border:1px solid rgba(139,92,246,.4);border-radius:14px;padding:12px 18px;margin:16px 0}
.takeaways h2{margin:4px 0 6px;font-size:16px}
.formula{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 18px;margin:16px 0}
.formula h2{margin:4px 0 6px;font-size:16px}
.tests{background:rgba(51,140,237,.08);border:1px solid rgba(51,140,237,.35);border-radius:14px;padding:12px 18px;margin:16px 0}
.tests h2{margin:4px 0 6px;font-size:16px}
.viz{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin:16px 0}
.viz h3{margin:0 0 2px}.viz p.muted{font-size:13px;margin:0 0 8px}
.viz svg{display:block;width:100%;height:auto}
.viz text{fill:var(--dim);font:11px Poppins,system-ui,sans-serif}
.viz .lab{fill:var(--text);font-weight:600}
.viz .grid-l{stroke:#2b3a52;stroke-width:1}.viz .ref{stroke:#64748b;stroke-width:1;stroke-dasharray:4 4}
.viz .hit{fill:transparent;cursor:crosshair}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--dim);margin:6px 0 0}
.legend i{display:inline-block;width:12px;height:3px;border-radius:2px;margin-right:6px;vertical-align:3px}
.related a{display:inline-block;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:5px 12px;
margin:4px 6px 4px 0;font-size:13px;text-decoration:none}
details.faq{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:8px 0}
details.faq summary{cursor:pointer;font-weight:600;color:var(--text)}
.cat h2{font-size:18px;margin:28px 0 10px}
.concepts{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
.concept-card{display:block;background:var(--card);border:1px solid var(--line);border-top:3px solid var(--cat);
border-radius:12px;padding:12px 14px;text-decoration:none;color:var(--text);transition:transform .15s,border-color .15s}
.concept-card:hover{transform:translateY(-2px)}
.cat-head{display:flex;align-items:center;gap:8px}
.concept-card:hover{border-color:var(--primary)}
.concept-card b{display:block;margin-bottom:2px}.concept-card span{color:var(--dim);font-size:13px}
.az{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}.az a{font-size:13px}
.tip{position:fixed;pointer-events:none;background:#0b1222;border:1px solid var(--line);color:var(--text);
font-size:12px;padding:6px 9px;border-radius:8px;opacity:0;transition:opacity .1s;z-index:9}
.reviewed{color:var(--dim);font-size:12px;margin-top:20px}
"""

TIP_JS = """<div class="tip" id="tip"></div><script>(function(){var t=document.getElementById('tip');
function show(el,x,y){t.textContent=el.getAttribute('data-tip');t.style.opacity=1;
t.style.left=Math.min(x+12,window.innerWidth-220)+'px';t.style.top=(y-36)+'px'}
document.querySelectorAll('[data-tip]').forEach(function(el){
el.addEventListener('mousemove',function(e){show(el,e.clientX,e.clientY)});
el.addEventListener('mouseleave',function(){t.style.opacity=0});
el.addEventListener('touchstart',function(e){var p=e.touches[0];show(el,p.clientX,p.clientY)},{passive:true});});})();</script>"""


# --------------------------------------------------------------------------- content

def load() -> list[dict]:
    out = []
    for f in sorted(CONTENT.glob("*.md")):
        raw = f.read_text()
        _, fm, body = raw.split("---", 2)
        meta = yaml.safe_load(fm)
        meta["slug"] = f.stem
        meta["body"] = body.strip()
        out.append(meta)
    slugs = {c["slug"] for c in out}
    for c in out:
        bad = [r for r in c.get("related", []) if r not in slugs]
        if bad:
            raise ValueError(f"{c['slug']}: unknown related {bad}")
        for t in c.get("takeaways", []):
            if not isinstance(t, str):
                raise ValueError(f"{c['slug']}: takeaway is not plain text (quote lines that contain ': '): {t}")
        for q in c.get("faq", []):
            if not (isinstance(q.get("q"), str) and isinstance(q.get("a"), str)):
                raise ValueError(f"{c['slug']}: FAQ entries need plain-text q and a: {q}")
        if c.get("category") not in CATEGORIES:
            raise ValueError(f"{c['slug']}: unknown category {c.get('category')}")
    return out


def md(text: str, breaks: bool = False) -> str:
    ext = ["tables", "sane_lists"] + (["nl2br"] if breaks else [])
    return markdown.markdown(text or "", extensions=ext)


# --------------------------------------------------------------------------- data + charts

def nifty_daily(srt) -> pd.DataFrame:
    """NIFTY daily OHLC from the exchange-based 1-minute history (accurate closes)."""
    b = srt.to_5min(srt.fetch_github_nifty(7))
    if b.empty:
        return pd.DataFrame()
    g = b.groupby("date")
    return pd.DataFrame({"Open": g.Open.first(), "High": g.High.max(), "Low": g.Low.min(), "Close": g.Close.last()})


def _ticks(lo, hi, n=5):
    span = hi - lo or 1
    step = 10 ** np.floor(np.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    v, out = np.floor(lo / step) * step, []
    while v <= hi + 1e-9:
        out.append(float(v))
        v += step
    return out


def line_chart(idx, series: list[tuple[str, pd.Series, str]], label: str, fmt=lambda v: f"{v:,.0f}",
               refs: list[tuple[float, str]] = (), ylim=None, H=300) -> str:
    """Multi-series line chart: direct end labels, reference lines, per-point hover targets."""
    W, L, R, T, B = 720, 56, 96, 12, 28
    vals = np.concatenate([s.values[~np.isnan(s.values)] for _, s, _ in series])
    lo, hi = (ylim if ylim else (float(vals.min()), float(vals.max())))
    pad = (hi - lo) * 0.06 if not ylim else 0
    lo, hi = lo - pad, hi + pad
    tk = [t for t in _ticks(lo, hi) if lo <= t <= hi]
    n = len(idx)
    sx = lambda i: L + i / max(n - 1, 1) * (W - L - R)  # noqa: E731
    sy = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    g = "".join(f'<line class="grid-l" x1="{L}" x2="{W-R}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/>'
                f'<text x="{L-6}" y="{sy(t)+4:.1f}" text-anchor="end">{fmt(t)}</text>' for t in tk)
    months = pd.Series(range(n), index=pd.DatetimeIndex(idx)).groupby(pd.DatetimeIndex(idx).to_period("M")).first()
    g += "".join(f'<text x="{sx(i):.1f}" y="{H-8}" text-anchor="middle">{p.strftime("%b")}</text>'
                 for p, i in list(months.items())[1:])
    g += "".join(f'<line class="ref" x1="{L}" x2="{W-R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}"/>'
                 f'<text x="{W-R+6}" y="{sy(v)+4:.1f}">{esc(t)}</text>' for v, t in refs)
    paths = ""
    for name, s, col in series:
        pts = [(sx(i), sy(v)) for i, v in enumerate(s.values) if not np.isnan(v)]
        if not pts:
            continue
        paths += f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round"/>'
        last = s.dropna()
        paths += (f'<text x="{W-R+6}" y="{sy(last.iloc[-1])+4:.1f}" class="lab" style="fill:{col}">'
                  f'{esc(name)} {fmt(last.iloc[-1])}</text>' if len(series) > 1 else "")
    # hover: one column per day with all series values
    hits = ""
    for i in range(n):
        d = pd.Timestamp(idx[i])
        parts = [f"{name} {fmt(s.iloc[i])}" for name, s, _ in series if not np.isnan(s.iloc[i])]
        x0 = sx(i) - (W - L - R) / max(n - 1, 1) / 2
        hits += (f'<rect class="hit" x="{x0:.1f}" y="{T}" width="{(W-L-R)/max(n-1,1):.2f}" height="{H-T-B}" '
                 f'data-tip="{d:%d %b %Y}: {esc(" · ".join(parts))}"/>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{g}{paths}{hits}</svg>'


def legend(items):
    return '<div class="legend">' + "".join(f'<span><i style="background:{c}"></i>{esc(n)}</span>' for n, _, c in items) + "</div>"


def charts(daily: pd.DataFrame) -> dict[str, str]:
    """Chart HTML by key, from the last ~120 NIFTY sessions."""
    if daily.empty or len(daily) < 80:
        return {}
    d = daily.copy()
    c = d.Close
    out = {}
    win = d.index[-120:]
    span = f"NIFTY 50, {win[0]:%d %b %Y} – {win[-1]:%d %b %Y}"

    sma20, sma50 = c.rolling(20).mean(), c.rolling(50).mean()
    s = [("NIFTY", c.loc[win], "#cbd5e1"), ("20-day SMA", sma20.loc[win], C1), ("50-day SMA", sma50.loc[win], C2)]
    out["moving-average"] = (f'<div class="viz"><h3>NIFTY with its 20- and 50-day moving averages</h3>'
                             f'<p class="muted">{span}. Hover or tap for daily values.</p>'
                             f'{line_chart(win, s, "NIFTY close with 20 and 50 day simple moving averages")}{legend(s)}</div>')

    delta = c.diff()
    up, dn = delta.clip(lower=0), -delta.clip(upper=0)
    rs = up.ewm(alpha=1 / 14, adjust=False).mean() / dn.ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + rs)
    out["rsi"] = (f'<div class="viz"><h3>NIFTY RSI (14)</h3><p class="muted">{span}. Dashed lines: 70 (overbought) and 30 (oversold). '
                  f'Latest: {rsi.iloc[-1]:.1f}.</p>'
                  f'{line_chart(win, [("RSI", rsi.loc[win], C1)], "NIFTY 14-day RSI", lambda v: f"{v:.0f}", [(70, "70"), (30, "30")], (0, 100), 240)}</div>')

    ema12, ema26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    sig = macd.ewm(span=9, adjust=False).mean()
    s = [("MACD", macd.loc[win], C1), ("Signal", sig.loc[win], C2)]
    out["macd"] = (f'<div class="viz"><h3>NIFTY MACD (12, 26, 9)</h3><p class="muted">{span}. MACD above its signal line = '
                   f'upward momentum building. Latest MACD {macd.iloc[-1]:,.0f} vs signal {sig.iloc[-1]:,.0f}.</p>'
                   f'{line_chart(win, s, "NIFTY MACD and signal line", lambda v: f"{v:,.0f}", [(0, "0")], None, 260)}{legend(s)}</div>')

    tr = pd.concat([d.High - d.Low, (d.High - c.shift()).abs(), (d.Low - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    out["atr"] = (f'<div class="viz"><h3>NIFTY ATR (14), in points</h3><p class="muted">{span}. Latest ATR '
                  f'{atr.iloc[-1]:,.0f} points ≈ {atr.iloc[-1] / c.iloc[-1] * 100:.2f}% of the index.</p>'
                  f'{line_chart(win, [("ATR", atr.loc[win], C1)], "NIFTY 14-day average true range", lambda v: f"{v:,.0f}", (), None, 240)}</div>')

    peak = c.cummax()
    ddown = (c / peak - 1) * 100
    out["drawdown"] = (f'<div class="viz"><h3>NIFTY drawdown from its running peak</h3><p class="muted">{span}. '
                       f'0% = at a new high. Deepest in this window: {ddown.loc[win].min():.1f}%.</p>'
                       f'{line_chart(win, [("Drawdown", ddown.loc[win], BAD)], "NIFTY percentage below its running peak", lambda v: f"{v:.0f}%", [(0, "peak")], None, 240)}</div>')
    return out


def latest_levels(daily: pd.DataFrame) -> dict:
    """Yesterday's NIFTY H/L/C and today's pivots and CPR, for live worked examples."""
    if daily.empty:
        return {}
    y = daily.iloc[-1]
    h, l, c = float(y.High), float(y.Low), float(y.Close)
    p = (h + l + c) / 3
    bc = (h + l) / 2
    tc = 2 * p - bc
    return {"date": daily.index[-1], "H": h, "L": l, "C": c, "P": p, "R1": 2 * p - l, "S1": 2 * p - h,
            "R2": p + (h - l), "S2": p - (h - l), "BC": min(bc, tc), "TC": max(bc, tc)}


def live_example(slug: str, lv: dict) -> str:
    if not lv or slug not in ("pivot-points", "central-pivot-range"):
        return ""
    f = lambda v: f"{v:,.2f}"  # noqa: E731
    if slug == "pivot-points":
        rows = [("R2", lv["R2"]), ("R1", lv["R1"]), ("Pivot (P)", lv["P"]), ("S1", lv["S1"]), ("S2", lv["S2"])]
        t = "".join(f"<tr><td>{n}</td><td class='num'>{f(v)}</td></tr>" for n, v in rows)
        return (f'<div class="viz"><h3>Live example: NIFTY pivots for the next session</h3>'
                f'<p class="muted">From {lv["date"]:%a %d %b %Y}: high {f(lv["H"])}, low {f(lv["L"])}, close {f(lv["C"])}.</p>'
                f'<table><thead><tr><th>Level</th><th class="num">Price</th></tr></thead><tbody>{t}</tbody></table></div>')
    w = (lv["TC"] - lv["BC"]) / lv["P"] * 100
    return (f'<div class="viz"><h3>Live example: NIFTY CPR for the next session</h3>'
            f'<p class="muted">From {lv["date"]:%a %d %b %Y}: high {f(lv["H"])}, low {f(lv["L"])}, close {f(lv["C"])}.</p>'
            f'<table><tbody><tr><td>Top central (TC)</td><td class="num">{f(lv["TC"])}</td></tr>'
            f'<tr><td>Pivot (P)</td><td class="num">{f(lv["P"])}</td></tr>'
            f'<tr><td>Bottom central (BC)</td><td class="num">{f(lv["BC"])}</td></tr>'
            f'<tr><td>Width</td><td class="num">{lv["TC"]-lv["BC"]:,.2f} pts ({w:.3f}%)</td></tr></tbody></table>'
            f'<p class="small muted">Whether this width counts as narrow or wide depends on how it ranks against the last 60 days — '
            f'see <a href="/market/">today\'s trend or range day page</a>.</p></div>')


# --------------------------------------------------------------------------- pages

def concept_page(c: dict, by_slug: dict, chart_html: dict, lv: dict, head, nav, disclaimer: str, built,
                 tested_data: dict | None = None) -> str:
    take = "".join(f"<li>{esc(t)}</li>" for t in c.get("takeaways", []))
    formula = f'<div class="formula"><h2>The maths (optional)</h2>{md(c["formula"], breaks=True)}</div>' if c.get("formula") else ""
    simple = f'<div class="simple"><b>In simple words</b>{md(c["simple"])}</div>' if c.get("simple") else ""
    chart = chart_html.get(c.get("chart", ""), "")
    tests = f'<div class="tests"><h2>What our tests found</h2>{md(c["tests"])}</div>' if c.get("tests") else ""
    rel = "".join(f'<a href="/learn/concepts/{r}.html">{esc(by_slug[r]["title"])}</a>' for r in c.get("related", []))
    faqs = c.get("faq", [])
    faq_html = "".join(f'<details class="faq"><summary>{esc(q["q"])}</summary>{md(q["a"])}</details>' for q in faqs)
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "DefinedTerm", "name": c["title"], "description": c["summary"],
         "inDefinedTermSet": "Trading concepts — Quote Studio Pro"},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q["q"],
                                              "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in faqs]}]}
    title = f"{c['title']}: Definition, Formula & Example | Trading Concepts"
    body = md(c["body"]).replace("<!-- chart -->", chart).replace("<!-- live -->", live_example(c["slug"], lv))
    if "<!-- chart -->" not in c["body"] and chart:
        body = chart + body
    tested_box = TS.box(c["slug"], tested_data)
    return head(title, c["summary"], f"learn/concepts/{c['slug']}.html", CONCEPT_CSS + TS.TESTED_CSS) + nav("learn") + f"""
<main><article class="prose">
<div class="hero" style="--cat:{CAT_STYLE[c['category']][0]};--cat-soft:{CAT_STYLE[c['category']][0]}22">
<div class="kicker"><a href="/learn/concepts/">Concepts</a></div>
<span class="chip-cat">{cat_icon(c['category'], 14)} {esc(c['category'])}</span>
<h1>{esc(c['title'])}</h1>
<p class="lede" style="margin-bottom:0">{esc(c['summary'])}</p>
</div>
{simple}
{DG.diagram(c['slug'])}
<div class="takeaways"><h2>Key points</h2><ul class="clean">{take}</ul></div>
{body}
{tested_box}
{formula}
{tests}
{('<h2>Frequently asked questions</h2>' + faq_html) if faqs else ''}
{('<h2>Related concepts</h2><div class="related">' + rel + '</div>') if rel else ''}
<p class="reviewed">Charts and live examples rebuilt {built:%d %b %Y} from NIFTY 50 data.</p>
{disclaimer}
</article></main>
<script type="application/ld+json">{json.dumps(ld)}</script>
{TIP_JS}
<footer>Education only · built from public market data</footer></body></html>
"""


def index_page(concepts: list[dict], head, nav, disclaimer: str) -> str:
    cats = ""
    for cat in CATEGORIES:
        items = sorted([c for c in concepts if c["category"] == cat], key=lambda c: c["title"].lower())
        if not items:
            continue
        col = CAT_STYLE[cat][0]
        cards = "".join(f'<a class="concept-card" style="--cat:{col}" href="/learn/concepts/{c["slug"]}.html"><b>{esc(c["title"])}</b>'
                        f'<span>{esc(c["summary"][:110])}{"…" if len(c["summary"]) > 110 else ""}</span></a>' for c in items)
        cats += (f'<section class="cat"><h2 class="cat-head" style="color:{col}">{cat_icon(cat, 20)}'
                 f'<span style="color:var(--text)">{esc(cat)}</span></h2><div class="concepts">{cards}</div></section>')
    az = "".join(f'<a href="/learn/concepts/{c["slug"]}.html">{esc(c["title"])}</a>'
                 for c in sorted(concepts, key=lambda c: c["title"].lower()))
    return head("Trading Concepts A–Z: Definitions, Formulas & NIFTY Examples",
                "Plain-English explanations of trading concepts — stop-loss, RSI, ATR, CPR, VWAP, drawdown and more — "
                "with formulas, worked examples and live NIFTY charts.", "learn/concepts/", CONCEPT_CSS) + nav("learn") + f"""
<main><div class="prose" style="max-width:980px">
<div class="kicker"><a href="/learn/">Learn</a></div>
<h1>Trading concepts</h1>
<p class="lede">Clear definitions, formulas and worked examples — with charts drawn from real NIFTY data, rebuilt every trading day.</p>
<div class="az">{az}</div>
{cats}
{disclaimer}
</div></main>
<footer>Education only · built from public market data</footer></body></html>
"""


def build(root: Path, srt, head, nav, disclaimer: str, built) -> list[str]:
    """Write all concept pages; return their site paths for the sitemap."""
    concepts = load()
    by_slug = {c["slug"]: c for c in concepts}
    try:
        daily = nifty_daily(srt)
    except Exception as e:  # noqa: BLE001 — charts are optional
        print("concept charts skipped:", repr(e))
        daily = pd.DataFrame()
    ch, lv = charts(daily), latest_levels(daily)
    out = root / "learn" / "concepts"
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(index_page(concepts, head, nav, disclaimer))
    paths = ["learn/concepts/"]
    ma = Path(srt.__file__).resolve().parent
    tdata = TS.load(ma)
    if tdata:
        missing = [r["concept"] for r in tdata["signals"].values() if r["concept"] not in by_slug]
        if missing:
            raise ValueError(f"tested signals point to missing concept pages: {missing}")
        (root / "learn" / "tested.html").write_text(TS.page(tdata, ma, head, nav, disclaimer, CONCEPT_CSS, TIP_JS))
        paths.append("learn/tested.html")
    for c in concepts:
        (out / f"{c['slug']}.html").write_text(concept_page(c, by_slug, ch, lv, head, nav, disclaimer, built, tdata))
        paths.append(f"learn/concepts/{c['slug']}.html")
    print(f"concepts: {len(concepts)} pages, charts: {len(ch)}")
    return paths
