---
simple: >-
  The Stochastic oscillator asks: where is today's close compared with the recent range? If the close is near the top of the last 14 candles' range, Stochastic is near 100. Near the bottom, it's near 0. Above 80 is called overbought and below 20 oversold. Like RSI, it measures stretch, not direction — and a strong trend can stay "overbought" for a long time.
title: Stochastic oscillator
category: Indicators
summary: The Stochastic oscillator shows where the latest close sits within the recent high–low range, on a 0–100 scale, with 80 and 20 as common overbought and oversold levels.
takeaways:
  - Common settings are %K over 14 periods, smoothed by 3 (%D).
  - Above 80 = close near the top of the recent range; below 20 = near the bottom.
  - It reacts quickly, so it gives many signals — and many false ones.
  - Readings say how stretched price is, not where it goes next.
formula: |
  **%K = 100 × (Close − Lowest low of 14) ÷ (Highest high of 14 − Lowest low of 14)**
  **%D = 3-period average of %K**
related: [relative-strength-index, bollinger-bands, macd, moving-average]
faq:
  - q: What's the difference between Stochastic and RSI?
    a: RSI compares the size of up-moves and down-moves. Stochastic compares the close with the recent high–low range. Both are momentum oscillators on a 0–100 scale and behave similarly.
  - q: Does buying below 20 work?
    a: In our NIFTY 5-minute test, buying when Stochastic rose back above 20 and selling when it fell back below 80 lost money even before costs.
---
## How it works

Look at the highest high and lowest low of the last 14 candles. If the current close is at the top of that range, %K is 100; at the bottom, 0; in the middle, 50. %D smooths %K to reduce noise.

## How traders use it

- **Overbought / oversold:** as warning signs, not automatic signals.
- **%K / %D crossovers:** as early hints of a turn.
- **With a trend filter:** only taking oversold buys in an uptrend.

## Common mistakes

- Fading every reading above 80 or below 20 in a trending market.
- Using it on its own without levels or trend context.
