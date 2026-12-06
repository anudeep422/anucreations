"""Loss-reduction lessons for the public site (education only — no stock tips, no buy/sell calls).

Each lesson: a hook, the problem, evidence from our own tests (numbers read from the market-analyser
research files, so they stay current), and what to do instead.

    learn/index.html          lesson list
    learn/<slug>.html         one page per lesson
Used by tools/market_site.py, which also puts a "Lesson of the day" box on the daily market page.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

esc = __import__("html").escape

LESSON_CSS = """
.prose{max-width:740px}.prose p{margin:12px 0}
.kicker{color:#c4b5fd;font-weight:700;font-size:13px;letter-spacing:.06em;text-transform:uppercase}
.hook{font-size:clamp(19px,3.2vw,23px);line-height:1.4;font-weight:600;margin:10px 0 18px}
.stats{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));margin:18px 0}
.stat{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}
.stat .v{font-size:26px;font-weight:800;font-family:"JetBrains Mono",ui-monospace,monospace;letter-spacing:-.02em}
.stat .l{font-size:12px;color:var(--dim)}
.viz{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin:16px 0}
.viz h3{margin:0 0 2px}.viz p.muted{font-size:13px;margin:0 0 8px}
.viz svg{display:block;width:100%;height:auto}
.viz text{fill:var(--dim);font:11px Poppins,system-ui,sans-serif}
.viz .lab{fill:var(--text);font-weight:600}
.viz .grid-l{stroke:#2b3a52;stroke-width:1}.viz .zero{stroke:#64748b;stroke-width:1}
.viz .hit{fill:transparent;cursor:crosshair}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--dim);margin:6px 0 0}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.do{background:rgba(51,140,237,.08);border:1px solid rgba(51,140,237,.35);border-radius:14px;padding:14px 18px;margin:18px 0}
.do h2{margin:0 0 6px;font-size:18px}
.lessons{display:grid;gap:12px}
.lesson-card{display:block;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;
text-decoration:none;color:var(--text)}
.lesson-card:hover{border-color:var(--primary)}
.lesson-card .n{color:#c4b5fd;font-weight:700;font-size:13px}
.lesson-card b{display:block;font-size:17px;margin:2px 0 4px}
.lesson-card span{color:var(--dim);font-size:14px}
table.wrap td,table.wrap th{white-space:normal}
.pager{display:flex;justify-content:space-between;gap:12px;margin-top:28px;flex-wrap:wrap}
.pager a{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px;text-decoration:none;font-size:14px}
details{margin:8px 0}summary{cursor:pointer;color:#c4b5fd;font-size:13px}
.tip{position:fixed;pointer-events:none;background:#0b1222;border:1px solid var(--line);color:var(--text);
font-size:12px;padding:6px 9px;border-radius:8px;opacity:0;transition:opacity .1s;z-index:9}
"""

TIP_JS = """<div class="tip" id="tip"></div><script>(function(){var t=document.getElementById('tip');
function show(el,x,y){t.textContent=el.getAttribute('data-tip');t.style.opacity=1;
t.style.left=Math.min(x+12,window.innerWidth-200)+'px';t.style.top=(y-36)+'px'}
document.querySelectorAll('[data-tip]').forEach(function(el){
el.addEventListener('mousemove',function(e){show(el,e.clientX,e.clientY)});
el.addEventListener('mouseleave',function(){t.style.opacity=0});
el.addEventListener('touchstart',function(e){var p=e.touches[0];show(el,p.clientX,p.clientY)},{passive:true});});})();</script>"""

BLUE, ORANGE, RED = "#338ced", "#e76624", "#eb6263"


# --------------------------------------------------------------------------- small SVG helpers

def _ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    span = hi - lo or 1
    step = 10 ** np.floor(np.log10(span / n))
    for m in (1, 2, 2.5, 5, 10):
        if span / (step * m) <= n:
            step *= m
            break
    start = np.floor(lo / step) * step
    out, v = [], start
    while v <= hi + 1e-9:
        out.append(round(float(v), 6))
        v += step
    return out


def hbars(items: list[tuple[str, float, str]], unit: str, label: str, fmt=lambda v: f"{v:,.0f}") -> str:
    """Horizontal bars, one measure. items: (name, value, color). Direct value labels."""
    W, rowh, L, R = 720, 44, 200, 70
    H = rowh * len(items) + 10
    vmax = max(abs(v) for _, v, _ in items) or 1
    parts = []
    for i, (name, v, col) in enumerate(items):
        y = 6 + i * rowh
        w = max(abs(v) / vmax * (W - L - R), 2)
        r = min(4, w / 2)
        parts.append(f'<text x="{L-10}" y="{y+rowh/2+4:.1f}" text-anchor="end" class="lab">{esc(name)}</text>'
                     f'<path d="M{L},{y+8} H{L+w-r:.1f} Q{L+w:.1f},{y+8} {L+w:.1f},{y+8+r:.1f} V{y+rowh-12-r:.1f} '
                     f'Q{L+w:.1f},{y+rowh-12} {L+w-r:.1f},{y+rowh-12} H{L} Z" fill="{col}"/>'
                     f'<text x="{L+w+8:.1f}" y="{y+rowh/2+4:.1f}" class="lab">{fmt(v)}{unit}</text>'
                     f'<rect class="hit" x="0" y="{y}" width="{W}" height="{rowh}" data-tip="{esc(name)}: {fmt(v)}{unit}"/>')
    return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{"".join(parts)}</svg>'


def scatter_halves(rows: list[dict]) -> str:
    W, H, L, R, T, B = 720, 420, 52, 16, 16, 44
    xs = [r["first_net"] for r in rows]
    ys = [r["second_net"] for r in rows]
    lo, hi = min(xs + ys + [0]), max(xs + ys + [0])
    tk = _ticks(lo, hi)
    lo, hi = min(lo, tk[0]), max(hi, tk[-1])
    sx = lambda v: L + (v - lo) / (hi - lo) * (W - L - R)  # noqa: E731
    sy = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    g = "".join(f'<line class="{"zero" if t == 0 else "grid-l"}" x1="{L}" x2="{W-R}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/>'
                f'<text x="{L-6}" y="{sy(t)+4:.1f}" text-anchor="end">{t:+.0f}%</text>'
                f'<line class="{"zero" if t == 0 else "grid-l"}" y1="{T}" y2="{H-B}" x1="{sx(t):.1f}" x2="{sx(t):.1f}"/>'
                f'<text x="{sx(t):.1f}" y="{H-B+16}" text-anchor="middle">{t:+.0f}%</text>' for t in tk)
    dots = "".join(f'<circle cx="{sx(r["first_net"]):.1f}" cy="{sy(r["second_net"]):.1f}" r="5" fill="{BLUE}" '
                   f'stroke="#1e293b" stroke-width="2" data-tip="{esc(r["symbol"])}: first half {r["first_net"]:+.1f}%, '
                   f'second half {r["second_net"]:+.1f}%"/>' for r in rows)
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Each stock: first-half result vs second-half result">{g}'
            f'<text x="{(L+W-R)/2:.1f}" y="{H-6}" text-anchor="middle">First half result →</text>'
            f'<text x="14" y="{(T+H-B)/2:.1f}" text-anchor="middle" transform="rotate(-90 14 {(T+H-B)/2:.1f})">Second half result →</text>'
            f'{dots}</svg>')


def risk_paths() -> str:
    """Illustration: account after 10 losing trades in a row, risking 1% vs 5% each."""
    W, H, L, R, T, B = 720, 300, 52, 90, 16, 36
    n = 10
    a = [100 * 0.99 ** k for k in range(n + 1)]
    b = [100 * 0.95 ** k for k in range(n + 1)]
    lo, hi = 50, 100
    sx = lambda k: L + k / n * (W - L - R)  # noqa: E731
    sy = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    g = "".join(f'<line class="grid-l" x1="{L}" x2="{W-R}" y1="{sy(t):.1f}" y2="{sy(t):.1f}"/>'
                f'<text x="{L-6}" y="{sy(t)+4:.1f}" text-anchor="end">₹{t:,.0f}k</text>' for t in (50, 60, 70, 80, 90, 100))
    g += "".join(f'<text x="{sx(k):.1f}" y="{H-12}" text-anchor="middle">{k}</text>' for k in range(0, n + 1, 2))
    def line(vals, col, name):
        d = "M" + " L".join(f"{sx(k):.1f},{sy(v):.1f}" for k, v in enumerate(vals))
        pts = "".join(f'<circle cx="{sx(k):.1f}" cy="{sy(v):.1f}" r="4" fill="{col}" stroke="#1e293b" stroke-width="2" '
                      f'data-tip="{name}: after {k} losses ₹{v:,.1f}k"/>' for k, v in enumerate(vals))
        return (f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2"/>{pts}'
                f'<text x="{sx(n)+8:.1f}" y="{sy(vals[-1])+4:.1f}" class="lab">{name}: ₹{vals[-1]:,.0f}k</text>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Account value after 10 straight losses, 1% vs 5% risk per trade">'
            f'{g}<text x="{(L+W-R)/2:.1f}" y="{H-0}" text-anchor="middle">losing trades in a row</text>'
            f'{line(a, BLUE, "1% risk")}{line(b, ORANGE, "5% risk")}</svg>')


# --------------------------------------------------------------------------- lessons

def build(ma: Path) -> list[dict]:
    o = json.loads((ma / "srt_stats.json").read_text())
    t, f = o["periods"]["test"], o["periods"]["full"]
    ha, ha3, srt = t["Heikin Ashi flip"], t["Heikin Ashi 3-confirm"], t["SRT"]
    fha, fha3, fsrt = f["Heikin Ashi flip"], f["Heikin Ashi 3-confirm"], f["SRT"]
    halves = None
    if (ma / "srt_stock_halves.json").exists():
        halves = json.loads((ma / "srt_stock_halves.json").read_text())
    cs = o["cost_sensitivity_test"]
    span = f"{o['data_from'][:4]}–{o['data_to'][:4]}"
    dd_cut = (1 - abs(srt["max_dd_pct"]) / abs(ha3["max_dd_pct"])) * 100
    lessons = []

    lessons.append(dict(
        slug="skip-range-days", n=1, title="Don't trade every day — skip the sideways days",
        short="Most intraday losses come from choppy, sideways days. Learn to spot them before the open.",
        tip="Most intraday losses happen on sideways days. Check the day type before you trade — on a range day, doing nothing is a valid plan.",
        hook=f"In our test, a popular indicator lost money on <b>{ha['losing_days_pct']:.0f}% of trading days</b>. Most of the damage came from days when the market just went sideways.",
        body=f"""
<h2>The problem</h2>
<p>On a sideways (range) day, price swings up and down inside a band. Signals that follow price — Heikin Ashi colours, moving-average
crosses, simple breakouts — keep flipping. You buy near the top of the swing, get stopped near the bottom, then sell near the bottom
and get stopped near the top. Each loss is small; together they are large.</p>
<div class="stats">
 <div class="stat"><div class="v">{ha['losing_days_pct']:.0f}%</div><div class="l">losing days: Heikin Ashi colour flip</div></div>
 <div class="stat"><div class="v">{ha3['losing_days_pct']:.0f}%</div><div class="l">losing days: Heikin Ashi 3-candle confirm</div></div>
 <div class="stat"><div class="v">{srt['losing_days_pct']:.0f}%</div><div class="l">losing days: skipping range days (SRT)</div></div>
</div>
<div class="viz"><h3>Share of days that lost money</h3>
<p class="muted">NIFTY 50, 5-minute candles, {o['split'][:4]}–{o['data_to'][:4]} (data never used to design the rules), after costs.</p>
{hbars([("Heikin Ashi flip", ha['losing_days_pct'], RED), ("Heikin Ashi 3-confirm", ha3['losing_days_pct'], RED),
        ("Skip range days (SRT)", srt['losing_days_pct'], BLUE)], "%", "Share of losing days by approach", lambda v: f"{v:.0f}")}
</div>
<h2>How to spot a likely range day</h2>
<p>One simple clue is the <b>Central Pivot Range (CPR)</b>, built from yesterday's high, low and close. When today's CPR is
<b>wide</b> compared with recent days, the market has tended to move sideways. When it is <b>narrow</b>, a one-way move has been more
likely. It is a tendency, not a guarantee — but it is known before 09:15.</p>
<p>Skipping range days cut the worst drawdown by about <b>{dd_cut:.0f}%</b> compared with Heikin Ashi 3-confirm in the same test.</p>""",
        do=["Check the day type every morning before you place a trade.",
            "On a range day, trade smaller or not at all — sitting out is a decision, not a failure.",
            "If you do trade a range day, expect breakouts to fail and keep stops beyond the obvious levels."]))

    lessons.append(dict(
        slug="fewer-trades", n=2, title="Fewer trades, smaller losses",
        short="Every trade costs money and adds a chance to be wrong. Over-trading quietly drains accounts.",
        tip="Every trade pays brokerage, taxes and slippage. If your plan needs many trades a day to work, the costs will likely win.",
        hook=f"Over {span}, one strategy took <b>{fha['trades']:,} trades</b> on NIFTY. A filtered one took <b>{fsrt['trades']:,}</b>. Guess which lost less.",
        body=f"""
<h2>The problem</h2>
<p>Each trade pays brokerage, STT, exchange charges, GST and slippage — whether it wins or loses. A strategy that trades
constantly needs a big edge on every trade just to cover those costs. Most don't have it.</p>
<div class="viz"><h3>Number of trades, {span}</h3>
<p class="muted">NIFTY 50, 5-minute candles, same data and same cost per trade for all three.</p>
{hbars([("Heikin Ashi flip", fha['trades'], RED), ("Heikin Ashi 3-confirm", fha3['trades'], RED),
        ("Filtered (SRT)", fsrt['trades'], BLUE)], "", "Number of trades by approach")}
</div>
<div class="stats">
 <div class="stat"><div class="v">{fha['net_pct']:+,.0f}%</div><div class="l">Heikin Ashi flip, total after costs</div></div>
 <div class="stat"><div class="v">{fha3['net_pct']:+,.0f}%</div><div class="l">Heikin Ashi 3-confirm, total</div></div>
 <div class="stat"><div class="v">{fsrt['net_pct']:+,.0f}%</div><div class="l">Filtered (SRT), total</div></div>
</div>
<p class="muted small">Totals are summed % moves per trade on the index, unleveraged — a way to compare approaches, not an account balance.</p>
<h2>Why fewer is better</h2>
<p>Waiting for conditions to line up removes most low-quality trades. You will miss some moves. That is the price of avoiding many
more bad ones — and in our tests, it was worth it.</p>""",
        do=["Set a maximum number of trades per day (for example 2) and stop when you reach it.",
            "Write down why you are taking each trade before you take it. If you can't, skip it.",
            "Track your monthly brokerage and taxes — seeing the total is often a shock."]))

    lessons.append(dict(
        slug="costs-decide", n=3, title="Your trading costs decide whether you can win",
        short="A strategy that breaks even at one cost level loses heavily at another. Know your real cost per trade.",
        tip="Know your real cost per round trip (brokerage + STT + charges + slippage). A small difference in cost can turn break-even into a big loss.",
        hook=f"The exact same trading rules, on the exact same days: <b>{cs.get('0.03%', 0):+.0f}%</b> at one cost level, <b>{cs.get('0.08%', 0):+.0f}%</b> at another.",
        body=f"""
<h2>The problem</h2>
<p>Most strategies have a thin edge — a small average gain per trade before costs. Costs are subtracted from every trade, so they
can wipe out that edge entirely. Stocks usually cost more to trade than index futures, and option buyers also pay the bid-ask
spread and time decay.</p>
<div class="viz"><h3>Same rules, different cost per round trip</h3>
<p class="muted">SRT on NIFTY, {o['split'][:4]}–{o['data_to'][:4]}, total result after costs.</p>
{hbars([(f"{k} per trade", v, BLUE if v >= 0 else RED) for k, v in cs.items()], "%", "Total result by cost per trade", lambda v: f"{v:+.1f}")}
</div>
<h2>A typical example (₹1,00,000 intraday stock trade, buy + sell)</h2>
<table class="wrap"><thead><tr><th>Charge</th><th class="num">Approx.</th></tr></thead><tbody>
<tr><td>Brokerage (₹20 per order at many discount brokers)</td><td class="num">₹40</td></tr>
<tr><td>STT (sell side)</td><td class="num">₹25</td></tr>
<tr><td>Exchange, SEBI, stamp duty, GST</td><td class="num">≈ ₹17</td></tr>
<tr><td>Slippage (fill a little worse than planned)</td><td class="num">₹20–50</td></tr>
<tr><td><b>All-in</b></td><td class="num"><b>≈ 0.1%</b></td></tr></tbody></table>
<p class="muted small">Approximate; rates change — use your broker's brokerage calculator for exact figures.</p>""",
        do=["Calculate your real all-in cost per round trip with your broker's calculator.",
            "Before using any strategy, check it still works after subtracting that cost from every trade.",
            "Prefer liquid instruments (tight spreads) and limit orders where sensible to cut slippage."]))

    if halves and "rank_correlation" in halves.get("summary", {}):
        hs = halves["summary"]
        r0 = halves["rows"][0]
        lessons.append(dict(
            slug="best-stock-lists", n=4, title="\"Best stocks\" lists are mostly luck",
            short="A stock that worked last month often doesn't next month. Short track records mislead.",
            tip="A stock that worked for a strategy last month often doesn't next month. Don't chase short-term 'best performer' lists.",
            hook=f"We ranked {hs['stocks']} stocks by how well a strategy did on them in one month, then checked the next month. The ranking had <b>no relation</b> to what happened next.",
            body=f"""
<h2>The test</h2>
<p>We split about 60 trading days ({r0['first_from']} to {r0['second_to']}) into two halves and ran the same rules on every
NIFTY 50 stock. If some stocks really suited the strategy, the winners of the first half should also do well in the second.</p>
<div class="viz"><h3>First half vs second half, one dot per stock</h3>
<p class="muted">If past results predicted future results, the dots would line up from bottom-left to top-right. They don't.</p>
{scatter_halves(halves['rows'])}
</div>
<div class="stats">
 <div class="stat"><div class="v">{hs['rank_correlation']:+.2f}</div><div class="l">rank correlation (0 = no relation)</div></div>
 <div class="stat"><div class="v">{hs['first_winners_also_second']}/{hs['first_winners']}</div><div class="l">first-half winners that won again</div></div>
 <div class="stat"><div class="v">{hs['random_pick_beats_top_pct']:.0f}%</div><div class="l">of random 10-stock picks did as well as the "top 10"</div></div>
</div>
<p>With only 10–20 trades per stock, results swing a lot by chance. A "top 10" list built from a month of results is mostly
measuring luck.</p>""",
            do=["Be sceptical of \"this strategy works best on these stocks\" claims built on a few weeks of data.",
                "Judge a method across many stocks and many months, not on its best examples.",
                "If a list keeps the same names month after month on fresh data, that starts to mean something."]))

    lessons.append(dict(
        slug="risk-small-fixed", n=len(lessons) + 1, title="Risk a small, fixed amount on every trade",
        short="Losing streaks happen to every trader. Position size decides whether they hurt or ruin you.",
        tip="Decide how much you can lose on one trade (for example 1% of capital) before entering, and size the position from the stop-loss distance.",
        hook="Long losing streaks are common for active traders. After ten losses in a row at 1% risk per trade you are down about 10%. At 5%, you've lost about 40%.",
        body="""
<h2>The problem</h2>
<p>Even a good method has losing streaks. In our tests, win rates were around 40–45% — so long runs of losses are normal, not
bad luck. What turns a streak into disaster is betting too much on each trade.</p>
<div class="viz"><h3>₹1,00,000 account after 10 losses in a row</h3>
<p class="muted">Illustration (simple maths, not market data): each loss takes 1% or 5% of what is left.</p>
""" + risk_paths() + f"""
<div class="legend"><span><i style="background:{BLUE}"></i>1% risk per trade</span><span><i style="background:{ORANGE}"></i>5% risk per trade</span></div>
</div>
<h2>How to size a position</h2>
<p><b>Shares = (capital × risk %) ÷ (entry − stop-loss)</b>. Example: ₹1,00,000 capital, 1% risk = ₹1,000. Entry ₹500, stop
₹490 → ₹10 risk per share → <b>100 shares</b>. If the stop is wider, you buy fewer shares — the rupee risk stays the same.</p>
<p>A deeper hole is also harder to climb out of: after a 40% loss you need a 67% gain just to get back to where you started.</p>""",
        do=["Pick a fixed risk per trade (many traders use 0.5–1% of capital) and never exceed it.",
            "Place the stop-loss where the trade idea is wrong, then calculate the quantity — not the other way round.",
            "Set a daily loss limit (for example 2–3%) and stop trading for the day when you hit it."]))
    return lessons


def lesson_page(les: dict, all_lessons: list[dict], head, nav, disclaimer: str) -> str:
    i = [x["slug"] for x in all_lessons].index(les["slug"])
    prev = all_lessons[i - 1] if i > 0 else None
    nxt = all_lessons[i + 1] if i + 1 < len(all_lessons) else None
    pager = ('<div class="pager">'
             + (f'<a href="/learn/{prev["slug"]}.html">← {esc(prev["title"])}</a>' if prev else "<span></span>")
             + (f'<a href="/learn/{nxt["slug"]}.html">{esc(nxt["title"])} →</a>' if nxt else
                '<a href="/market/">Today: trend day or range day? →</a>') + "</div>")
    do = "".join(f"<li>{esc(x)}</li>" for x in les["do"])
    title = f"Lesson {les['n']}: {les['title']} | Reduce Trading Losses"
    return head(title, les["short"], f"learn/{les['slug']}.html", LESSON_CSS) + nav("learn") + f"""
<main><article class="prose">
<div class="kicker">Loss-reduction lesson {les['n']} of {len(all_lessons)}</div>
<h1>{esc(les['title'])}</h1>
<p class="hook">{les['hook']}</p>
{les['body']}
<div class="do"><h2>What to do instead</h2><ul class="clean">{do}</ul></div>
<p class="muted small">Evidence comes from our own tests on NIFTY 50 data. Past results do not guarantee future results.
<a href="/market/heikin-ashi-vs-srt.html">How the tests were done →</a></p>
{pager}
{disclaimer}
</article></main>
{TIP_JS}
<footer>Education only · built from public market data</footer></body></html>
"""


def index_page(all_lessons: list[dict], head, nav, disclaimer: str) -> str:
    cards = "".join(f'<a class="lesson-card" href="/learn/{x["slug"]}.html"><span class="n">Lesson {x["n"]}</span>'
                    f'<b>{esc(x["title"])}</b><span>{esc(x["short"])}</span></a>' for x in all_lessons)
    return head("Trading Lessons: How to Reduce Intraday Losses (Backed by Data)",
                "Simple, data-backed lessons on why most intraday traders lose money and what to do instead. Education only.",
                "learn/", LESSON_CSS) + nav("learn") + f"""
<main><div class="prose">
<div class="kicker">Learn</div>
<h1>Learn: lose less first</h1>
<p class="hook">A SEBI study (2024) found about 9 in 10 individual F&amp;O traders lost money over three years. Most losses come from a
few repeatable mistakes. These lessons show each one with real test data — and what to do instead.</p>
<div class="lessons">{cards}</div>
<h2 style="margin-top:32px">Trading concepts, explained simply</h2>
<p>Stop-loss, RSI, ATR, CPR, VWAP, drawdown and more — what each one means in plain words, with live NIFTY charts and
what our own tests found.</p>
<a class="lesson-card" href="/learn/concepts/"><span class="n">Concepts A–Z</span><b>Browse all trading concepts →</b>
<span>Plain-English definitions, examples and live charts.</span></a>
<h2 style="margin-top:32px">Which indicators actually work?</h2>
<a class="lesson-card" href="/learn/tested.html"><span class="n">Tested on NIFTY</span><b>Every classic indicator signal, tested honestly →</b>
<span>RSI, MACD, Supertrend, Bollinger, Stochastic, VWAP, opening range and Heikin Ashi — 9 years of data, real costs.</span></a>
<p class="muted small" style="margin-top:18px">No stock tips, no buy or sell calls — just habits that, in our tests, reduced losses.</p>
{disclaimer}
</div></main>
<footer>Education only · built from public market data</footer></body></html>
"""


def lesson_of_day_box(all_lessons: list[dict], day) -> str:
    les = all_lessons[day.toordinal() % len(all_lessons)]
    return (f'<section class="card" style="margin-top:28px;border-color:rgba(139,92,246,.45)" aria-label="Lesson of the day">'
            f'<div class="muted small" style="color:#c4b5fd;font-weight:700">LESSON OF THE DAY</div>'
            f'<h3 style="margin:6px 0">{esc(les["title"])}</h3><p class="small" style="margin:0 0 8px">{esc(les["tip"])}</p>'
            f'<a href="/learn/{les["slug"]}.html">Read the lesson →</a> · <a href="/learn/">All lessons</a></section>')
