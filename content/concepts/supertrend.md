---
simple: >-
  Supertrend is a single line that sits below price in an uptrend and above price in a downtrend. It keeps a safe distance from price based on how much the market normally moves (ATR). When price closes through the line, Supertrend flips sides — that flip is the signal. Think of it as a trailing guard that follows the trend and only switches when the trend clearly breaks.
title: Supertrend
category: Indicators
summary: Supertrend is a trend-following indicator that plots a line a multiple of ATR away from price, flipping from below to above price (or back) when the trend changes.
takeaways:
  - Common settings are ATR period 10 and multiplier 3.
  - Line below price = uptrend; line above price = downtrend.
  - The line itself is often used as a trailing stop-loss.
  - Like all trend tools, it whipsaws in sideways markets.
formula: |
  **Middle = (High + Low) ÷ 2**
  **Upper band = Middle + k × ATR(n)** · **Lower band = Middle − k × ATR(n)**

  In an uptrend the line follows the lower band (it can only move up); a close below it flips the trend down, and the line switches to the upper band.
related: [average-true-range, moving-average, stop-loss, backtesting]
faq:
  - q: What settings should I use for Supertrend?
    a: The common default is (10, 3). A smaller multiplier flips more often (more trades, more whipsaws); a larger one flips less often but later. We test only the default to avoid curve-fitting.
  - q: Can I use Supertrend as a stop-loss?
    a: Yes, many traders do — the line trails price at a volatility-based distance. Remember a close beyond it may fill worse than the line in a fast market.
---
## How it works

Supertrend starts from the middle of each candle and adds or subtracts a multiple of ATR. In an uptrend it shows the lower band, which may move up but never down. When price closes below it, the trend flips: the line jumps above price and starts following the upper band down.

## How traders use it

- **Trend direction:** trade only in the direction the line shows.
- **Trailing stop:** exit a long when price closes below the line.
- **Filter:** combine with a day-type or higher-timeframe trend to avoid choppy days.

## Common mistakes

- Taking every flip on a sideways day — each flip costs money.
- Tuning the settings until a past chart looks perfect.
