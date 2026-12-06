---
simple: >-
  VWAP is the *average price everyone has paid today*, giving more weight to prices where more shares changed hands. If the current price is above VWAP, today's buyers are on average in profit and in control. Below VWAP, sellers are in control. Big institutions often judge their own buying against it, which is why so many traders watch it.
title: VWAP (Volume Weighted Average Price)
category: Intraday concepts
summary: VWAP is the day's average price weighted by trading volume, calculated from the market open. It resets every day.
takeaways:
  - VWAP is an intraday tool and resets each morning.
  - Price above VWAP = buyers in control today; below = sellers.
  - It is often used as a fair-value line and for intraday stops.
  - An index has no traded volume of its own; NIFTY VWAP uses futures volume or a time-weighted average instead.
formula: |
  **VWAP = Σ (Typical price × Volume) ÷ Σ Volume**, from the open, where Typical price = (High + Low + Close) ÷ 3 for each candle.
related: [opening-range, support-and-resistance, moving-average]
faq:
  - q: Can I use VWAP for swing trading?
    a: Standard VWAP resets every day, so it is mainly an intraday tool. Anchored VWAP (started from a chosen date) is used for longer views.
  - q: What is TWAP?
    a: Time Weighted Average Price — the same idea without volume, treating every minute equally. Useful when volume data isn't available, such as for an index.
---
## How it works

For each 5-minute candle, multiply its typical price by its volume and keep a running total. Divide by the total volume so far. Early in the day VWAP moves a lot; later it becomes stable.

## How traders use it

- **Bias:** buy setups only above VWAP, sell setups only below.
- **Pullbacks:** in a trending day, price often pulls back to VWAP and continues.
- **Fair value:** prices far from VWAP are "stretched" and may snap back on a quiet day.

## Common mistakes

- Using VWAP early in the morning, when it changes quickly.
- Expecting price to always return to VWAP — on strong trend days it may not.
