"""Backtest: Session Regime Trend (SRT) vs Heikin Ashi on NIFTY 50, 5-min, intraday."""
import glob, sys, itertools
import numpy as np, pandas as pd

import os
# 1-min NIFTY CSVs from github.com/technovusin/nifty50-historical-data
DATA = os.environ.get("NIFTY_1MIN_DIR", "nifty50-historical-data/1min")
COST_PCT = 0.0003          # 0.03% per round trip (brokerage+STT+slippage, futures-like)
TF = "5min"

def load():
    fs = sorted(glob.glob(f"{DATA}/*/*.csv"))
    df = pd.concat([pd.read_csv(f, usecols=["Timestamp","Open","High","Low","Close"]) for f in fs])
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])
    df = df.drop_duplicates("Timestamp").set_index("Timestamp").sort_index()
    df = df.between_time("09:15", "15:29")
    o = df.resample(TF, origin="start_day", offset="15min").agg(
        {"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
    o = o.between_time("09:15", "15:25")
    o["date"] = o.index.normalize()
    return o

def expiry_flags(dates):
    """Weekly NIFTY expiry: Thursday until Aug-2025, Tuesday from Sep-2025.
    If that weekday is a holiday, previous trading day."""
    ud = pd.Series(sorted(set(dates)))
    exp = set()
    wk = ud.dt.to_period("W")
    for _, g in ud.groupby(wk):
        d0 = g.iloc[0]
        wd = 1 if d0 >= pd.Timestamp("2025-09-01") else 3
        cand = g[g.dt.weekday <= wd]
        if len(cand): exp.add(cand.iloc[-1])
    return exp

# ---------------- Heikin Ashi baseline ----------------
def heikin_ashi(d):
    ha_c = (d.Open + d.High + d.Low + d.Close) / 4
    ha_o = np.empty(len(d)); ha_o[0] = (d.Open.iloc[0] + d.Close.iloc[0]) / 2
    hc = ha_c.values
    for i in range(1, len(d)):
        ha_o[i] = (ha_o[i-1] + hc[i-1]) / 2
    return pd.Series(ha_o, d.index), ha_c

def sig_ha(d, confirm=1):
    ho, hc = heikin_ashi(d)
    col = np.sign(hc - ho)
    if confirm > 1:
        c = col.rolling(confirm).sum()
        s = pd.Series(np.where(c == confirm, 1, np.where(c == -confirm, -1, np.nan)), d.index).ffill().fillna(0)
    else:
        s = col
    return s  # desired position at bar close

# ---------------- Session Regime Trend (new) ----------------
def atr(d, n):
    pc = d.Close.shift()
    tr = pd.concat([d.High-d.Low, (d.High-pc).abs(), (d.Low-pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1/n, adjust=False).mean()

def sig_srt(d, exp, er_n=12, er_th=0.30, atr_n=14, k=2.5, or_bars=3, max_trades=2,
            expiry_cut="13:30", lunch=("12:00","13:15"), use_lunch=True,
            exit_mean=True, cpr_q=None, bias=None, ctx=None):
    c = d.Close
    # Kaufman efficiency ratio -> regime (trend vs chop)
    er = (c - c.shift(er_n)).abs() / c.diff().abs().rolling(er_n).sum()
    a = atr(d, atr_n)
    tp = (d.High + d.Low + c) / 3
    g = d.groupby("date")
    twap = g.apply(lambda x: ((x.High+x.Low+x.Close)/3).expanding().mean()).reset_index(level=0, drop=True)
    barno = g.cumcount()
    orh = g.High.transform(lambda x: x.iloc[:or_bars].max())
    orl = g.Low.transform(lambda x: x.iloc[:or_bars].min())
    t = d.index.time
    import datetime as dt
    L0, L1 = dt.time.fromisoformat(lunch[0]), dt.time.fromisoformat(lunch[1])
    ecut = dt.time.fromisoformat(expiry_cut)
    last_entry = dt.time(14, 45); flat_t = dt.time(15, 10)
    isexp = d.date.isin(exp).values
    allow_long = np.ones(len(d), bool); allow_short = np.ones(len(d), bool); trade_day = np.ones(len(d), bool)
    if ctx is not None:
        cx = ctx.reindex(d.date.values)
        if cpr_q is not None:
            trade_day = (cx.cpr_rank.values <= cpr_q)
        if bias == "trend":
            allow_long = cx.up.values == 1; allow_short = cx.up.values == 0

    C, H, Lw, TW, ER, A, OH, OL, BN = (x.values for x in (c, d.High, d.Low, twap, er, a, orh, orl, barno))
    pos = np.zeros(len(d)); p = 0; stop = np.nan; ntr = 0; day = None
    dates = d.date.values
    for i in range(len(d)):
        if dates[i] != day:
            day = dates[i]; p = 0; ntr = 0; stop = np.nan
        ti = t[i]
        if ti >= flat_t:
            p = 0
        elif p != 0:
            # chandelier trail + mean-reversion exit through session mean
            if p == 1:
                stop = max(stop, H[i] - k*A[i])
                if C[i] < stop or (exit_mean and C[i] < TW[i]): p = 0
            else:
                stop = min(stop, Lw[i] + k*A[i])
                if C[i] > stop or (exit_mean and C[i] > TW[i]): p = 0
        if p == 0 and BN[i] >= or_bars and ntr < max_trades and ti <= last_entry:
            ok = ER[i] >= er_th and trade_day[i]
            if use_lunch and L0 <= ti < L1: ok = False
            if isexp[i] and ti >= ecut: ok = False
            if ok:
                if C[i] > OH[i] and C[i] > TW[i] and allow_long[i]:
                    p = 1; stop = C[i] - k*A[i]; ntr += 1
                elif C[i] < OL[i] and C[i] < TW[i] and allow_short[i]:
                    p = -1; stop = C[i] + k*A[i]; ntr += 1
        pos[i] = p
    return pd.Series(pos, d.index)

def daily_context(d):
    g = d.groupby("date")
    D = pd.DataFrame({"H": g.High.max(), "L": g.Low.min(), "C": g.Close.last()})
    P = (D.H + D.L + D.C) / 3; BC = (D.H + D.L) / 2; TC = 2*P - BC
    w = (TC - BC).abs() / P
    # CPR for day t built from day t-1; rank of width vs previous 60 days (0=narrowest)
    wt = w.shift()
    rank = wt.rolling(60).apply(lambda x: (x[:-1] < x[-1]).mean(), raw=True)
    up = (D.C.shift() > D.C.shift().rolling(20).mean()).astype(int)
    return pd.DataFrame({"cpr_rank": rank.fillna(0.5), "up": up})

# ---------------- engine ----------------
def run(d, pos, intraday=True):
    """pos = desired position at bar close; filled at next bar open. Flat at day end if intraday."""
    pos = pos.copy()
    if intraday:
        last = d.groupby("date").cumcount(ascending=False) == 0
        pos[last] = 0
    held = pos.shift().fillna(0)            # position held during bar i (entered at open i)
    # returns from open-to-open: use next open; approximate with close-to-close shifted by entry at open
    o = d.Open.values; cl = d.Close.values
    # P&L per bar in points: held position * (open_{i+1} - open_i); last bar of day: close - open
    nxt = np.r_[o[1:], cl[-1]]
    newday = np.r_[d.date.values[1:] != d.date.values[:-1], True]
    nxt = np.where(newday, cl, nxt)
    pnl = held.values * (nxt - o) / o
    hv = held.values; prev = np.r_[0, hv[:-1]]
    cost = ((hv != 0) & (hv != prev)) * COST_PCT   # full round-trip charged on entry bar
    r = pd.Series(pnl - cost, d.index)
    return r, held

def stats(r, held, d, name):
    daily = r.groupby(d.date).sum()
    eq = daily.cumsum()
    dd = (eq - eq.cummax()).min()
    # trade list
    h = held.values; tid = np.cumsum(np.r_[1, (h[1:] != h[:-1])]);
    tr = pd.Series(r.values).groupby(tid).sum()[pd.Series(h).groupby(tid).first() != 0]
    wins, losses = tr[tr > 0], tr[tr <= 0]
    yrs = (d.index[-1] - d.index[0]).days / 365.25
    return dict(name=name, ret_pct=eq.iloc[-1]*100, cagr_simple=eq.iloc[-1]/yrs*100, maxDD_pct=dd*100,
                trades=len(tr), win=len(wins)/max(len(tr),1)*100,
                PF=wins.sum()/abs(losses.sum()) if len(losses) else np.inf,
                gross_loss_pct=losses.sum()*100, avg_loss_bp=losses.mean()*1e4 if len(losses) else 0,
                worst_day_pct=daily.min()*100, losing_days_pct=(daily < 0).mean()*100,
                sharpe=daily.mean()/daily.std()*np.sqrt(252) if daily.std() > 0 else 0,
                ret_over_dd=eq.iloc[-1]/abs(dd) if dd < 0 else np.inf)

if __name__ == "__main__":
    d = load()
    print(d.shape, d.index[0], d.index[-1])
