# Monthly commentary

Generated prose about the numbers in `monthly_latest.txt`. It is
commentary only: the figures, the forward log and the data are
produced by `scripts/monthly_update.py` and no model touches them.

_No commentary this month (Claude: no key, DeepSeek: no key). The numbers below are
the whole report._

```
monthly update 2026-11-26

[ok ] ingest
[ok ] forward log
[ok ] tests

forward log: 28 trades, 2026-08-31 -> 2026-10-28
net $+507.97 at the risk the log was started with

--- forward log ---
log has 28 trades through 2026-10-28
no bars after 2026-10-29; nothing to add. Fetch newer data to extend the log.

======================================================================
FORWARD LOG
======================================================================
  2026-08-31 -> 2026-10-28   28 trading days, 28 trades
  net P&L              $+507.97
  mean per trade       $+18.14
  win rate             53.6%

  out-of-sample baseline   $+38.71/trade  (sd $462, 546 trades)
  expected over 28 trades  $+1,083.91

  NOT ENOUGH DATA. 28 trades cannot separate a real change from noise.
  One standard error is still $87 per trade ($2,446 over the log).

  5-day windows in the log: median $-408, 42% positive

wrote docs/forward_log.csv (28 trades)
```
