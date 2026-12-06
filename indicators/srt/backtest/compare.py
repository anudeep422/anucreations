import pandas as pd, numpy as np, warnings; warnings.filterwarnings("ignore")
import bt
from bt import *
pd.set_option("display.width",250)
d = load(); exp = expiry_flags(d.date); ctx = daily_context(d)
P = dict(er_th=0.50, k=3.5, or_bars=6, max_trades=2, exit_mean=False, cpr_q=0.5, ctx=ctx)
cols=["name","ret_pct","maxDD_pct","trades","win","PF","gross_loss_pct","worst_day_pct","losing_days_pct","sharpe","ret_over_dd"]
for lbl, sub in [("OUT-OF-SAMPLE 2023-01 -> 2026-11", d[d.index>="2023-01-01"]), ("FULL 2017-04 -> 2026-11", d)]:
    rows=[]; keep={}
    for nm, s in [("Heikin Ashi flip", sig_ha(sub)), ("Heikin Ashi 3-confirm", sig_ha(sub,3)), ("SRT (new)", sig_srt(sub,exp,**P))]:
        r,h = run(sub,s); rows.append(stats(r,h,sub,nm)); keep[nm]=(r,h)
    print("\n=== "+lbl+" (cost 0.03%/round trip) ==="); print(pd.DataFrame(rows)[cols].round(2).to_string(index=False))
r,h = keep["SRT (new)"]
yr = r.groupby(d.index.year).sum()*100
dd = {}
for y in sorted(set(d.index.year)):
    m = d.index.year==y; dl = r[m].groupby(d.date[m]).sum().cumsum(); dd[y]=(dl-dl.cummax()).min()*100
print("\nSRT by year: ret% / maxDD%"); print(pd.DataFrame({"ret%":yr,"maxDD%":pd.Series(dd)}).round(2).T.to_string())
for c in [0.0005, 0.0008]:
    bt.COST_PCT=c; sub=d[d.index>="2023-01-01"]; r,h=run(sub,sig_srt(sub,exp,**P)); s=stats(r,h,sub,"")
    print(f"OOS cost {c*100:.2f}%: ret {s['ret_pct']:.1f}%  DD {s['maxDD_pct']:.1f}%  sharpe {s['sharpe']:.2f}")
