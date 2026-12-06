---
simple: >-
  ATR tells you how much a stock *normally* moves in a day. If a stock's ATR is ₹30, it usually travels about ₹30 between its high and low. That's useful: putting a ₹5 stop-loss on a stock that normally moves ₹30 is like standing in a busy street and expecting nobody to bump into you. ATR helps you set stops and expectations that fit the stock.
title: Average True Range (ATR)
category: Indicators
summary: ATR measures a market's typical daily movement, including overnight gaps. Traders use it to size stops, targets and positions.
takeaways:
  - ATR measures how much price moves, not which direction.
  - Usually calculated over 14 periods.
  - Stops tighter than about one ATR are often hit by normal noise.
  - Higher ATR = more volatile = smaller position for the same rupee risk.
formula: |
  **True range = largest of:** (High − Low), |High − Previous close|, |Low − Previous close|

  **ATR = smoothed average of true range over 14 periods**
chart: atr
related: [stop-loss, position-sizing, moving-average]
faq:
  - q: Does a high ATR mean the price will go up?
    a: No. ATR only measures the size of moves, in either direction.
  - q: How do I use ATR for a stop-loss?
    a: A common approach is to place the stop 1–2 × ATR away from entry, or just beyond a level that is at least that far away. Then calculate the quantity so the rupee risk stays fixed.
---
## How it works

Each day's "true range" is the full distance price covered, counting any gap from the previous close. ATR averages these over 14 days, giving a stock's normal daily movement in rupees or points.

<!-- chart -->

## Example

A stock trades at ₹800 with an ATR of ₹24 (3% of price). A stop ₹6 away would likely be hit by normal swings. A stop about ₹30 away (1.25 × ATR), with fewer shares, fits the stock better.

## Common mistakes

- Using the same rupee stop for every stock regardless of how much it moves.
- Reading ATR as a direction signal.
