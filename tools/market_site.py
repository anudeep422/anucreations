"""Build the public market pages for the Netlify site.

  market/index.html                 today's "Trend day or range day?" page (NIFTY 50 + its stocks)
  market/days/YYYY-MM-DD.html       dated copy of each day's page (archive / search)
  market/heikin-ashi-vs-srt.html    research article (9-year NIFTY test + 60-day stock test)
  sitemap.xml                       market URLs added

Reuses the tested SRT code from the market-analyser repo (checked out next to this repo in CI):
    python tools/market_site.py --ma ../market-analyser [--no-stocks] [--article-only]
Data: NIFTY 1-min history from github.com/technovusin/nifty50-historical-data; stocks from Yahoo Finance.
Educational analysis only — no buy/sell recommendations.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "market"
SITE = "https://quote-studio-pro.netlify.app"
IST = "Asia/Kolkata"
FONTS = ("https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800"
         "&family=JetBrains+Mono:wght@500;700&display=swap")

esc = html.escape


def money(v: float) -> str:
    return f"{v:,.2f}"


# --------------------------------------------------------------------------- data

def nifty_setup(srt) -> dict:
    """Today's NIFTY day type, levels and a factual look back at yesterday."""
    b = srt.to_5min(srt.fetch_github_nifty(5))
    if b.empty:
        raise SystemExit("No NIFTY data")
    today = pd.Timestamp.now(tz=IST).tz_localize(None).normalize()
    g = b.groupby("date")
    D = pd.DataFrame({"O": g.Open.first(), "H": g.High.max(), "L": g.Low.min(), "C": g.Close.last()})
    D = D[D.index < today]
    nan = float("nan")
    full = srt._ctx_from_daily_ohlc(pd.concat([D[["H", "L", "C"]],
                                               pd.DataFrame({"H": [nan], "L": [nan], "C": [nan]}, index=[today])]), 60)
    r = full.loc[today]
    y = D.iloc[-1]
    yday = D.index[-1]
    rank_y = full.loc[yday, "cpr_rank"]
    avg_range = float(((D.H - D.L) / D.C).iloc[-21:-1].mean() * 100)
    rng = float((y.H - y.L) / y.C * 100)
    body = float(abs(y.C - y.O) / (y.H - y.L)) if y.H > y.L else 0.0
    return {
        "symbol": "NIFTY 50", "date": today, "prev_date": yday,
        "cpr_pct": float(r.cpr_rank * 100), "narrow": bool(r.cpr_rank <= 0.5),
        "pivot": float(r.cpr_p), "cpr_bc": float(r.cpr_bc), "cpr_tc": float(r.cpr_tc),
        "prev_h": float(y.H), "prev_l": float(y.L), "prev_c": float(y.C),
        "expiry_today": today in srt.expiry_dates(list(D.index) + [today]),
        "yesterday": {"called": "Trend day" if rank_y <= 0.5 else "Range day",
                      "range_pct": rng, "avg_range_pct": avg_range, "body_ratio": body,
                      "close_pos": float((y.C - y.L) / (y.H - y.L)) if y.H > y.L else 0.5},
    }


def stock_setups(ma: Path, today: pd.Timestamp) -> list[dict]:
    from scripts.pro_research import NIFTY50
    from scripts.srt_stock_research import download
    from scripts.srt_today import setup
    tickers = [f"{s}.NS" for s in NIFTY50]
    daily = download(tickers, "2y", "1d")
    intraday = download(tickers, "5d", "5m")
    rows = []
    for t in tickers:
        if t not in daily:
            continue
        try:
            r = setup(t[:-3], intraday.get(t), daily[t], today)
        except Exception as e:  # noqa: BLE001
            print("skip", t, repr(e))
            continue
        if r["prev_date"] < str((today - pd.Timedelta(days=6)).date()):
            print("stale", t, r["prev_date"])
            continue
        rows.append(r)
    return rows


def pivots(h: float, l: float, c: float) -> dict:
    p = (h + l + c) / 3
    return {"R2": p + (h - l), "R1": 2 * p - l, "S1": 2 * p - h, "S2": p - (h - l)}


# --------------------------------------------------------------------------- shared page parts

CSS = """
:root{--bg:#0f172a;--card:#1e293b;--card-2:#172033;--line:#334155;--text:#e2e8f0;--dim:#94a3b8;
--primary:#8b5cf6;--primary-soft:rgba(139,92,246,.14);--trend:#338ced;--trend-soft:rgba(51,140,237,.14);
--range:#94a3b8;--range-soft:rgba(148,163,184,.12);--warn:#fbb315;--up:#338ced;--down:#eb6263;color-scheme:dark}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 Poppins,system-ui,sans-serif}
a{color:#c4b5fd}
nav{background:var(--card);border-bottom:1px solid var(--line);padding:14px 16px;display:flex;gap:18px;
justify-content:center;flex-wrap:wrap}
nav a{color:var(--text);text-decoration:none;font-size:13px;font-weight:600;opacity:.7}
nav a.active{opacity:1;border-bottom:2px solid var(--primary);padding-bottom:4px}
main{max-width:980px;margin:0 auto;padding:28px 16px 80px}
h1{font-size:clamp(26px,5vw,38px);line-height:1.15;margin:0 0 6px;letter-spacing:-.02em}
h2{font-size:20px;margin:40px 0 12px;letter-spacing:-.01em}
h3{font-size:16px;margin:0 0 8px}
.sub{color:var(--dim);margin:0 0 24px;font-size:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px}
.grid{display:grid;gap:16px}
@media(min-width:760px){.grid.two{grid-template-columns:1.1fr .9fr}}
.chip{display:inline-flex;align-items:center;gap:8px;font-weight:700;border-radius:999px;padding:6px 14px;font-size:14px}
.chip.trend{background:var(--trend-soft);color:#8cc0f7;border:1px solid rgba(51,140,237,.45)}
.chip.range{background:var(--range-soft);color:#cbd5e1;border:1px solid rgba(148,163,184,.4)}
.chip svg{flex:none}
.verdict{font-size:clamp(28px,6vw,44px);font-weight:800;line-height:1.1;margin:14px 0 6px;letter-spacing:-.02em}
.muted{color:var(--dim)}
.small{font-size:13px}
.meter{margin:18px 0 6px}
.meter-track{position:relative;height:10px;border-radius:999px;background:linear-gradient(90deg,var(--trend) 0 50%,#475569 50% 100%)}
.meter-mark{position:absolute;top:-5px;width:4px;height:20px;border-radius:2px;background:var(--text);transform:translateX(-2px)}
.meter-half{position:absolute;top:-4px;left:50%;width:2px;height:18px;background:var(--bg)}
.meter-labels{display:flex;justify-content:space-between;font-size:12px;color:var(--dim);margin-top:8px}
.note{display:flex;gap:10px;align-items:flex-start;background:rgba(251,179,21,.08);border:1px solid rgba(251,179,21,.35);
border-radius:12px;padding:10px 12px;font-size:13px;margin-top:14px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}
th{color:var(--dim);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
td.num,th.num{text-align:right;font-family:"JetBrains Mono",ui-monospace,monospace;font-variant-numeric:tabular-nums}
tr.hl td{background:var(--primary-soft)}
.lv-r td:first-child{color:#f4a3a4}.lv-s td:first-child{color:#8cc0f7}
.scroll{overflow-x:auto;-webkit-overflow-scrolling:touch;border-radius:12px;border:1px solid var(--line)}
.scroll table{min-width:620px}
.scroll th,.scroll td{background:var(--card)}
.scroll tr.trend-row td{background:#1b2a44}
input[type=search]{width:100%;max-width:320px;background:var(--card-2);color:var(--text);border:1px solid var(--line);
border-radius:10px;padding:10px 12px;font:inherit;margin:0 0 12px}
.tag{font-size:12px;font-weight:700;padding:2px 9px;border-radius:999px}
.tag.trend{background:var(--trend-soft);color:#8cc0f7}.tag.range{background:var(--range-soft);color:#cbd5e1}
.cands{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(210px,1fr))}
.cand{background:var(--card);border:1px solid rgba(51,140,237,.45);border-radius:14px;padding:14px}
.cand b{font-size:16px}
.kv{display:flex;justify-content:space-between;font-size:13px;color:var(--dim)}
.kv span:last-child{color:var(--text);font-family:"JetBrains Mono",ui-monospace,monospace}
.disclaimer{margin-top:48px;font-size:13px;color:var(--dim);border-top:1px solid var(--line);padding-top:18px}
.cta{display:inline-block;background:var(--primary);color:#fff;text-decoration:none;font-weight:700;padding:12px 18px;
border-radius:12px;margin-top:8px}
ul.clean{padding-left:18px;margin:8px 0}ul.clean li{margin:4px 0}
.archive a{margin-right:12px;font-size:13px;white-space:nowrap}
footer{color:var(--dim);font-size:12px;text-align:center;padding:24px 16px}
"""

ICON_TREND = ('<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 12l4-4 3 3 5-6" '
              'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
ICON_RANGE = ('<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M2 9c2-4 4 4 6 0s4 4 6 0" '
              'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>')
ICON_WARN = ('<svg width="18" height="18" viewBox="0 0 16 16" aria-hidden="true" style="flex:none;margin-top:2px">'
             '<path d="M8 2l7 12H1z" fill="none" stroke="#fbb315" stroke-width="1.6" stroke-linejoin="round"/>'
             '<path d="M8 6.5v3.2M8 11.6v.2" stroke="#fbb315" stroke-width="1.6" stroke-linecap="round"/></svg>')


def head(title: str, desc: str, path: str, extra: str = "") -> str:
    url = f"{SITE}/{path}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{esc(url)}">
<meta name="twitter:card" content="summary">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{FONTS}" rel="stylesheet">
<style>{CSS}{extra}</style>
</head>
<body>
"""


def nav(active: str) -> str:
    items = [("/", "Quote Studio", ""), ("/aicaptions.html", "AI Captions", ""),
             ("/market/", "Trend or Range Day", "today"), ("/learn/", "Learn", "learn"),
             ("/market/heikin-ashi-vs-srt.html", "Research", "research")]
    return "<nav>" + "".join(f'<a href="{h}"{" class=active" if k == active else ""}>{esc(t)}</a>'
                             for h, t, k in items) + "</nav>"


DISCLAIMER = """<div class="disclaimer"><b>Educational analysis only — not investment advice.</b> This page is
educational analysis based on public data and rule-based tests. It is not a recommendation to buy or sell any security, and the
author is not a SEBI-registered investment adviser or research analyst. Data comes from public sources, may be delayed
or wrong, and does not account for market holidays — always verify with your broker. Trading involves risk of loss.</div>"""


def chip(narrow: bool) -> str:
    return (f'<span class="chip trend">{ICON_TREND} Breakouts more likely to run</span>' if narrow
            else f'<span class="chip range">{ICON_RANGE} Expect two-way, choppy trade</span>')


# --------------------------------------------------------------------------- daily page

def levels_table(n: dict) -> str:
    pv = pivots(n["prev_h"], n["prev_l"], n["prev_c"])
    rows = [("R2", pv["R2"], "r"), ("Previous high", n["prev_h"], "r"), ("R1", pv["R1"], "r"),
            ("CPR top", n["cpr_tc"], "c"), ("Pivot", n["pivot"], "c"), ("CPR bottom", n["cpr_bc"], "c"),
            ("Previous close", n["prev_c"], "c"), ("Previous low", n["prev_l"], "s"),
            ("S1", pv["S1"], "s"), ("S2", pv["S2"], "s")]
    rows.sort(key=lambda r: -r[1])
    body = "".join(f'<tr class="lv-{k}{" hl" if name == "Pivot" else ""}"><td>{name}</td>'
                   f'<td class="num">{money(v)}</td></tr>' for name, v, k in rows)
    return f'<table aria-label="NIFTY 50 levels for today"><thead><tr><th>Level</th><th class="num">Price</th></tr></thead><tbody>{body}</tbody></table>'


def yesterday_line(n: dict) -> str:
    y = n["yesterday"]
    shape = ("closed near its high" if y["close_pos"] > 0.75 else "closed near its low" if y["close_pos"] < 0.25
             else "closed mid-range")
    move = "a one-way move" if y["body_ratio"] >= 0.6 else "a two-way, overlapping session"
    return (f"<b>Yesterday ({n['prev_date']:%a %d %b})</b> was called a <b>{y['called'].lower()}</b>. It moved "
            f"{y['range_pct']:.2f}% high-to-low (20-day average {y['avg_range_pct']:.2f}%), was {move}, and {shape}.")


def candidates_html(rows: list[dict]) -> str:
    c = [r for r in rows if r["narrow"]]
    if not c:
        return '<p class="muted">No NIFTY 50 stock has a narrow CPR today — a quiet, range-bound day across the board.</p>'
    cards = []
    c = sorted(c, key=lambda r: r["cpr_pct"])
    more = len(c) - 8
    for r in c[:8]:
        cards.append(f'<div class="cand" id="s-{esc(r["symbol"])}"><b>{esc(r["symbol"])}</b>'
                     f'<div class="muted small">CPR width percentile {r["cpr_pct"]:.0f}</div>'
                     f'<div class="kv"><span>Previous high</span><span>{money(r["prev_h"])}</span></div>'
                     f'<div class="kv"><span>CPR top</span><span>{money(r["cpr_tc"])}</span></div>'
                     f'<div class="kv"><span>CPR bottom</span><span>{money(r["cpr_bc"])}</span></div>'
                     f'<div class="kv"><span>Previous low</span><span>{money(r["prev_l"])}</span></div>'
                     f'<div class="kv"><span>Previous close</span><span>{money(r["prev_c"])}</span></div></div>')
    tail = (f'<p class="muted small">+{more} more trend-day candidates — highlighted in the table below.</p>'
            if more > 0 else "")
    return f'<div class="cands">{"".join(cards)}</div>{tail}'


def stocks_table(rows: list[dict]) -> str:
    trs = []
    for r in sorted(rows, key=lambda r: (r["cpr_pct"] is None, r["cpr_pct"])):
        tag = '<span class="tag trend">Trend</span>' if r["narrow"] else '<span class="tag range">Range</span>'
        trs.append(f'<tr class="{"trend-row" if r["narrow"] else ""}" data-s="{esc(r["symbol"].lower())}">'
                   f'<td><b>{esc(r["symbol"])}</b></td><td>{tag}</td><td class="num">{r["cpr_pct"]:.0f}</td>'
                   f'<td class="num">{money(r["pivot"])}</td><td class="num">{money(r["cpr_bc"])}–{money(r["cpr_tc"])}</td>'
                   f'<td class="num">{money(r["prev_h"])}</td><td class="num">{money(r["prev_l"])}</td>'
                   f'<td class="num">{money(r["prev_c"])}</td>'
                   f'<td>{"Expiry" if r["expiry_today"] else ""}</td></tr>')
    return ('<input type="search" id="q" placeholder="Find a stock, e.g. RELIANCE" aria-label="Find a stock">'
            '<div class="scroll"><table id="stocks"><thead><tr><th>Stock</th><th>Day type</th>'
            '<th class="num">CPR pct-ile</th><th class="num">Pivot</th><th class="num">CPR zone</th>'
            '<th class="num">Prev high</th><th class="num">Prev low</th><th class="num">Prev close</th><th></th>'
            f'</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
            '<script>(function(){var q=document.getElementById("q");if(!q)return;q.addEventListener("input",function(){'
            'var v=q.value.trim().toLowerCase();document.querySelectorAll("#stocks tbody tr").forEach(function(tr){'
            'tr.style.display=!v||tr.dataset.s.indexOf(v)>-1?"":"none"})})})();</script>')


def daily_page(n: dict, stocks: list[dict], generated: datetime, archive: list[str], path: str,
               lesson_box: str = "") -> str:
    d = n["date"]
    day = f"{d:%A}, {d.day} {d:%B %Y}"
    short = f"{d.day} {d:%b %Y}"
    verdict = "Trend-day candidate" if n["narrow"] else "Range day"
    title = f"Nifty CPR Today ({short}): {verdict} — Levels for NIFTY 50 Stocks"
    desc = (f"NIFTY 50 on {short}: {verdict.lower()} (CPR width percentile {n['cpr_pct']:.0f}). Pivot {money(n['pivot'])}, "
            f"CPR {money(n['cpr_bc'])}–{money(n['cpr_tc'])}. Day type and levels for all NIFTY 50 stocks.")
    pct = max(0.0, min(100.0, n["cpr_pct"]))
    meaning = ("Narrow CPR days have tended to trend. A clean break of the first 30 minutes' range is more likely to keep going."
               if n["narrow"] else
               "Wide CPR days have tended to chop sideways. Breakouts more often fail and snap back toward the CPR zone.")
    expiry = (f'<div class="note">{ICON_WARN}<span><b>Weekly NIFTY expiry today.</b> Afternoon price often pins near '
              'big round strikes; moves after 13:30 are less reliable.</span></div>' if n["expiry_today"] else "")
    ntrend = sum(r["narrow"] for r in stocks)
    stocks_block = (f"""
<h2>NIFTY 50 stocks: trend-day candidates today ({ntrend})</h2>
<p class="muted small">Stocks whose own CPR is in the narrowest half of their last 60 days. The narrowest are shown first.</p>
{candidates_html(stocks)}
<h2>All {len(stocks)} stocks</h2>
{stocks_table(stocks)}""" if stocks else "")
    when = (", before the 09:15 open" if (generated.hour, generated.minute) < (9, 15) else
            " · the day type is fixed from yesterday's close and does not change during the day")
    arch = "".join(f'<a href="/market/days/{a}.html">{pd.Timestamp(a):%a %d %b}</a>' for a in archive[:10])
    return head(title, desc, path) + nav("today") + f"""
<main>
<h1>Trend day or range day?</h1>
<p class="sub">{esc(day)} · updated {generated:%H:%M} IST{when}</p>
<div class="grid two">
 <section class="card" aria-label="NIFTY 50 day type">
  <div class="muted small">NIFTY 50</div>
  <div class="verdict">{verdict}</div>
  {chip(n["narrow"])}
  <div class="meter" role="img" aria-label="CPR width percentile {pct:.0f} of 100; 50 or below means trend-day candidate">
   <div class="meter-track"><span class="meter-half"></span><span class="meter-mark" style="left:{pct:.1f}%"></span></div>
   <div class="meter-labels"><span>Narrow · trend</span><span>CPR width percentile <b style="color:var(--text)">{pct:.0f}</b></span><span>Wide · range</span></div>
  </div>
  <p class="small">{meaning}</p>
  {expiry}
  <p class="small muted" style="margin-top:14px">{yesterday_line(n)}</p>
 </section>
 <section class="card" aria-label="NIFTY 50 levels">
  <h3>Today's levels</h3>
  {levels_table(n)}
  <p class="small muted" style="margin:10px 0 0">From {n['prev_date']:%a %d %b}: high {money(n['prev_h'])}, low {money(n['prev_l'])}, close {money(n['prev_c'])}.</p>
 </section>
</div>
{stocks_block}
{lesson_box}
<h2>How to read this</h2>
<ul class="clean">
 <li><b>CPR</b> (Central Pivot Range) is built from yesterday's high, low and close. Its width, ranked against the last 60 days, is the day-type filter.</li>
 <li><b>Trend-day candidate</b> (narrowest half): moves are more likely to travel one way. <b>Range day</b> (widest half): expect two-way, choppy trade.</li>
 <li>The day type says <b>how much</b> price may trend, not <b>which way</b>. It is not a buy or sell signal.</li>
</ul>
<p>Why this filter? In a 9-year test on NIFTY, simple Heikin Ashi signals lost money on 82% of days, mostly on range days.
<a href="/market/heikin-ashi-vs-srt.html">Read the research →</a></p>
<p class="archive"><b class="small">Previous days:</b> {arch or '<span class="muted small">archive starts today</span>'}</p>
{DISCLAIMER}
</main>
<footer>Data: NIFTY 1-minute history (technovusin/nifty50-historical-data) · Yahoo Finance · built automatically each weekday morning</footer>
</body></html>
"""


# --------------------------------------------------------------------------- article charts (inline SVG)

ART_CSS = """
.prose{max-width:720px}.prose p{margin:12px 0}
.stats{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));margin:18px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}
.stat .v{font-size:26px;font-weight:800;font-family:"JetBrains Mono",ui-monospace,monospace;letter-spacing:-.02em}
.stat .l{font-size:12px;color:var(--dim)}
.viz{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin:16px 0}
.viz h3{margin:0 0 2px}.viz .muted{font-size:13px;margin:0 0 8px}
.viz svg{display:block;width:100%;height:auto}
.viz text{fill:var(--dim);font:11px Poppins,system-ui,sans-serif}
.viz .grid-l{stroke:#2b3a52;stroke-width:1}
.viz .zero{stroke:#64748b;stroke-width:1}
.viz .hit{fill:transparent;cursor:crosshair}
.tip{position:fixed;pointer-events:none;background:#0b1222;border:1px solid var(--line);color:var(--text);
font-size:12px;padding:6px 9px;border-radius:8px;opacity:0;transition:opacity .1s;z-index:9}
details{margin:8px 0}summary{cursor:pointer;color:#c4b5fd;font-size:13px}
.cmp td.win{color:#8cc0f7;font-weight:700}
"""

TIP_JS = """<div class="tip" id="tip"></div><script>(function(){var t=document.getElementById('tip');
document.querySelectorAll('[data-tip]').forEach(function(el){
el.addEventListener('mousemove',function(e){t.textContent=el.getAttribute('data-tip');t.style.opacity=1;
t.style.left=Math.min(e.clientX+12,window.innerWidth-180)+'px';t.style.top=(e.clientY-34)+'px'});
el.addEventListener('mouseleave',function(){t.style.opacity=0});
el.addEventListener('touchstart',function(e){var p=e.touches[0];t.textContent=el.getAttribute('data-tip');
t.style.opacity=1;t.style.left=Math.min(p.clientX+12,window.innerWidth-180)+'px';t.style.top=(p.clientY-40)+'px'},{passive:true});});
})();</script>"""


def nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    span = hi - lo or 1
    step = 10 ** np.floor(np.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = np.floor(lo / step) * step
    return [round(start + i * step, 6) for i in range(int((hi - start) / step) + 2) if start + i * step <= hi + 1e-9]


def equity_svg(eq: pd.Series, split: str) -> str:
    W, H, L, R, T, B = 720, 300, 44, 14, 14, 30
    x = (eq.index - eq.index[0]).days.values.astype(float)
    xs = L + x / x[-1] * (W - L - R)
    lo, hi = min(0.0, eq.min()), max(0.0, eq.max())
    ticks = nice_ticks(lo, hi)
    lo, hi = min(lo, ticks[0]), max(hi, ticks[-1])
    ys = T + (hi - eq.values) / (hi - lo) * (H - T - B)
    yv = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    grid = "".join(f'<line class="{"zero" if t == 0 else "grid-l"}" x1="{L}" x2="{W-R}" y1="{yv(t):.1f}" y2="{yv(t):.1f}"/>'
                   f'<text x="{L-6}" y="{yv(t)+4:.1f}" text-anchor="end">{t:+.0f}%</text>' for t in ticks)
    years = sorted(set(eq.index.year))
    xl = "".join(f'<text x="{L + ((pd.Timestamp(f"{y}-01-01") - eq.index[0]).days / x[-1]) * (W-L-R):.1f}" y="{H-8}" '
                 f'text-anchor="middle">{y}</text>' for y in years[1:] if pd.Timestamp(f"{y}-01-01") > eq.index[0])
    sx = L + ((pd.Timestamp(split) - eq.index[0]).days / x[-1]) * (W - L - R)
    path = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(xs, ys))
    # hover targets: one per ~month
    m = eq.groupby([eq.index.year, eq.index.month]).tail(1)
    hits = "".join(f'<rect class="hit" x="{L + ((d - eq.index[0]).days / x[-1]) * (W-L-R) - 6:.1f}" y="{T}" width="12" '
                   f'height="{H-T-B}" data-tip="{d:%b %Y}: {v:+.1f}% cumulative"/>' for d, v in m.items())
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="SRT cumulative net return on NIFTY, 2017 to 2026">'
            f'{grid}{xl}<rect x="{sx:.1f}" y="{T}" width="{W-R-sx:.1f}" height="{H-T-B}" fill="rgba(139,92,246,.07)"/>'
            f'<line x1="{sx:.1f}" x2="{sx:.1f}" y1="{T}" y2="{H-B}" stroke="#8b5cf6" stroke-dasharray="4 4" stroke-width="1"/>'
            f'<text x="{sx+6:.1f}" y="{H-B-8}" style="fill:#c4b5fd">unseen test period →</text>'
            f'<path d="{path}" fill="none" stroke="#338ced" stroke-width="2" stroke-linejoin="round"/>{hits}</svg>')


def years_svg(yr: dict) -> str:
    W, H, L, R, T, B = 720, 260, 44, 10, 14, 30
    ks, vs = list(yr), [yr[k] for k in yr]
    ticks = nice_ticks(min(0, min(vs)), max(0, max(vs)))
    lo, hi = min(min(vs), ticks[0], 0), max(max(vs), ticks[-1], 0)
    yv = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    bw = (W - L - R) / len(ks)
    grid = "".join(f'<line class="{"zero" if t == 0 else "grid-l"}" x1="{L}" x2="{W-R}" y1="{yv(t):.1f}" y2="{yv(t):.1f}"/>'
                   f'<text x="{L-6}" y="{yv(t)+4:.1f}" text-anchor="end">{t:+.0f}%</text>' for t in ticks)
    bars = []
    for i, (k, v) in enumerate(zip(ks, vs)):
        x0 = L + i * bw + bw * 0.22
        w = bw * 0.56
        y0, y1 = yv(max(v, 0)), yv(min(v, 0))
        h = max(y1 - y0, 1)
        col = "#338ced" if v >= 0 else "#eb6263"
        r = min(4, h / 2, w / 2)
        if v >= 0:   # rounded data-end on top, square on the baseline
            d = (f"M{x0:.1f},{y1:.1f} V{y0+r:.1f} Q{x0:.1f},{y0:.1f} {x0+r:.1f},{y0:.1f} H{x0+w-r:.1f} "
                 f"Q{x0+w:.1f},{y0:.1f} {x0+w:.1f},{y0+r:.1f} V{y1:.1f} Z")
        else:
            d = (f"M{x0:.1f},{y0:.1f} V{y1-r:.1f} Q{x0:.1f},{y1:.1f} {x0+r:.1f},{y1:.1f} H{x0+w-r:.1f} "
                 f"Q{x0+w:.1f},{y1:.1f} {x0+w:.1f},{y1-r:.1f} V{y0:.1f} Z")
        lab_y = y0 - 6 if v >= 0 else y1 + 14
        bars.append(f'<path d="{d}" fill="{col}"/><text x="{x0+w/2:.1f}" y="{lab_y:.1f}" text-anchor="middle" '
                    f'style="fill:var(--text)">{v:+.1f}</text>'
                    f'<text x="{x0+w/2:.1f}" y="{H-8}" text-anchor="middle">{k}</text>'
                    f'<rect class="hit" x="{L+i*bw:.1f}" y="{T}" width="{bw:.1f}" height="{H-T-B}" data-tip="{k}: {v:+.2f}% net"/>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="SRT net return by year on NIFTY">{grid}{"".join(bars)}</svg>')


def article_page(ma: Path, generated: datetime) -> str:
    o = json.loads((ma / "srt_stats.json").read_text())
    so = json.loads((ma / "srt_stock_stats.json").read_text()) if (ma / "srt_stock_stats.json").exists() else None
    ho = json.loads((ma / "srt_stock_halves.json").read_text()) if (ma / "srt_stock_halves.json").exists() else None
    t, f = o["periods"]["test"], o["periods"]["full"]
    s, hf, h3 = t["SRT"], t["Heikin Ashi flip"], t["Heikin Ashi 3-confirm"]
    eq = pd.Series(o["srt_equity"])
    eq.index = pd.to_datetime(eq.index)
    yr = o["srt_by_year"]
    title = "Heikin Ashi vs a Regime Filter: 9 Years of Nifty Intraday Data Tested"
    desc = (f"Heikin Ashi lost money on {hf['losing_days_pct']:.0f}% of days in a 9-year NIFTY 5-minute test. "
            "A simple CPR regime filter (SRT) cut drawdown by about 97% — but is it profitable? The honest results.")

    def row(name, d, bold=False):
        b = (lambda x: f"<b>{x}</b>") if bold else (lambda x: x)
        return (f"<tr><td>{b(name)}</td><td class='num'>{d['net_pct']:+.1f}%</td><td class='num'>{d['max_dd_pct']:.1f}%</td>"
                f"<td class='num'>{d['trades']:,}</td><td class='num'>{d['win_rate']:.0f}%</td>"
                f"<td class='num'>{d['losing_days_pct']:.0f}%</td></tr>")

    def cmp(per):
        return ("<div class='scroll'><table class='cmp'><thead><tr><th>System</th><th class='num'>Net</th>"
                "<th class='num'>Max drawdown</th><th class='num'>Trades</th><th class='num'>Win rate</th>"
                "<th class='num'>Losing days</th></tr></thead><tbody>"
                + row("Heikin Ashi (colour flip)", per["Heikin Ashi flip"])
                + row("Heikin Ashi (3-candle confirm)", per["Heikin Ashi 3-confirm"])
                + row("SRT regime filter", per["SRT"], True) + "</tbody></table></div>")

    yr_rows = "".join(f"<tr><td>{k}</td><td class='num'>{v:+.2f}%</td></tr>" for k, v in yr.items())
    sens = " · ".join(f"{k}: {v:+.1f}%" for k, v in o["cost_sensitivity_test"].items())
    stock_block = ""
    if so and so.get("stocks"):
        a = so["aggregate"]
        r0 = next(iter(so["results"].values()))
        stock_block = f"""
<h2>Does it work on individual stocks?</h2>
<p>Free 5-minute stock data only goes back about 60 trading days, so this is a much weaker test. Across {so['stocks']} NIFTY 50
stocks ({r0['from']} to {r0['to']}, {so['cost_pct']:.2f}% cost per trade — stocks cost more to trade than index futures):</p>
<div class="stats">
 <div class="stat"><div class="v">{a['srt']['avg_net_pct']:+.1f}%</div><div class="l">SRT, average per stock</div></div>
 <div class="stat"><div class="v">{a['ha_3confirm']['avg_net_pct']:+.0f}%</div><div class="l">Heikin Ashi 3-confirm, average</div></div>
 <div class="stat"><div class="v">{a['srt_beats_ha3_loss']}/{so['stocks']}</div><div class="l">stocks where SRT lost less</div></div>
 <div class="stat"><div class="v">{a['srt']['stocks_positive']}/{so['stocks']}</div><div class="l">stocks where SRT made money</div></div>
</div>"""
        if ho and "rank_correlation" in ho.get("summary", {}):
            hs = ho["summary"]
            stock_block += f"""
<p>Is there a list of stocks where SRT "works best"? We split the 60 days in half. The ranking in the first half had
<b>no relation</b> to the second (rank correlation {hs['rank_correlation']:+.2f}), and a random pick of 10 stocks did as well as the
first-half top 10 in {hs['random_pick_beats_top_pct']:.0f}% of shuffles. <b>Short-term "best stock" lists are mostly luck.</b></p>"""
    return head(title, desc, "market/heikin-ashi-vs-srt.html", ART_CSS) + nav("research") + f"""
<main><article class="prose" style="max-width:760px">
<h1>Heikin Ashi vs a regime filter: 9 years of Nifty intraday data</h1>
<p class="sub">Research · NIFTY 50 5-minute candles, {o['data_from']} to {o['data_to']} · updated {generated:%d %b %Y}</p>

<p>Heikin Ashi candles are popular because they make trends look clean. Green candles: stay long. Red: get out. But clean-looking
charts are not the same as profitable trades. We tested it on every 5-minute NIFTY candle for over nine years — with realistic
trading costs ({o['cost_pct']:.2f}% per round trip) — and compared it with a simple filter built for how the Indian market actually trades.</p>

<div class="stats">
 <div class="stat"><div class="v">{hf['losing_days_pct']:.0f}%</div><div class="l">of days Heikin Ashi lost money (unseen test period)</div></div>
 <div class="stat"><div class="v">{hf['trades']:,}</div><div class="l">Heikin Ashi trades in under 4 years</div></div>
 <div class="stat"><div class="v">{s['losing_days_pct']:.0f}%</div><div class="l">losing days with the SRT filter</div></div>
 <div class="stat"><div class="v">{(1 - abs(s['max_dd_pct']) / abs(h3['max_dd_pct'])) * 100:.0f}%</div><div class="l">smaller drawdown than Heikin Ashi 3-confirm</div></div>
</div>

<h2>Why Heikin Ashi loses intraday</h2>
<p>Most of the damage happens on <b>sideways days</b>. Each small swing flips the candle colour, so the system buys near the top of
the range and sells near the bottom — again and again — paying costs every time. On a 5-minute chart that adds up to tens of
thousands of trades and a win rate around 25%. Even waiting for three same-colour candles only slows the bleeding.</p>

<h2>The idea: decide the day type first</h2>
<p>SRT (Session Regime Trend) asks a different question before any trade: <i>is today likely to trend at all?</i></p>
<ul class="clean">
 <li><b>Day filter:</b> today's Central Pivot Range (from yesterday's high, low and close) must be in the narrowest half of the last 60 days. Wide CPR days tend to range — SRT stands aside.</li>
 <li><b>Move filter:</b> price must be moving efficiently (Kaufman efficiency ratio ≥ 0.5), not churning.</li>
 <li><b>Structure:</b> a close beyond the first 30 minutes' range, on the right side of the day's average price.</li>
 <li><b>NSE timing:</b> no entries in the opening 30 minutes, the 12:00–13:15 lull, or the afternoon of expiry day; trailing stop; flat by 15:10.</li>
</ul>
<p>The rules were chosen using 2017–2022 only. Everything from {o['split'][:4]} on was kept aside and tested once.</p>

<h2>Results on unseen data ({o['split'][:4]} onward)</h2>
{cmp(t)}

<div class="viz">
 <h3>SRT cumulative net return</h3>
 <p class="muted">% per trade summed, after costs, unleveraged. Shaded: data never used to choose the rules.</p>
 {equity_svg(eq, o['split'])}
</div>

<div class="viz">
 <h3>SRT net return by year</h3>
 <p class="muted">Blue: profitable year · red: losing year.</p>
 {years_svg(yr)}
 <details><summary>Show as a table</summary><table><thead><tr><th>Year</th><th class="num">Net</th></tr></thead><tbody>{yr_rows}</tbody></table></details>
</div>

<h2>The honest verdict</h2>
<p><b>SRT loses far less than Heikin Ashi</b> — smaller drawdowns, far fewer losing days, a fraction of the trades.
Over the full period it made {f['SRT']['net_pct']:+.1f}% with a worst drawdown of {f['SRT']['max_dd_pct']:.1f}%.</p>
<p><b>But it is not proven profitable.</b> On the unseen test period it was roughly breakeven ({s['net_pct']:+.1f}%), and costs matter
enormously: test-period result by cost per trade — {sens}. A strategy with a thin edge can be wiped out by brokerage, taxes and slippage.</p>
<p>The useful lesson is simpler: <b>the days you don't trade matter as much as the days you do.</b> Filtering out range days removed most of
the losses that make Heikin Ashi look good on a chart and bad in an account.</p>
{stock_block}

<h2>Use the filter every morning</h2>
<p>We publish today's day type and levels for NIFTY 50 and its stocks before the open, every trading day.</p>
<a class="cta" href="/market/">See today: trend day or range day? →</a>

<h2>Limitations</h2>
<ul class="clean">
 <li>Index-level test: NIFTY returns, not a real futures account (no rollovers, margin or lot sizing).</li>
 <li>Returns are summed % per trade, not compounded.</li>
 <li>Stock results cover only ~60 days and are statistically weak.</li>
 <li>Past results do not predict future results.</li>
</ul>
{DISCLAIMER}
</article></main>
{TIP_JS}
<footer>Data: NIFTY 1-minute history (technovusin/nifty50-historical-data) · Yahoo Finance · analysis code: SRT research scripts</footer>
</body></html>
"""


# --------------------------------------------------------------------------- sitemap

def update_sitemap(urls: list[tuple[str, str, str]]):
    f = ROOT / "sitemap.xml"
    s = f.read_text()
    for loc, freq, prio in urls:
        full = f"{SITE}/{loc}"
        today = datetime.now().strftime("%Y-%m-%d")
        if f"<loc>{full}</loc>" in s:
            s = re.sub(rf"(<loc>{re.escape(full)}</loc>\s*<lastmod>)[^<]*", rf"\g<1>{today}", s)
            continue
        entry = (f"\n  <url>\n    <loc>{full}</loc>\n    <lastmod>{today}</lastmod>\n"
                 f"    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>\n")
        s = s.replace("</urlset>", entry + "</urlset>")
    f.write_text(s)


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ma", required=True, help="path to a market-analyser checkout")
    ap.add_argument("--no-stocks", action="store_true")
    ap.add_argument("--article-only", action="store_true")
    a = ap.parse_args()
    ma = Path(a.ma).resolve()
    sys.path.insert(0, str(ma))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import srt  # noqa: E402  (from market-analyser)
    import lessons as LS  # noqa: E402  (tools/lessons.py)
    import concepts as CO  # noqa: E402  (tools/concepts.py)
    generated = pd.Timestamp.now(tz=IST).to_pydatetime()
    OUT.mkdir(exist_ok=True)
    (OUT / "heikin-ashi-vs-srt.html").write_text(article_page(ma, generated))
    urls = [("market/heikin-ashi-vs-srt.html", "weekly", "0.8")]
    all_lessons = LS.build(ma)
    learn = ROOT / "learn"
    learn.mkdir(exist_ok=True)
    (learn / "index.html").write_text(LS.index_page(all_lessons, head, nav, DISCLAIMER))
    urls.append(("learn/", "weekly", "0.8"))
    urls += [(u, "weekly", "0.7") for u in CO.build(ROOT, srt, head, nav, DISCLAIMER, generated)]
    for les in all_lessons:
        (learn / f"{les['slug']}.html").write_text(LS.lesson_page(les, all_lessons, head, nav, DISCLAIMER))
        urls.append((f"learn/{les['slug']}.html", "monthly", "0.7"))
    weekend = pd.Timestamp.now(tz=IST).weekday() >= 5
    if weekend and not a.article_only:
        print("Weekend: market closed, daily page not rebuilt (article and lessons only)")
    if not a.article_only and not weekend:
        n = nifty_setup(srt)
        stocks = [] if a.no_stocks else stock_setups(ma, n["date"])
        days = OUT / "days"
        days.mkdir(exist_ok=True)
        stamp = f"{n['date']:%Y-%m-%d}"
        archive = sorted({p.stem for p in days.glob("*.html")} - {stamp}, reverse=True)
        box = LS.lesson_of_day_box(all_lessons, n["date"])
        (OUT / "index.html").write_text(daily_page(n, stocks, generated, archive, "market/", box))
        (days / f"{stamp}.html").write_text(daily_page(n, stocks, generated, archive, f"market/days/{stamp}.html", box))
        (OUT / "today.json").write_text(json.dumps({"nifty": n, "stocks": stocks}, indent=1, default=str))
        urls += [("market/", "daily", "0.9"), (f"market/days/{stamp}.html", "monthly", "0.5")]
        print(f"NIFTY {stamp}: {'trend' if n['narrow'] else 'range'} (CPR pct {n['cpr_pct']:.0f}); stocks: {len(stocks)}, "
              f"trend candidates: {sum(r['narrow'] for r in stocks)}")
    update_sitemap(urls)


if __name__ == "__main__":
    main()
