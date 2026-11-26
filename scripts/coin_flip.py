"""What the account structure pays with no edge at all.

    uv run python scripts/coin_flip.py

Every figure in this repo for the recycling plan answers "does this make
money". That is the wrong question on its own, because the structure makes
money without any skill: a failed evaluation costs a fee, a passed one pays
out several times, and the asymmetry does not care which way the trades went.
Measured against zero, a coin flip looks like an edge.

So the baseline here is not zero. It is the same trades, the same sizes, the
same account rules, with the **direction chosen at random**. A strategy earns
the word "edge" only by beating that.

The flip keeps the gross move and the commission and reassigns the sign. A
flipped trade's worst open loss is the original's best open profit, so the two
excursions swap with it -- without that the coin flip would get the real
trades' drawdowns, which are not its own.

Read alongside ``--realtime-mll``: the loss limit is enforced on open P&L
(see ``backtest.recycle.XFARules.realtime_mll``), and turning that off
reproduces the figures this repo published before 2026-11-26.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

import numpy as np
import pandas as pd

from backtest.engine import BacktestConfig, simulate
from backtest.recycle import Policy, XFARules, recycle
from ict import data as D
from strategies.ltf_sweep import LTFSweepConfig, generate_orders

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

HISTORY_START = pd.Timestamp("2016-01-01", tz="UTC")


def flip(trades: pd.DataFrame, sign: np.ndarray) -> pd.DataFrame:
    """The same trades with the direction redrawn.

    ``sign`` is +1 to keep a trade's result and -1 to mirror it. Commission is
    charged either way: a coin flip pays the same costs a strategy does.
    """
    gross = trades["gross_pnl"].to_numpy()
    commission = gross - trades["net_pnl"].to_numpy()
    out = trades.assign(net_pnl=np.abs(gross) * sign - commission)
    if {"mae_usd", "mfe_usd"} <= set(trades.columns):
        kept = (np.sign(gross) == sign) | (gross == 0)
        out["mae_usd"] = np.where(kept, trades["mae_usd"], trades["mfe_usd"])
        out["mfe_usd"] = np.where(kept, trades["mfe_usd"], trades["mae_usd"])
    return out


def baseline(trades: pd.DataFrame, rules: XFARules, policy: Policy,
             runs: int, seed: int) -> np.ndarray:
    """``runs`` coin-flip chains through the same account rules."""
    rng = np.random.default_rng(seed)
    return np.array([
        recycle(flip(trades, rng.choice([-1, 1], len(trades))),
                rules=rules, policy=policy)["net"]
        for _ in range(runs)
    ])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--risk", type=float, default=900.0)
    ap.add_argument("--runs", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--closed-pnl", action="store_true",
                    help="judge the loss limit on closed P&L only, which "
                         "reproduces the figures published before 2026-11-26")
    args = ap.parse_args(argv)

    rules = XFARules(realtime_mll=not args.closed_pnl)
    bars = D.load("1m")
    trades = simulate(generate_orders(bars, LTFSweepConfig(), one_per_day=True),
                      bars, BacktestConfig(risk_per_trade_usd=args.risk))
    trades = trades[trades["filled"]].sort_values("exit_ts")
    trades = trades[pd.DatetimeIndex(trades["exit_ts"]) >= HISTORY_START]
    trades = trades.reset_index(drop=True)

    mode = "closed P&L" if args.closed_pnl else "real-time (open) P&L"
    print(f"{len(trades):,} trades, {trades.entry_ts.min().date()} -> "
          f"{trades.entry_ts.max().date()}")
    print(f"${args.risk:,.0f} a trade, loss limit judged on {mode}\n")

    real = recycle(trades, rules=rules, policy=Policy.IMMEDIATE)
    flips = baseline(trades, rules, Policy.IMMEDIATE, args.runs, args.seed)

    beat = float((real["net"] > flips).mean())
    print(f"  strategy                 ${real['net']:>10,.0f}")
    print(f"  coin flip, median        ${np.median(flips):>10,.0f}   "
          f"({args.runs} runs, {float((flips > 0).mean()):.0%} of them positive)")
    print(f"  coin flip, 5th / 95th    ${np.percentile(flips, 5):>10,.0f} / "
          f"${np.percentile(flips, 95):,.0f}")
    print(f"  strategy minus coin flip ${real['net'] - np.median(flips):>10,.0f}")
    print(f"\n  the strategy beats {beat:.0%} of coin-flip runs")

    # The number that says whether this is an edge or a structure. A strategy
    # at the median of its own coin flips has none, whatever its net says.
    if beat >= 0.95:
        print("  -> clears the 95% bar: the direction is doing work")
    elif beat >= 0.80:
        print("  -> above the flips but inside the range luck reaches")
    else:
        print("  -> NOT distinguishable from choosing the side at random")
    return 0


if __name__ == "__main__":
    sys.exit(main())
