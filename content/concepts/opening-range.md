---
simple: >-
  The opening range is the high and low of the first part of the day — often the first 15 or 30 minutes. The open is noisy: overnight news, orders and nervous traders all hit at once. Waiting for that range to form, then watching whether price breaks above its high or below its low, is like letting the dust settle before deciding which way the crowd is walking.
title: Opening range
category: Intraday concepts
summary: The opening range is the high and low made in the first minutes of the session (commonly 15 or 30 minutes). A break above or below it is a widely watched intraday signal.
takeaways:
  - Common choices are the first 15 minutes (09:15–09:30) or 30 minutes (09:15–09:45) on NSE.
  - The first minutes are the noisiest part of the day.
  - A close beyond the range is a common breakout signal; many breakouts fail on choppy days.
  - Combine it with a day-type filter and the day's average price for better context.
related: [vwap, central-pivot-range, support-and-resistance, stop-loss]
faq:
  - q: 15 minutes or 30 minutes?
    a: A 30-minute range filters more noise but triggers later. In our NIFTY tests, 30 minutes worked better than 15.
  - q: Why do opening range breakouts fail?
    a: On sideways days, price pokes beyond the range and comes back. That's why traders add filters such as the CPR width or the day's average price.
---
## How it works

Mark the highest and lowest prices from 09:15 to 09:45. After that, a 5-minute candle closing above the high suggests buyers are taking control; a close below the low suggests sellers are.

## Example

NIFTY trades between 25,676 and 25,820 from 09:15 to 09:45. At 10:15 a 5-minute candle closes at 25,605, below the range low and below the day's average price. A breakout trader would consider a sell, with a stop above the recent swing.

## Common mistakes

- Trading the very first minutes before the range forms.
- Taking every breakout on a wide-CPR (sideways) day.
- Putting the stop exactly at the range edge, where price often returns briefly.
tests: |
  Opening-range breakouts alone did poorly on NIFTY. Adding a narrow-CPR day filter, a trend-strength check and the day's average price (the SRT rules) cut losses sharply, though it was still roughly break-even after costs on unseen data. See [the research](/market/heikin-ashi-vs-srt.html).
