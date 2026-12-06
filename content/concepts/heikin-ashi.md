---
simple: >-
  Heikin Ashi candles are "smoothed" candles. Each one is an average of the current and previous candle, so charts look cleaner — long runs of green in uptrends and red in downtrends. That makes trends easy to *see*. The catch: smoothing also hides real prices and reacts late, and on sideways days the colours keep flipping. Easy to see is not the same as easy to profit from.
title: Heikin Ashi
category: Indicators
summary: Heikin Ashi is a candlestick charting method that averages price data to smooth out noise, making trends easier to see but signals slower.
takeaways:
  - Each Heikin Ashi candle uses averages, not actual open and close prices.
  - "Trends look clean: strings of green or red candles."
  - Signals lag, and colours flip often in sideways markets.
  - The prices shown are not real traded prices — use real candles for entries and stops.
formula: |
  **HA Close = (Open + High + Low + Close) ÷ 4**
  **HA Open = (Previous HA Open + Previous HA Close) ÷ 2**
  **HA High = max(High, HA Open, HA Close)** · **HA Low = min(Low, HA Open, HA Close)**
related: [central-pivot-range, moving-average, backtesting, trading-costs-and-slippage]
faq:
  - q: Is Heikin Ashi good for intraday trading?
    a: In our test on 9 years of NIFTY 5-minute data, trading Heikin Ashi colour changes lost money on most days after costs, mainly on sideways days. It can help you *see* a trend, but it was a poor trading signal on its own.
  - q: Why do Heikin Ashi charts look so profitable?
    a: Smoothing removes the small back-and-forth moves, so trends look cleaner in hindsight. Real trades happen at real prices, including all that noise and the costs.
---
## How it works

Instead of plotting each candle's real open and close, Heikin Ashi averages them with the previous candle. That smooths the chart: small pullbacks inside a trend disappear, so a trend shows as a long run of one colour.

## How traders use it

- **Trend reading:** a run of green candles with no lower wicks is read as a strong uptrend.
- **Exits:** some traders exit when the colour changes.

## Common mistakes

- Using Heikin Ashi prices for entries and stops — they are not real traded prices.
- Trading every colour change on a sideways day.
tests: |
  On NIFTY 5-minute data (2023–2026, unseen test period, after costs), buying green and selling red Heikin Ashi candles **lost money on 83% of trading days** and took over 18,000 trades. Waiting for 3 same-colour candles still lost on 70% of days. Filtering out sideways days first cut losing days to 23%. Read [the full research](/market/heikin-ashi-vs-srt.html).
