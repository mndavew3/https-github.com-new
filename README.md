# Sector Rotation — Rollover IRA

Monthly, rules-based sector rotation. Designed to run in about an hour a month.

> **Rebuilt 2026-12-01 from the conversation transcript**, after the session
> container was reclaimed three times with the work unpushed. GitHub write
> access now works, so this is the first version that persists.
>
> Code and universe are faithful. **`ledger.csv` is stale as of 2026-08-21**
> and must be re-verified against the account before any trade. The four
> sandbox arms, the September evaluation data and `history/navs.csv` were
> lost and are not reconstructible.

## The monthly session

Run in the first week of the month, once prior-month-end data has posted.

```
□ Check the screener's "Monthly As-Of" — if it hasn't flipped, STOP and wait
□ Download the sector screen (Short Term Performance tab) into data/
□ python monthly.py data/<file>.csv
□ Pre-mortem the candidates (premortem.md)
□ Place trades; log any overrides in overrides.csv
□ Update ledger.csv purchase dates; add a row to factors.csv
□ git commit && git push
```

Most months the answer should be "nothing to do." That is the design working.

## The rule

**12-1 momentum:** `(1 + 12-month return) / (1 + 1-month return) − 1`

The skip is the point. At the one-month horizon these assets *reverse* — rank
correlation between last month's return and 12-1 measured at **−0.53** on this
universe. A rule that buys recent strength buys the wrong names.

| Constraint | Setting | Purpose |
|---|--:|---|
| Positions | 16 | ~$6,950 each |
| Max per theme group | 4 | 25% conviction cap |
| Max per substitute cluster | 1 | XLK≠VGT, SMH≠SOXX — never one bet twice |
| Hysteresis | 3 ranks | Most months, do nothing |
| Turnover cap | 4 / cycle | 25% per cycle; full transition ~4 months |
| Macro caps | binding | GEO_HEDGE 40%, RATE_SENS 30%, others 25–35% |
| Signal blend | off | Turning it on lets reversal back in |

**Deployment:** raise 25% from the weakest, then walk the ranking funding each
name to one slot — *including names already held* — remainder cascading down.

## Getting the data

Fidelity.com → News & Research → Mutual Funds → **Asset Class and Category**
→ **Sector Equity** (~534) → check **Fidelity Funds** (→ ~42) → switch the
table tab to **Short Term Performance** → **Download Results**.

42 rows fits one page, so the 100-row download limit never bites.

Requires `pandas`. If the import fails, use `python3 -m pip install pandas`.

## Honest limitations

- Not backtested on this universe. Wrong roughly four months in ten.
- Blind to the most recent month by construction, and to macro entirely.
- Fails hardest at turning points.
- Benchmark is a target-date fund costing zero hours a year.
- Single-month results flip depending on how "contrarian" is defined —
  selecting by worst 12-1 and by worst recent month pick disjoint sets and
  gave opposite answers over August 2026. Do not over-read short samples.

## Open items

- [ ] **Re-verify every ledger row** — it is over three months stale
- [ ] Confirm Fidelity's excessive trading policy excludes ETFs in the IRA
- [ ] Confirm whether the $10,000 roundtrip threshold keys off buy or sell
- [ ] Check for any current purchase block (FIDRX: bought 6/23/26, sold 7/09/26)
- [ ] Set distributions to **cash** account-wide
- [x] ~~GitHub write access~~ — working as of 2026-12-01
