# Pre-mortem review

`monthly.py` output is a **candidate list, not an order ticket.**

Frame it as: *it is thirty days from now and this position has lost 15%.
What happened?*

## For each BUY candidate

1. **What actually drives this fund?** Check the macro exposure report.
2. **What scheduled event in the next 30 days touches that driver?**
   CPI, FOMC, OPEC, fiscal deadlines, expirations.
3. **What is already priced for that event?** The one that matters. A hike at
   82% odds is not a risk; a *hold* would be the surprise.
4. **What would surprise in the adverse direction, specifically?**
5. **Has it already run?** 52-week range position, MTD.
6. **What does it correlate with that I already own?**
7. **Name the 15% scenario in one sentence.** If you cannot, you do not
   understand the position well enough to size it.

## For each SELL — the reverse pre-mortem

*It is thirty days from now and the fund I sold was the best performer in the
universe. What happened?*

Easier to skip and more important here: at the one-month horizon these funds
reverse, so the weakest-ranked name is the one most likely to bounce. Selling
into a bottom is this rule's live failure mode, and the buy-side review will
not catch it.

## The safeguard

A discretionary veto over a systematic rule drifts into "skip the
uncomfortable trades." Dangerous here, because momentum's returns come
disproportionately from positions that feel wrong at entry.

**Every override goes in `overrides.csv` with a written reason, and gets
scored 30 days later.** Not to discourage overriding — to find out whether the
overrides help. If vetoed trades outperform taken ones over a year, the review
layer is costing money and should be narrowed.

Veto nothing and the review is theatre. Veto everything and you are running a
discretionary strategy, which is fine but should be called what it is.
