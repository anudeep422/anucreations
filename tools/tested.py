"""'Tested on NIFTY' boxes for indicator pages and the /learn/tested.html comparison page.

Reads indicator_stats.json (and srt_stats.json for the SRT benchmark) from the market-analyser checkout.
Education only — results describe the past and are not recommendations.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

esc = html.escape
BEFORE, AFTER = "#9887ef", "#e76624"      # validated pair (dark surface)
VERDICT_STYLE = {"Lost money": ("#eb6263", "✕"), "Break-even": ("#94a3b8", "≈"), "Made money": ("#338ced", "✓"),
                 "No trades": ("#94a3b8", "–")}

TESTED_CSS = """
.tested{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin:18px 0}
.tested h2{margin:0 0 6px;font-size:18px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.verdict-chip{white-space:nowrap;display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:700;border-radius:999px;padding:3px 11px;border:1px solid}
.tested table td,.tested table th{white-space:normal}
.tested .plain{font-size:15px;margin:8px 0}
.groups{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));margin:16px 0}
.group{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--g);border-radius:12px;padding:12px 14px}
.group b{display:block;margin-bottom:4px}.group span{font-size:13px;color:var(--dim)}
"""


def load(ma: Path) -> dict | None:
    f = ma / "indicator_stats.json"
    if not f.exists():
        return None
    data = json.loads(f.read_text())
    lf = ma / "reports" / "signal_journal_summary.json"
    data["live"] = json.loads(lf.read_text()) if lf.exists() else None
    return data


def live_rows(key: str, data: dict) -> str:
    """Table rows for live paper-trading results of one signal (both versions)."""
    live = (data.get("live") or {}).get("signals", {}).get(key)
    if not live:
        return ""
    rows = ""
    for var, lab in (("plain", "Every signal"), ("day_filter", "Trend days only")):
        v = live.get(var, {})
        n = v.get("trades", 0)
        if not n:
            rows += f"<tr><td>{lab}</td><td class='num'>0</td><td class='num'>–</td><td class='num'>–</td><td class='num'>–</td></tr>"
            continue
        pf = v.get("profit_factor")
        rows += (f"<tr><td>{lab}</td><td class='num'>{n}</td><td class='num'>{v['win_rate']:.0f}%</td>"
                 f"<td class='num'>{pf:.2f}</td><td class='num'>{v['total_net_pct']:+.2f}%</td></tr>" if pf is not None else
                 f"<tr><td>{lab}</td><td class='num'>{n}</td><td class='num'>{v['win_rate']:.0f}%</td><td class='num'>–</td>"
                 f"<td class='num'>{v['total_net_pct']:+.2f}%</td></tr>")
    return rows


def live_block(key: str, data: dict) -> str:
    live = data.get("live")
    if not live:
        return ('<p class="small muted" style="margin:10px 0 0"><b>Live paper trading:</b> starts on the first trading day after '
                '7 Dec 2026 — every signal is recorded after each close and shown here.</p>')
    rows = live_rows(key, data)
    s = live["signals"].get(key, {})
    n = s.get("plain", {}).get("trades", 0)
    note = ("Too early to judge — wait for 30+ trades." if n < 30 else "Compare with the backtest above: similar = the test holds up.")
    return (f'<h3 style="margin:14px 0 4px;font-size:15px">Live paper trading since {esc(live["start"])}</h3>'
            f'<p class="small muted" style="margin:0 0 6px">Recorded after every close, never edited. {live["days_recorded"]} trading days so far. {note}</p>'
            f'<div class="scroll"><table><thead><tr><th>Version</th><th class="num">Trades</th><th class="num">Win rate</th>'
            f'<th class="num">Profit factor after costs</th><th class="num">Net after costs</th></tr></thead><tbody>{rows}</tbody></table></div>')


def _chip(v: str) -> str:
    col, icon = VERDICT_STYLE.get(v, VERDICT_STYLE["No trades"])
    return f'<span class="verdict-chip" style="color:{col};border-color:{col}">{icon} {esc(v)}</span>'


def interpret(r: dict) -> str:
    """One plain-English sentence for the plain variant on the test period."""
    g = r["plain"].get("test_gross_profit_factor")
    net = r["plain"]["test"].get("profit_factor")
    if g is None or net is None:
        return "Not enough trades to judge."
    if g >= 1.05 and net < 1:
        return ("It found a real edge before costs — but it traded so often that brokerage, taxes and slippage "
                "ate all of it.")
    if g >= 1.05:
        return "It made money before and after costs in this test — but judge it on fresh data before trusting it."
    if g <= 0.95:
        return "It lost money even before costs: on NIFTY's 5-minute chart this signal pointed the wrong way more than the right way."
    return "It had no real edge before costs, so after costs it lost money."


def box(slug: str, data: dict | None) -> str:
    if not data:
        return ""
    hits = [(k, r) for k, r in data["signals"].items() if r["concept"] == slug]
    out = ""
    for key, r in hits:
        rows = ""
        for var, lab in (("plain", "Every signal"), ("day_filter", "Trend days only")):
            v = r[var]
            s = v["test"]
            if not s.get("trades"):
                continue
            g = v.get("test_gross_profit_factor")
            rows += (f"<tr><td>{lab}</td><td class='num'>{s['trades_per_day']:.1f}</td><td class='num'>{s['win_rate']:.0f}%</td>"
                     f"<td class='num'>{g:.2f}</td><td class='num'>{s['profit_factor']:.2f}</td>"
                     f"<td class='num'>{s['total_net_pct']:+.1f}%</td><td>{_chip(v['verdict'])}</td></tr>")
        out += f"""
<section class="tested" aria-label="Tested on NIFTY">
<h2>Tested on NIFTY {_chip(r['plain']['verdict'])}</h2>
<p class="small muted">Rule tested: {esc(r['rule'])} 5-minute candles, intraday only, cost {data['cost_pct']:.2f}% per trade,
judged on {data['split'][:4]}–{data['data_to'][:4]}. Textbook settings, never tuned.</p>
<p class="plain"><b>In simple words:</b> {esc(interpret(r))}</p>
<div class="scroll"><table><thead><tr><th>Version</th><th class="num">Trades a day</th><th class="num">Win rate</th>
<th class="num">Profit factor before costs</th><th class="num">Profit factor after costs</th><th class="num">Net after costs</th><th>Verdict</th></tr></thead>
<tbody>{rows}</tbody></table></div>
{live_block(key, data)}
<p class="small muted" style="margin:8px 0 0">Profit factor above 1 = made money. "Trend days only" trades just on days with a narrow
<a href="/learn/concepts/central-pivot-range.html">CPR</a>. <a href="/learn/tested.html">Compare all tested indicators →</a></p>
</section>"""
    return out


def _bars(data: dict) -> str:
    """Grouped horizontal bars: test-period net % before and after costs, per indicator (every-signal version)."""
    items = [(r["name"], r["plain"]["test_net_by_cost"]["0.00%"], r["plain"]["test_net_by_cost"][f"{data['cost_pct']:.2f}%"])
             for r in data["signals"].values()]
    items.sort(key=lambda x: x[2], reverse=True)
    W, L, R, rowh = 760, 200, 120, 46
    H = rowh * len(items) + 40
    lo = min(0.0, min(min(b, a) for _, b, a in items))
    hi = max(0.0, max(max(b, a) for _, b, a in items))
    sx = lambda v: L + (v - lo) / (hi - lo or 1) * (W - L - R)  # noqa: E731
    z = sx(0)
    parts = [f'<line x1="{z:.1f}" x2="{z:.1f}" y1="8" y2="{H-28}" stroke="#64748b" stroke-width="1"/>'
             f'<text x="{z:.1f}" y="{H-12}" text-anchor="middle">0%</text>']
    for i, (name, b, a) in enumerate(items):
        y = 10 + i * rowh
        parts.append(f'<text x="{L-10}" y="{y+22}" text-anchor="end" class="lab">{esc(name)}</text>')
        for j, (v, col, lab) in enumerate(((b, BEFORE, "before costs"), (a, AFTER, "after costs"))):
            x0, x1 = sorted((z, sx(v)))
            yy = y + 4 + j * 18
            parts.append(f'<rect x="{x0:.1f}" y="{yy}" width="{max(x1-x0,1.5):.1f}" height="15" rx="3" fill="{col}"/>')
            parts.append(f'<rect class="hit" x="0" y="{yy}" width="{W}" height="16" data-tip="{esc(name)} {lab}: {v:+.1f}%"/>')
        parts.append(f'<text x="{W-R+10:.1f}" y="{y+22}" style="font-size:12px" class="lab">{b:+.0f}% → {a:+.0f}%</text>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Net result before and after costs for each indicator">{"".join(parts)}</svg>'
            f'<div class="legend"><span><i style="background:{BEFORE}"></i>Before costs</span><span><i style="background:{AFTER}"></i>After costs ({data["cost_pct"]:.2f}% per trade)</span></div>')


def page(data: dict | None, ma: Path, head, nav, disclaimer: str, css: str, tip_js: str) -> str:
    if not data:
        return ""
    srt = None
    f = ma / "srt_stats.json"
    if f.exists():
        srt = json.loads(f.read_text())["periods"]["test"]["SRT"]
    rows = ""
    for r in sorted(data["signals"].values(), key=lambda r: -(r["plain"]["test"].get("profit_factor") or 0)):
        for var, lab in (("plain", "every signal"), ("day_filter", "trend days only")):
            v, s = r[var], r[var]["test"]
            if not s.get("trades"):
                continue
            rows += (f"<tr><td><a href='/learn/concepts/{r['concept']}.html'>{esc(r['name'])}</a></td><td>{lab}</td>"
                     f"<td class='num'>{s['trades_per_day']:.1f}</td><td class='num'>{s['win_rate']:.0f}%</td>"
                     f"<td class='num'>{v.get('test_gross_profit_factor', 0):.2f}</td><td class='num'>{s['profit_factor']:.2f}</td>"
                     f"<td class='num'>{s['total_net_pct']:+.1f}%</td><td>{_chip(v['verdict'])}</td></tr>")
    if srt:
        rows += (f"<tr style='background:rgba(139,92,246,.10)'><td><a href='/market/heikin-ashi-vs-srt.html'>SRT regime filter</a></td>"
                 f"<td>combined rules</td><td class='num'>–</td><td class='num'>{srt['win_rate']:.0f}%</td><td class='num'>–</td>"
                 f"<td class='num'>{srt['profit_factor']:.2f}</td><td class='num'>{srt['net_pct']:+.1f}%</td><td>{_chip('Break-even' if 0.95 <= srt['profit_factor'] <= 1.05 else ('Lost money' if srt['profit_factor'] < 0.95 else 'Made money'))}</td></tr>")
    sig = data["signals"]
    trend = [k for k in ("ema_cross", "supertrend", "vwap", "orb") if k in sig]
    revert = [k for k in ("rsi", "bollinger", "stochastic") if k in sig]
    noedge = [k for k in ("macd", "heikin_ashi") if k in sig]
    names = lambda ks: ", ".join(sig[k]["name"] for k in ks)  # noqa: E731
    return head("Which Trading Indicators Work? Every Classic Signal Tested on NIFTY",
                "RSI, MACD, Supertrend, Bollinger Bands, Stochastic, VWAP, opening range and Heikin Ashi — each tested on "
                "9 years of NIFTY 5-minute data with costs. Honest results, in simple words.",
                "learn/tested.html", css + TESTED_CSS) + nav("learn") + f"""
<main><article class="prose" style="max-width:900px">
<div class="kicker"><a href="/learn/">Learn</a></div>
<h1>Which indicators actually work?</h1>
<p class="lede">We tested the classic signal of every popular indicator on NIFTY, the same honest way: textbook settings, real
costs, and judged only on recent years. Here is what happened.</p>
<div class="simple"><b>In simple words</b><p>On NIFTY's 5-minute chart, <b>following the trend had a small real edge, but trading it
too often let costs eat it.</b> <b>"It's oversold, so buy" lost money even before costs.</b> No indicator on its own was a
money machine — the biggest difference came from <b>trading less</b> and <b>skipping sideways days</b>.</p></div>
<div class="groups">
 <div class="group" style="--g:#338ced"><b>Edge before costs, lost after</b><span>{esc(names(trend))} — trend-following signals.
 They picked direction better than chance, but traded too often.</span></div>
 <div class="group" style="--g:#eb6263"><b>Lost even before costs</b><span>{esc(names(revert))} — "buy low, sell high" signals.
 Intraday trends kept going instead of snapping back.</span></div>
 <div class="group" style="--g:#94a3b8"><b>No real edge</b><span>{esc(names(noedge))} — about break-even before costs,
 heavy losses after.</span></div>
</div>
<div class="viz"><h3>Net result before and after costs, {data['split'][:4]}–{data['data_to'][:4]}</h3>
<p class="muted">NIFTY 50, 5-minute candles, every signal taken. Summed % per trade, unleveraged.</p>{_bars(data)}</div>
<h2>Full results</h2>
<div class="scroll"><table><thead><tr><th>Indicator</th><th>Version</th><th class="num">Trades a day</th><th class="num">Win rate</th>
<th class="num">PF before costs</th><th class="num">PF after costs</th><th class="num">Net after costs</th><th>Verdict</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="small muted">PF = profit factor (money made ÷ money lost; above 1 made money). "Trend days only" = trading just on days
with a narrow CPR.</p>
{live_section(data)}
<h2>How we tested</h2>
<ul class="clean">
 <li><b>Data:</b> NIFTY 50 5-minute candles, {data['data_from']} to {data['data_to']}; results shown for {data['split'][:4]} onward.</li>
 <li><b>Rules:</b> the textbook default for each indicator, written down before testing and never tuned to the data.</li>
 <li><b>Trading:</b> signal at a candle's close, trade at the next candle's open; intraday only — no new trades after 15:05, all closed by 15:10.</li>
 <li><b>Costs:</b> {data['cost_pct']:.2f}% per round trip, roughly NIFTY futures. Stocks and options cost more.</li>
 <li><b>Next:</b> every signal will also be paper-traded forward every day, so these numbers get checked on live data.</li>
</ul>
<p class="small muted">Results describe the past on one market and one timeframe. They are not predictions or recommendations.</p>
{disclaimer}
</article></main>
{tip_js}
<footer>Education only · built from public market data · updated {esc(data['generated'][:10])}</footer></body></html>
"""


def live_section(data: dict) -> str:
    live = data.get("live")
    if not live:
        return ('<h2>Live paper trading</h2><p>Starting on the first trading day after 7 Dec 2026, every signal above is '
                'paper-traded on NIFTY after each close and recorded here — wins and losses, never edited. This checks the '
                'backtest on data nobody has seen yet.</p>')
    rows = ""
    for key, r in data["signals"].items():
        v = live["signals"].get(key, {}).get("plain", {})
        n = v.get("trades", 0)
        pf = v.get("profit_factor")
        win = f"{v['win_rate']:.0f}%" if n else "–"
        net = f"{v['total_net_pct']:+.2f}%" if n else "–"
        lpf = f"{pf:.2f}" if pf is not None else "–"
        bpf = r["plain"]["test"].get("profit_factor") or 0
        rows += (f"<tr><td><a href='/learn/concepts/{r['concept']}.html'>{esc(r['name'])}</a></td><td class='num'>{n}</td>"
                 f"<td class='num'>{win}</td><td class='num'>{lpf}</td><td class='num'>{net}</td><td class='num'>{bpf:.2f}</td></tr>")
    return (f'<h2>Live paper trading since {esc(live["start"])}</h2>'
            f'<p class="small muted">Every signal (every-signal version), recorded after each close on NIFTY, never edited. '
            f'{live["days_recorded"]} trading days so far — judge only after 30+ trades per signal.</p>'
            f'<div class="scroll"><table><thead><tr><th>Indicator</th><th class="num">Live trades</th><th class="num">Win rate</th>'
            f'<th class="num">Live PF</th><th class="num">Live net</th><th class="num">Backtest PF</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
