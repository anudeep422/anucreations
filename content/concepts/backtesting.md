---
simple: >-
  Backtesting is checking how a trading idea would have done on past prices — like a student solving last year's exam papers. The danger is that if you keep adjusting your answers to fit those exact papers, you'll ace them and still fail the real exam. That's why a fair test tunes rules on older years, then checks them once on newer years the rules have never seen.
title: Backtesting and overfitting
category: Testing & statistics
summary: Backtesting applies a strategy's rules to historical prices to estimate how it would have performed. Overfitting is when rules are tuned so closely to past data that they fail on new data.
takeaways:
  - Always include realistic costs and slippage.
  - "Split the data: tune on older years (in-sample), test once on newer years (out-of-sample)."
  - Beware look-ahead bias — using information that wasn't available at the time.
  - The best test is forward paper trading, recorded honestly.
related: [win-rate-and-expectancy, profit-factor, trading-costs-and-slippage, heikin-ashi]
faq:
  - q: How do I know if a backtest is overfitted?
    a: Warning signs include many rules or settings, great results in-sample but poor results on unseen data, and results that change a lot when a setting changes slightly. A robust idea works across a range of settings.
  - q: What is survivorship bias?
    a: Testing only on companies that exist today ignores those that collapsed or were removed from an index, which makes past results look better than they were.
---
## How it works

Write the rules down exactly — entry, stop, exit, position size and costs. Run them over historical prices and record every trade. Then look at win rate, expectancy, profit factor and the worst drawdown.

## A fair test, step by step

1. **Write the idea down before testing**, so you can't change it to fit the results.
2. **Tune on older data only** (for example 2017–2022).
3. **Test once on newer data** the rules never saw (2023 onward).
4. **Include costs** at realistic levels — and check what happens at higher costs.
5. **Paper trade forward**, recording every signal, before using real money.

## Common mistakes

- Testing without costs.
- Trying hundreds of settings and picking the best one.
- Using closing prices to make a decision "at" that close, then entering at the same price.
- Judging on a few dozen trades.
tests: |
  We use this exact process for every indicator on this site. For example, the CPR day filter was chosen on 2017–2022 NIFTY data and checked once on 2023–2026. A "trade with the daily trend" filter that looked helpful in one period hurt in the other, so we did not adopt it. See [the research](/market/heikin-ashi-vs-srt.html).
