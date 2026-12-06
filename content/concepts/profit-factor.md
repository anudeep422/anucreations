---
simple: >-
  Add up everything you made on winning trades. Add up everything you lost on losing trades. Divide the first by the second. If you made ₹125 for every ₹100 you lost, the profit factor is 1.25. Above 1 = you made money. Below 1 = you lost.
title: Profit factor
category: Testing & statistics
summary: Profit factor is the total money made on winning trades divided by the total money lost on losing trades. Above 1.0 means the method made money.
takeaways:
  - Profit factor = gross profit ÷ gross loss.
  - 1.0 is break-even; below 1.0 loses money; above 1.0 makes money.
  - Always calculate it after costs.
  - A very high profit factor on few trades is usually luck or over-fitting.
formula: |
  **Profit factor = Sum of all winning trades ÷ |Sum of all losing trades|**
related: [win-rate-and-expectancy, backtesting, drawdown]
faq:
  - q: What profit factor is good?
    a: After costs and on unseen data, anything reliably above about 1.2–1.3 is encouraging for an intraday method. Results above 2 on a small sample deserve suspicion rather than celebration.
---
## How it works

Add up the profits of all winning trades, add up the losses of all losing trades, and divide. A profit factor of 1.25 means that for every ₹100 lost, ₹125 was made.

## Example

Over 50 trades, winners made ₹62,000 and losers lost ₹50,000. **Profit factor = 62,000 ÷ 50,000 = 1.24.**

## Common mistakes

- Quoting profit factor before costs.
- Comparing methods tested on different periods.
- Trusting a high number from 15 trades.
tests: |
  On NIFTY 5-minute data, Heikin Ashi colour-flip signals had a profit factor of about **0.5** after costs on unseen data — they lost about ₹2 for every ₹1 made. The SRT regime filter was close to **0.9–1.0**. See [the research](/market/heikin-ashi-vs-srt.html).
