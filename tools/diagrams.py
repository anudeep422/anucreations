"""Explanation diagrams for concept pages (illustrations, not market data).

One consistent colour code across every diagram:
  blue  = gain / target / up / good        red    = loss / stop / down
  purple = levels and zones                 grey   = price
All text uses the page's text colours; colour marks carry the meaning alongside a label (never colour alone).
"""

from __future__ import annotations

import html

import numpy as np

esc = html.escape
UP, DOWN, LEVEL, PRICE, DIM, TEXT = "#338ced", "#eb6263", "#9887ef", "#cbd5e1", "#94a3b8", "#e2e8f0"
UPF, DOWNF, LEVF = "rgba(51,140,237,.16)", "rgba(235,98,99,.16)", "rgba(152,135,239,.16)"
FONT = "Poppins,system-ui,sans-serif"


def svg(w, h, body, label):
    return (f'<figure class="diagram"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}" '
            f'style="font-family:{FONT}">{body}</svg><figcaption>{esc(label)}</figcaption></figure>')


def t(x, y, s, col=TEXT, size=13, anchor="start", weight=500):
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{col}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{esc(s)}</text>')


def line(x1, y1, x2, y2, col=DIM, w=1.5, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{w}"{d}/>'


def rect(x, y, w, h, fill, rx=6, stroke="none"):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>'


def path(pts, col=PRICE, w=2.5):
    return (f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" stroke="{col}" '
            f'stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')


def dot(x, y, col, r=6):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{col}" stroke="#1e293b" stroke-width="2"/>'


def arrow(x1, y1, x2, y2, col=TEXT, w=2):
    ang = np.arctan2(y2 - y1, x2 - x1)
    a1, a2 = ang + 2.6, ang - 2.6
    return (line(x1, y1, x2, y2, col, w) +
            f'<path d="M{x2:.1f},{y2:.1f} L{x2+9*np.cos(a1):.1f},{y2+9*np.sin(a1):.1f} '
            f'L{x2+9*np.cos(a2):.1f},{y2+9*np.sin(a2):.1f} Z" fill="{col}"/>')


def candle(x, o, h, l, c, w=14, sy=lambda v: v):
    col = UP if c >= o else DOWN
    top, bot = sy(max(o, c)), sy(min(o, c))
    return (line(x, sy(h), x, sy(l), col, 1.6) + rect(x - w / 2, top, w, max(bot - top, 2), col, 2))


def walk(n, seed, drift=0.0, vol=1.0):
    rng = np.random.default_rng(seed)
    return np.cumsum(rng.normal(drift, vol, n))


def scale(vals, lo_px, hi_px):
    lo, hi = float(np.min(vals)), float(np.max(vals))
    return lambda v: hi_px - (v - lo) / (hi - lo or 1) * (hi_px - lo_px)


# --------------------------------------------------------------------------- diagrams

def stop_loss():
    W, H = 720, 300
    entry, stop, target = 170, 238, 70
    p = [(60, entry), (120, entry - 8), (170, entry + 12), (230, entry - 20), (290, entry - 6), (350, entry - 40),
         (410, entry - 30), (470, entry - 70), (530, entry - 62), (590, target + 4), (640, target)]
    b = (rect(40, target - 14, 620, 28, UPF, 4) + line(40, target, 660, target, UP, 2, "6 5") +
         rect(40, stop - 14, 620, 28, DOWNF, 4) + line(40, stop, 660, stop, DOWN, 2, "6 5") +
         line(40, entry, 660, entry, DIM, 1.5, "2 4") + path(p) + dot(60, entry, PRICE) +
         t(668, target + 4, "Target", UP, 13, weight=700) + t(668, entry + 4, "Entry", DIM, 13, weight=600) +
         t(668, stop + 4, "Stop-loss", DOWN, 13, weight=700) +
         t(120, stop + 36, "If price falls here, you exit — the loss is capped at a size you chose in advance.", DIM, 12) +
         t(200, target - 24, "Exit with profit at the target", UP, 12))
    return svg(W + 60, H + 20, b, "Entry, stop-loss and target: the stop caps the loss before it grows")


def position_sizing():
    W = 760
    b = t(20, 28, "Same ₹2,000 risk — the stop distance decides the quantity", TEXT, 15, weight=700)
    for i, (stop, risk, shares, col) in enumerate([("Stop ₹12 away", 12, 166, UP), ("Stop ₹30 away", 30, 66, LEVEL)]):
        y = 60 + i * 120
        b += rect(20, y, 330, 90, "#172033", 12, "#334155")
        b += t(36, y + 28, stop, col, 14, weight=700)
        b += t(36, y + 52, f"₹2,000 ÷ ₹{risk} per share", DIM, 13)
        b += t(36, y + 76, f"= {shares} shares", TEXT, 16, weight=700)
        bw = shares * 2.1
        b += rect(380, y + 20, bw, 50, col, 6) + t(380 + bw + 10, y + 50, f"{shares} shares", TEXT, 13, weight=600)
    b += t(20, 320, "Wider stop → fewer shares. If either stop is hit, you lose about ₹2,000 (plus costs).", DIM, 12)
    return svg(W, 335, b, "Position sizing: a fixed rupee risk divided by the stop distance gives the number of shares")


def risk_reward():
    W, H = 720, 300
    y_entry, y_stop, y_tgt = 170, 230, 50
    b = (rect(250, y_tgt, 120, y_entry - y_tgt, UPF, 8, UP) + rect(250, y_entry, 120, y_stop - y_entry, DOWNF, 8, DOWN) +
         line(200, y_entry, 420, y_entry, TEXT, 2) + t(430, y_entry + 5, "Entry ₹1,200", TEXT, 13, weight=600) +
         t(430, y_tgt + 5, "Target ₹1,230", UP, 13, weight=700) + t(430, y_stop + 5, "Stop ₹1,185", DOWN, 13, weight=700) +
         t(310, (y_tgt + y_entry) / 2 + 5, "Reward ₹30", UP, 14, "middle", 700) +
         t(310, (y_entry + y_stop) / 2 + 5, "Risk ₹15", DOWN, 14, "middle", 700) +
         t(60, 120, "1 : 2", TEXT, 40, weight=800) + t(60, 148, "risk : reward", DIM, 13) +
         t(60, 270, "You need to win more than 1 in 3 trades to break even (before costs).", DIM, 12))
    return svg(W, H, b, "Risk-reward: risk ₹15 to aim for ₹30 is a 1:2 ratio")


def win_rate():
    W = 760
    A = [1] * 7 + [-3] * 3
    B = [2.5] * 4 + [-1] * 6
    b = ""
    for i, (name, trades, res, col) in enumerate([("Method A — wins 70%", A, "−₹200 per trade on average", DOWN),
                                                  ("Method B — wins 40%", B, "+₹400 per trade on average", UP)]):
        y0 = 40 + i * 170
        mid = y0 + 70
        b += t(20, y0, name, TEXT, 14, weight=700) + line(20, mid, 520, mid, DIM, 1)
        for k, v in enumerate(trades):
            h = abs(v) * 18
            x = 30 + k * 48
            b += rect(x, mid - h if v > 0 else mid, 34, h, UP if v > 0 else DOWN, 4)
        b += t(540, mid + 5, res, col, 14, weight=700)
    b += t(20, 362, "Each bar is one trade (₹1,000 units). Winning often doesn't help if the losses are bigger.", DIM, 12)
    return svg(W, 378, b, "Win rate vs expectancy: a 70% win rate can lose money; a 40% win rate can make money")


def profit_factor():
    W = 720
    b = (t(20, 30, "Total won vs total lost", TEXT, 15, weight=700) +
         rect(170, 60, 434, 44, UP, 6) + t(20, 88, "Winning trades", TEXT, 13, weight=600) + t(612, 88, "₹62,000", TEXT, 13, weight=700) +
         rect(170, 124, 350, 44, DOWN, 6) + t(20, 152, "Losing trades", TEXT, 13, weight=600) + t(528, 152, "₹50,000", TEXT, 13, weight=700) +
         t(20, 220, "Profit factor = 62,000 ÷ 50,000 = 1.24", TEXT, 18, weight=800) +
         t(20, 248, "Above 1 = made money · below 1 = lost money", DIM, 13))
    return svg(W, 265, b, "Profit factor compares total winnings with total losses")


def drawdown():
    W, H = 760, 300
    pts = [(40, 200), (110, 160), (170, 120), (230, 90), (300, 140), (360, 190), (420, 170), (490, 120), (560, 80), (640, 60)]
    b = (path(pts) + dot(230, 90, UP) + dot(360, 190, DOWN) + line(230, 90, 640, 90, UP, 1.5, "5 5") +
         arrow(380, 92, 380, 186, DOWN) + t(392, 145, "Drawdown −20%", DOWN, 13, weight=700) +
         t(200, 76, "Peak", UP, 12, weight=600) + t(330, 214, "Bottom", DOWN, 12, weight=600))
    b += t(470, 230, "Gain needed to get back:", TEXT, 13, weight=700)
    for i, (dd, need) in enumerate([(10, 11), (20, 25), (50, 100)]):
        y = 250 + i * 18
        b += t(470, y + 4, f"−{dd}%", DOWN, 12, weight=600) + rect(520, y - 6, need * 1.7, 10, UP, 3) + t(530 + need * 1.7, y + 4, f"+{need}%", UP, 12, weight=600)
    return svg(W, 310, b, "Drawdown: the fall from a peak, and why big falls are hard to recover from")


def costs():
    W = 760
    parts = [("Brokerage", 40, LEVEL), ("STT", 25, "#e76624"), ("Exchange, stamp, GST", 17, "#00a888"), ("Slippage", 30, DIM)]
    b = t(20, 30, "One ₹1,00,000 intraday round trip — about ₹110 in costs (≈0.1%)", TEXT, 15, weight=700)
    x = 20
    for name, v, col in parts:
        w = v * 6
        b += rect(x, 60, w - 2, 46, col, 4)
        x += w
    y = 140
    for name, v, col in parts:
        b += rect(20, y - 11, 14, 14, col, 3) + t(42, y, f"{name} ≈ ₹{v}", TEXT, 13)
        y += 24
    b += t(360, 150, "×100 trades a month ≈ ₹11,000", DOWN, 16, weight=800)
    b += t(360, 176, "Approximate figures — check your broker's calculator.", DIM, 12)
    return svg(W, 245, b, "Trading costs: small tolls on every trade that add up")


def support_resistance():
    W, H = 760, 300
    sup, res = 220, 100
    p = [(40, 200), (90, 120), (140, 205), (190, 110), (240, 214), (290, 104), (340, 196), (390, 90), (430, 60),
         (480, 96), (530, 102), (580, 54), (640, 40)]
    b = (rect(30, res - 12, 380, 24, DOWNF, 4) + rect(30, sup - 12, 380, 24, UPF, 4) +
         rect(410, res - 12, 260, 24, UPF, 4) + path(p) +
         t(36, res - 18, "Resistance — rises keep stalling here", DOWN, 12, weight=700) +
         t(36, sup + 30, "Support — falls keep stopping here", UP, 12, weight=700) +
         t(440, res + 40, "Broken resistance often", UP, 12, weight=600) + t(440, res + 56, "turns into support", UP, 12, weight=600) +
         arrow(395, 98, 420, 66, TEXT))
    return svg(W, H, b, "Support and resistance: price bounces between a floor and a ceiling until one breaks")


def pivots():
    W = 760
    levels = [("R2", 26133), ("R1", 26033), ("Pivot", 25867), ("S1", 25733), ("S2", 25567)]
    sy = lambda v: 40 + (26200 - v) / 700 * 230  # noqa: E731
    b = candle(110, 25750, 26000, 25700, 25900, 22, sy) + t(110, 290, "Yesterday", DIM, 12, "middle")
    b += t(140, sy(26000) + 4, "High 26,000", DIM, 11) + t(140, sy(25700) + 4, "Low 25,700", DIM, 11) + t(140, sy(25900) + 4, "Close 25,900", DIM, 11)
    b += arrow(250, 160, 320, 160, DIM)
    for name, v in levels:
        col = DOWN if name.startswith("R") else UP if name.startswith("S") else LEVEL
        b += line(340, sy(v), 640, sy(v), col, 2.5 if name == "Pivot" else 2) + t(650, sy(v) + 4, f"{name} {v:,}", col, 13, weight=700)
    b += t(340, 300, "Today's levels — calculated before the market opens", TEXT, 12, weight=600)
    return svg(W, 315, b, "Pivot points: yesterday's high, low and close become today's support and resistance levels")


def cpr():
    W = 760
    b = ""
    for i, (name, gap, desc, col) in enumerate([("Narrow CPR", 8, "Often a trending day", UP), ("Wide CPR", 46, "Often a sideways day", LEVEL)]):
        x0 = 20 + i * 380
        b += rect(x0, 20, 350, 250, "#172033", 12, "#334155") + t(x0 + 18, 48, name, col, 15, weight=700)
        mid = 150
        b += rect(x0 + 18, mid - gap / 2, 314, gap, LEVF, 2, LEVEL)
        if i == 0:
            pts = [(x0 + 30, mid), (x0 + 80, mid - 6), (x0 + 120, mid + 4), (x0 + 170, mid - 30), (x0 + 220, mid - 52),
                   (x0 + 270, mid - 70), (x0 + 320, mid - 92)]
        else:
            pts = [(x0 + 30, mid), (x0 + 70, mid - 40), (x0 + 110, mid + 36), (x0 + 150, mid - 34), (x0 + 190, mid + 40),
                   (x0 + 230, mid - 30), (x0 + 270, mid + 30), (x0 + 320, mid - 10)]
        b += path(pts) + t(x0 + 18, 255, desc, TEXT, 13, weight=600)
    return svg(W, 285, b, "CPR width: a narrow band often comes before a trending day; a wide band before a sideways day")


def moving_average():
    W, H = 760, 290
    n = 80
    r = walk(n, 4, 0.25, 2.2)
    ma = np.convolve(r, np.ones(10) / 10, mode="full")[:n]
    ma[:9] = np.nan
    sy = scale(r, 30, 250)
    xs = np.linspace(40, 680, n)
    b = path(list(zip(xs, sy(r))), PRICE, 1.8)
    b += path([(x, sy(v)) for x, v in zip(xs, ma) if not np.isnan(v)], UP, 3)
    b += t(690, sy(r[-1]) + 4, "Price", PRICE, 12, weight=600) + t(690, sy(ma[-1]) + 18, "Average", UP, 12, weight=700)
    b += t(40, 278, "The average line smooths out daily noise. Price above a rising average = uptrend.", DIM, 12)
    return svg(W + 40, H, b, "A moving average smooths noisy prices into a clear trend line")


def rsi_gauge():
    W, H = 720, 300
    cx, cy, R = 360, 240, 170
    def arc(a0, a1, col):
        p0 = (cx - R * np.cos(np.pi * a0 / 100), cy - R * np.sin(np.pi * a0 / 100))
        p1 = (cx - R * np.cos(np.pi * a1 / 100), cy - R * np.sin(np.pi * a1 / 100))
        return f'<path d="M{p0[0]:.1f},{p0[1]:.1f} A{R},{R} 0 0 1 {p1[0]:.1f},{p1[1]:.1f}" fill="none" stroke="{col}" stroke-width="26"/>'
    b = arc(0, 30, UP) + arc(30.6, 69.4, "#475569") + arc(70, 100, DOWN)
    ang = np.pi * 63 / 100
    b += arrow(cx, cy, cx - (R - 30) * np.cos(ang), cy - (R - 30) * np.sin(ang), TEXT, 3) + dot(cx, cy, TEXT, 8)
    b += (t(cx - R - 10, cy + 26, "0", DIM, 12, "middle") + t(cx + R + 10, cy + 26, "100", DIM, 12, "middle") +
          t(cx - R - 26, cy - 44, "Oversold", UP, 13, "end", 700) + t(cx - R - 26, cy - 28, "below 30", UP, 12, "end") +
          t(cx + R + 26, cy - 44, "Overbought", DOWN, 13, "start", 700) + t(cx + R + 26, cy - 28, "above 70", DOWN, 12, "start") +
          t(cx, cy - R - 16, "Balanced around 50", DIM, 12, "middle") + t(cx, cy + 40, "Example reading: 63", TEXT, 14, "middle", 700))
    return svg(W, H, b, "RSI is like a speedometer from 0 to 100")


def macd():
    W, H = 760, 280
    n = 90
    x = np.linspace(0, 3 * np.pi, n)
    fast = np.sin(x) * 60
    slow = np.sin(x - 0.6) * 50
    sy = lambda v: 140 - v  # noqa: E731
    xs = np.linspace(40, 680, n)
    b = line(40, 140, 680, 140, "#475569", 1)
    b += "".join(rect(xx - 2, min(sy(f), sy(s)), 4, abs(f - s), UPF if f > s else DOWNF, 1) for xx, f, s in zip(xs, fast, slow))
    b += path(list(zip(xs, sy(fast))), UP, 2.5) + path(list(zip(xs, sy(slow))), "#e76624", 2.5)
    cross = [i for i in range(1, n) if (fast[i] - slow[i]) * (fast[i - 1] - slow[i - 1]) < 0]
    for i in cross:
        up = fast[i] > slow[i]
        b += dot(xs[i], sy(fast[i]), UP if up else DOWN, 7)
    b += t(690, sy(fast[-1]) + 4, "MACD", UP, 12, weight=700) + t(690, sy(slow[-1]) + 18, "Signal", "#e76624", 12, weight=700)
    b += t(40, 268, "Blue dot: MACD crosses above signal (push building). Red dot: crosses below (push fading).", DIM, 12)
    return svg(W + 40, H, b, "MACD: the gap between a fast and a slow line shows momentum building or fading")


def atr():
    W, H = 760, 290
    data = [(100, 104, 98, 103), (103, 107, 101, 102), (102, 103, 96, 97), (100, 109, 99, 108), (108, 110, 104, 105), (105, 106, 100, 101)]
    sy = lambda v: 262 - (v - 95) * 12.5  # noqa: E731
    b = ""
    for i, (o, h, l, c) in enumerate(data):
        x = 90 + i * 100
        b += candle(x, o, h, l, c, 26, sy)
        prev = data[i - 1][3] if i else o
        top, bot = max(h, prev), min(l, prev)
        b += line(x + 24, sy(top), x + 24, sy(bot), LEVEL, 2) + t(x + 30, sy((top + bot) / 2) + 4, f"{top - bot:.0f}", LEVEL, 12, weight=700)
        if i == 3:
            b += t(x - 60, sy(109) - 10, "Gap up counts too", DIM, 11)
    b += t(40, 30, "True range of each day (purple), including gaps from yesterday's close", TEXT, 13, weight=700)
    b += t(40, 280, "ATR = the average of these ranges ≈ the stock's normal daily move.", DIM, 12)
    return svg(W, H + 10, b, "ATR: the average true range shows how much price normally moves in a day")


def vwap():
    W, H = 760, 290
    n = 70
    r = 100 + walk(n, 11, 0.12, 0.9)
    vw = np.cumsum(r) / np.arange(1, n + 1)
    sy = scale(np.r_[r, vw], 30, 240)
    xs = np.linspace(40, 680, n)
    above = "".join(rect(x - 4.6, min(sy(a), sy(v)), 9.2, abs(sy(a) - sy(v)), UPF if a > v else DOWNF, 0) for x, a, v in zip(xs, r, vw))
    b = above + path(list(zip(xs, sy(r))), PRICE, 1.8) + path(list(zip(xs, sy(vw))), "#e76624", 3)
    b += t(690, sy(r[-1]) + 4, "Price", PRICE, 12, weight=600) + t(690, sy(vw[-1]) + 4, "VWAP", "#e76624", 12, weight=700)
    b += t(40, 268, "Blue shade: price above VWAP — buyers in control. Red shade: below — sellers in control.", DIM, 12)
    b += t(40, 22, "09:15", DIM, 11) + t(680, 22, "15:30", DIM, 11, "end")
    return svg(W + 40, H, b, "VWAP: the day's average price; being above or below it shows who is in control")


def opening_range():
    W, H = 760, 300
    orh, orl = 110, 170
    p = [(40, 140), (60, 115), (80, 165), (100, 125), (120, 160), (140, 118), (160, 150), (200, 140), (240, 130),
         (280, 150), (320, 118), (360, 100), (400, 92), (450, 80), (500, 86), (560, 60), (640, 44)]
    b = (rect(40, orh, 120, orl - orh, LEVF, 6, LEVEL) + line(160, orh, 680, orh, LEVEL, 1.5, "5 5") +
         line(160, orl, 680, orl, LEVEL, 1.5, "5 5") + path(p) + dot(360, 100, UP, 7) +
         line(360, 132, 680, 132, DOWN, 2, "6 5") +
         t(48, orh - 10, "First 30 min", LEVEL, 12, weight=700) + t(48, orl + 18, "09:15–09:45", DIM, 11) +
         t(190, 52, "Close above the range high → possible buy", UP, 12, weight=700) + arrow(330, 60, 354, 94, UP, 1.6) +
         t(520, 150, "Stop below recent swing", DOWN, 12, weight=600) +
         t(40, 280, "On choppy days many breakouts fail — that's why traders add a day-type filter.", DIM, 12))
    return svg(W, H, b, "Opening range breakout: wait for the first 30 minutes, then follow a clean break")


def heikin_ashi():
    W, H = 760, 300
    # designed path: an uptrend with small pullbacks, then a downtrend with small bounces
    c = np.array([100, 101.6, 101.0, 102.9, 104.4, 103.7, 105.6, 107.2, 106.5, 108.3,
                  107.0, 105.4, 106.1, 104.2, 102.6, 103.3, 101.4])
    o = np.r_[99.4, c[:-1]]
    h = np.maximum(o, c) + 0.5
    l = np.minimum(o, c) - 0.5
    hc = (o + h + l + c) / 4
    ho = np.empty(len(c))
    ho[0] = (o[0] + c[0]) / 2
    for i in range(1, len(c)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    hh, hl = np.maximum.reduce([h, ho, hc]), np.minimum.reduce([l, ho, hc])
    sy = scale(np.r_[h, l], 50, 250)
    b = t(40, 30, "Normal candles", TEXT, 14, weight=700) + t(410, 30, "Heikin Ashi (smoothed)", TEXT, 14, weight=700)
    for i in range(len(c)):
        b += candle(50 + i * 21, o[i], h[i], l[i], c[i], 12, sy)
        b += candle(420 + i * 21, ho[i], hh[i], hl[i], hc[i], 12, sy)
    b += t(40, 285, "Same prices. Heikin Ashi hides small pullbacks — trends look cleaner, but signals arrive later.", DIM, 12)
    return svg(W, H, b, "Normal candles vs Heikin Ashi candles built from the same prices")


def backtesting():
    W = 760
    b = t(20, 30, "A fair test, like exams", TEXT, 15, weight=700)
    segs = [(20, 330, "2017 – 2022", "Tune the rules", "practice papers", LEVEL, LEVF),
            (350, 210, "2023 – 2026", "Test once", "the real exam", UP, UPF),
            (560, 180, "From today", "Paper trade", "live, recorded", "#e76624", "rgba(231,102,36,.16)")]
    for x, w, yrs, what, note, col, fill in segs:
        b += rect(x, 50, w - 6, 80, fill, 10, col) + t(x + 14, 76, yrs, col, 13, weight=700)
        b += t(x + 14, 100, what, TEXT, 14, weight=700) + t(x + 14, 120, note, DIM, 12)
    b += arrow(40, 160, 720, 160, DIM)
    b += t(20, 196, "Overfitting = tweaking rules until they ace the practice papers — then failing the real exam.", DOWN, 13, weight=600)
    b += t(20, 220, "Always include costs, never peek at the test years while tuning, and judge on many trades.", DIM, 12)
    return svg(W, 235, b, "Backtesting fairly: tune on old data, test once on unseen data, then paper trade forward")


def supertrend():
    W, H = 760, 300
    up = [(40, 200), (90, 180), (140, 190), (190, 160), (240, 150), (290, 130), (330, 140)]
    dn = [(330, 140), (370, 175), (420, 200), (470, 190), (520, 215), (570, 230), (620, 222), (680, 240)]
    st_up = [(40, 232), (90, 222), (140, 222), (190, 200), (240, 190), (290, 172), (330, 172)]
    st_dn = [(370, 120), (420, 132), (470, 132), (520, 160), (570, 175), (620, 175), (680, 190)]
    b = path(up + dn[1:]) + path(st_up, UP, 3) + path(st_dn, DOWN, 3) + dot(370, 175, DOWN, 7)
    b += (t(60, 252, "Line below price = uptrend", UP, 12, weight=700) +
          t(470, 112, "Line above price = downtrend", DOWN, 12, weight=700) +
          t(382, 200, "Close through the line → flip", TEXT, 12, weight=600) +
          t(40, 285, "The line keeps an ATR-based distance and only flips when price clearly breaks it.", DIM, 12))
    return svg(W, H + 5, b, "Supertrend: a trailing line that flips sides when the trend breaks")


def bollinger():
    W, H = 760, 300
    n = 90
    x = np.linspace(0, 1, n)
    vol = np.where(x < 0.45, 6, np.where(x < 0.6, 2.5, 9))
    rng = np.random.default_rng(3)
    mid = 150 - np.where(x < 0.6, 10 * np.sin(x * 12), 10 * np.sin(7.2) + (x - 0.6) * 260)
    price = mid + rng.normal(0, 1, n) * vol * 0.6
    xs = np.linspace(40, 680, n)
    upper, lower = mid - 2 * vol, mid + 2 * vol
    band = "M" + " L".join(f"{a:.1f},{u:.1f}" for a, u in zip(xs, upper)) + " L" + " L".join(
        f"{a:.1f},{l_:.1f}" for a, l_ in zip(xs[::-1], lower[::-1])) + " Z"
    b = f'<path d="{band}" fill="{LEVF}" stroke="none"/>'
    b += path(list(zip(xs, upper)), LEVEL, 1.6) + path(list(zip(xs, lower)), LEVEL, 1.6) + path(list(zip(xs, mid)), DIM, 1.4)
    b += path(list(zip(xs, price)), PRICE, 2)
    b += (t(360, 104, "Squeeze: calm market", LEVEL, 12, "middle", 700) +
          t(560, 60, "Price can ride the band", UP, 12, weight=700) +
          t(40, 285, "Wide band = jumpy market · narrow band = calm. A band touch alone is not a signal.", DIM, 12))
    return svg(W, H + 5, b, "Bollinger Bands widen when prices are jumpy and narrow when they are calm")


def stochastic():
    W = 760
    b = t(20, 30, "Where is the close within the last 14 candles' range?", TEXT, 15, weight=700)
    for i, (pct, label, col) in enumerate([(92, "Close near the top → about 92 (\u201coverbought\u201d)", DOWN),
                                           (50, "Close in the middle → about 50", DIM),
                                           (12, "Close near the bottom → about 12 (\u201coversold\u201d)", UP)]):
        y = 60 + i * 70
        b += rect(20, y, 360, 34, "#172033", 8, "#334155")
        b += rect(20 + 360 * 0.8, y, 360 * 0.2, 34, DOWNF, 0) + rect(20, y, 360 * 0.2, 34, UPF, 0)
        b += line(20 + pct / 100 * 360, y - 6, 20 + pct / 100 * 360, y + 40, col, 3)
        b += t(400, y + 22, label, col if col != DIM else TEXT, 13, weight=600)
    b += t(20, 278, "Lowest low", DIM, 11) + t(380, 278, "Highest high", DIM, 11, "end")
    b += t(20, 300, "It measures how stretched price is — not where it goes next.", DIM, 12)
    return svg(W, 315, b, "Stochastic: the close's position inside the recent high-low range, from 0 to 100")


DIAGRAMS = {
    "stop-loss": stop_loss, "position-sizing": position_sizing, "risk-reward-ratio": risk_reward,
    "win-rate-and-expectancy": win_rate, "profit-factor": profit_factor, "drawdown": drawdown,
    "trading-costs-and-slippage": costs, "support-and-resistance": support_resistance, "pivot-points": pivots,
    "central-pivot-range": cpr, "moving-average": moving_average, "relative-strength-index": rsi_gauge,
    "macd": macd, "average-true-range": atr, "vwap": vwap, "opening-range": opening_range,
    "heikin-ashi": heikin_ashi, "backtesting": backtesting,
    "supertrend": supertrend, "bollinger-bands": bollinger, "stochastic-oscillator": stochastic,
}


def diagram(slug: str) -> str:
    f = DIAGRAMS.get(slug)
    return f() if f else ""
