---
simple: >-
  The Central Pivot Range (CPR) is a small band around yesterday's pivot. Its **width** is the interesting part. A **narrow** CPR is like a tightly coiled spring — the market has been balanced and a strong move often follows. A **wide** CPR is like a loose spring — the market often drifts sideways. It doesn't tell you *which way*, only *how much* movement is likely.
title: Central Pivot Range (CPR)
category: Price levels
summary: The CPR is a band of three levels built from the previous session's high, low and close. Its width hints whether the next day is more likely to trend or to move sideways.
takeaways:
  - CPR = Pivot, Bottom Central (BC) and Top Central (TC).
  - Narrow CPR (compared with recent days) → trending day more likely.
  - Wide CPR → sideways, two-way day more likely.
  - Price above the CPR is often read as a positive tone, below as negative.
formula: |
  **Pivot (P) = (H + L + C) ÷ 3**
  **BC = (H + L) ÷ 2**
  **TC = 2P − BC** (if TC comes out below BC, swap them)

  Width % = (TC − BC) ÷ P × 100. Compare it with the last 60 days to judge narrow or wide.
related: [pivot-points, support-and-resistance, opening-range, heikin-ashi]
faq:
  - q: What counts as a narrow CPR?
    a: Compare today's width with recent days. In our tests, we ranked it against the last 60 sessions and called the narrowest half "narrow".
  - q: Does a narrow CPR tell me to buy?
    a: No. It suggests a bigger move is more likely, but not the direction. Traders wait for price to break out one way before acting.
---
## How it works

All three CPR lines come from yesterday's high, low and close. When yesterday's close sits near the middle of its range, TC and BC are close together — a narrow CPR. When the close is far from the middle, they spread apart — a wide CPR.

<!-- live -->

## How traders use it

- **Day type:** narrow CPR → expect a possible trend day; wide CPR → expect choppy, two-way trade.
- **Tone:** opening and holding above the CPR → positive tone; below → negative.
- **Levels:** the CPR zone itself often acts as support or resistance during the day.

## Common mistakes

- Using CPR width without comparing it to recent days — "narrow" is relative.
- Treating it as a direction signal.
tests: |
  We used CPR width as a day-type filter on 9 years of NIFTY 5-minute data. Days with a narrow CPR did have bigger moves, and **skipping wide-CPR days removed most of the losses** that a simple Heikin Ashi system suffered. It cut losing days from about 83% to 23% in the unseen test period. See [the research](/market/heikin-ashi-vs-srt.html) and [today's trend or range day](/market/).
