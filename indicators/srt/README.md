# Session Regime Trend (SRT): a new intraday indicator for NSE

SRT is a new intraday indicator for NIFTY, BANKNIFTY and F&O stocks on 5‑minute charts. It is built to stop the main way Heikin Ashi loses money intraday: it keeps flipping colour in sideways markets.

## Why Heikin Ashi loses intraday

On 5‑minute NIFTY (2017–2026), flipping long/short on HA candle colour gives:

- about 45,000 trades;
- a 26% win rate;
- losses on 82% of days.

Even with a 3‑candle confirmation filter it still loses heavily after costs. Most HA losses come from **range days**, where it buys the top and sells the bottom again and again.

## The SRT idea: only trade when three separate filters agree

| Layer | Rule | What it removes |
|---|---|---|
| **Day filter** | Today's **CPR width** (built from yesterday's high, low and close) is in the narrowest 50% of the last 60 days | Range days. A narrow CPR is a known Indian‑market sign of a likely trend day. This was the biggest single improvement in testing. |
| **Bar filter** | **Kaufman Efficiency Ratio** (12 bars) ≥ 0.50 | Churning, low‑quality moves |
| **Structure** | Close breaks the **30‑min Opening Range** *and* is on the right side of the **session TWAP** | Fake moves against the day's value area |
| **NSE timing** | No entries in the first 30 min, during the lunch lull (12:00–13:15), or after 13:30 on **weekly‑expiry day** (pinning). Flat by 15:10. | Market‑structure noise specific to India |
| **Exit** | Trailing stop at 3.5×ATR(14). At most 2 entries per day. | Overtrading and large single losses |

## Backtest: real NIFTY 50 data, 5‑min bars, 3 Apr 2017 – 30 Nov 2026

- **Cost:** 0.03% per round trip (brokerage, STT and slippage, futures‑like).
- **Execution:** signal on bar close, filled at the next bar's open, intraday only.
- **Tuning:** all tuning used **2017–2022 only**. The chosen settings sit in the middle of a range of profitable settings, not at the single best point. **2023–2026 was tested once, untouched.**

### Unseen data (2023 – Nov 2026): the honest test

| | Return | Max drawdown | Trades | Win % | Losing days | Worst day |
|---|---|---|---|---|---|---|
| Heikin Ashi flip | −557% | −556% | 18,178 | 25% | 83% | −2.5% |
| Heikin Ashi 3‑confirm | −236% | −239% | 7,964 | 31% | 70% | −2.7% |
| **SRT (new)** | **−4.2%** | **−13.3%** | 473 | 40% | **23%** | **−1.4%** |

### Full period (2017 – 2026)

| | Return | Max drawdown | Profit factor | Sharpe |
|---|---|---|---|---|
| Heikin Ashi flip | −1332% | −1332% | 0.56 | −11.8 |
| Heikin Ashi 3‑confirm | −524% | −526% | 0.72 | −4.9 |
| **SRT (new)** | **+34.7%** | **−13.3%** | **1.22** | **0.78** |

Returns are summed % moves of the index per trade (unleveraged), not compounded.

**SRT by year (% return):** 2017 −6.0 · 2018 +4.5 · 2019 +13.0 · 2020 +14.3 · 2021 +1.8 · 2022 +11.3 · 2023 +1.8 · 2024 +1.7 · **2025 −8.5** · 2026 +0.9

## Honest verdict

- ✅ **Fewer losses than Heikin Ashi:** clearly yes. Drawdown fell about 97%, losing days fell from 83% to 23%, the worst day is about half as bad, and there are about 40× fewer trades.
- ⚠️ **Profitable on its own:** not proven. It made money in 2017–2022, but on unseen 2023–2026 data it is roughly **breakeven** (−4%). 2025 was its worst year; NSE moved weekly expiry from Thursday to Tuesday in Sept 2025, and markets were choppy.
- ⚠️ **Costs matter a lot.** At 0.05% per round trip the unseen‑data result falls to −13.6%, and at 0.08% to −27.8%. Option buyers pay far more than this through the spread and time decay.
- Treat SRT as a **filter that tells you when not to trade**, and test it on paper before using real money. No indicator guarantees profit.

## Files

- `srt_indicator.pine`: TradingView indicator (Pine v5). Shows buy/sell/exit signals, the opening range, TWAP, CPR, the trailing stop, grey shading when you should not trade, a status panel and alerts.
- `srt_strategy.pine`: the same logic as a strategy, so you can check results in TradingView's Strategy Tester.
- `backtest/bt.py`, `backtest/compare.py`: Python backtest that reproduces every number above.
  - Data: [technovusin/nifty50-historical-data](https://github.com/technovusin/nifty50-historical-data).
  - Run: `NIFTY_1MIN_DIR=<path>/1min python compare.py`

**Settings:** use a 5‑minute chart. Set "Weekly expiry day" to the instrument's current expiry. For NIFTY that has been Tuesday since Sept 2025. Stock F&O has monthly expiry only, so choose `None`.
