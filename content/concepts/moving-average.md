---
simple: >-
  A moving average smooths out the daily ups and downs so you can see the general direction. The 20-day moving average is simply the average closing price of the last 20 days, updated every day. If today's price is above that average, prices have generally been rising recently. It's like checking your average monthly spending instead of judging by one expensive day.
title: Moving average (SMA and EMA)
category: Indicators
summary: A moving average is the average price over a set number of past days, recalculated every day, used to show the direction of the trend.
takeaways:
  - SMA = simple average of the last N closes; EMA gives more weight to recent days.
  - Price above a rising average suggests an uptrend; below a falling one, a downtrend.
  - Short averages (9, 20) react fast; long ones (50, 200) show the big trend.
  - Moving averages lag — they confirm a trend after it has started.
formula: |
  **SMA = (Sum of last N closes) ÷ N**

  **EMA today = α × Close today + (1 − α) × EMA yesterday**, with **α = 2 ÷ (N + 1)**
chart: moving-average
related: [macd, relative-strength-index, average-true-range]
faq:
  - q: SMA or EMA — which is better?
    a: Neither is better in general. EMA reacts faster to recent moves; SMA is steadier. What matters more is using one consistently.
  - q: What is a golden cross?
    a: When the 50-day average crosses above the 200-day average, often read as a long-term uptrend starting. The opposite is called a death cross.
---
## How it works

Each day, drop the oldest price and add the newest, then average again. The line moves smoothly with the market and filters out day-to-day noise.

<!-- chart -->

## How traders use it

- **Trend filter:** only look for buys when price is above the 50-day average.
- **Crossovers:** a short average crossing above a long one as a sign the trend is turning up.
- **Dynamic support:** in strong trends, price often pulls back to the 20-day average and bounces.

## Common mistakes

- Expecting crossovers to work in sideways markets — they flip back and forth and cause many small losses.
- Forgetting the lag: by the time a long average turns, much of the move may be over.
