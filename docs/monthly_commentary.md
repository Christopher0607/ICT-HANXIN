# Monthly commentary

Generated prose about the numbers in `monthly_latest.txt`. It is
commentary only: the figures, the forward log and the data are
produced by `scripts/monthly_update.py` and no model touches them.

_No commentary this month (Claude: no key, DeepSeek: no key). The numbers below are
the whole report._

```
monthly update 2026-12-01

[ok ] ingest
[ok ] forward log
[ok ] tests

forward log: 42 trades, 2026-08-31 -> 2026-11-25
net $+3,778.99 at the risk the log was started with

--- forward log ---
log has 42 trades through 2026-11-25
no bars after 2026-11-26; nothing to add. Fetch newer data to extend the log.

======================================================================
FORWARD LOG
======================================================================
  2026-08-31 -> 2026-11-25   42 trading days, 42 trades
  net P&L              $+3,778.99
  mean per trade       $+89.98
  win rate             61.9%

  out-of-sample baseline   $+38.71/trade  (sd $462, 546 trades)
  expected over 42 trades  $+1,625.87

  z vs baseline        +0.72   -> consistent with the baseline

  5-day windows in the log: median $+403, 58% positive

wrote docs/forward_log.csv (42 trades)
```
