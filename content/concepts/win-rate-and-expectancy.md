---
simple: >-
  Win rate is how often you're right. Expectancy is how much you actually make on average per trade. Winning often doesn't help if your few losses are huge. A cricket batter who scores 2 runs in most innings but gets out for 0 rarely — versus one who hits a few big centuries. What matters is the total runs.
title: Win rate and expectancy
category: Testing & statistics
summary: Win rate is the share of trades that make money; expectancy is the average result per trade once both wins and losses are counted.
takeaways:
  - A high win rate can still lose money if losses are bigger than wins.
  - Expectancy = (win rate × average win) − (loss rate × average loss).
  - Positive expectancy after costs is what makes a method worth trading.
  - Judge it on many trades (30 at the very least; ideally hundreds).
formula: |
  **Expectancy = (W × Avg win) − (L × Avg loss)**, where W = win rate and L = 1 − W.
related: [profit-factor, risk-reward-ratio, backtesting, drawdown]
faq:
  - q: What is a good win rate?
    a: It depends on the reward-to-risk. Trend-following methods often win only 35–45% of trades but make money because wins are larger than losses.
  - q: How many trades do I need to judge a strategy?
    a: Results from 10–20 trades are mostly luck. At least 30 trades is a rough minimum; several hundred across different market conditions is much better.
---
## How it works

Win rate counts how often you are right. Expectancy counts how much you make on average, which is what your account actually feels.

## Example

Method A wins 70% of trades: average win ₹1,000, average loss ₹3,000.
**Expectancy = 0.7 × 1,000 − 0.3 × 3,000 = −₹200 per trade.** It loses money despite winning most trades.

Method B wins 40%: average win ₹2,500, average loss ₹1,000.
**Expectancy = 0.4 × 2,500 − 0.6 × 1,000 = +₹400 per trade.**

## Common mistakes

- Choosing methods by win rate alone ("90% accuracy" claims).
- Ignoring costs — they reduce every trade's result.
- Judging after a handful of trades.
tests: |
  Across our NIFTY tests, systems with 39–45% win rates were still close to break-even or profitable because their average win was larger than their average loss. Costs were the deciding factor. See [the research](/market/heikin-ashi-vs-srt.html).
