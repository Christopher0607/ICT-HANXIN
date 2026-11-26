"""Is another prop firm worth moving to? Priced on our own engine.

    uv run python scripts/compare_firms.py

The reason to check rather than read someone's table: the firms' *trading*
rules are nearly identical at the 50K size -- a $3,000 target, a $2,000
trailing limit, five winning days of $150, a 90/10 split, a $2,000 payout cap
-- so the comparison is almost entirely about two things that are easy to get
wrong.

**How the account is billed.** Topstep rents by the month and throws in a
reset; Lucid sells each evaluation once. A long-lived account is cheap at
Topstep and free at Lucid; a run of busts is cheap at Topstep (the monthly
rebill banks a reset credit) and full price at Lucid. Which wins depends on
how often this strategy busts, which is measured, not assumed.

**Whether the loss limit sees open P&L.** Worth about a third of the net
(see docs/GO_LIVE.md). Topstep's own pages say realized and unrealized,
monitored in real time. For the others it is unconfirmed, so every firm is
priced BOTH ways and the gap is reported rather than resolved. A ranking that
only holds under one reading of an unconfirmed rule is not a ranking.

Costs a bot needs are inside the price here. Topstep's TopstepX API is
$14.50/month; Lucid has no API of its own and the bot reaches it through
CrossTrade at $49/month. Leaving that out of a comparison flatters Lucid by
about $6,350 over this window, which is larger than the gap between the two.
"""

from __future__ import annotations

import argparse
import dataclasses as dc
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))

from backtest.engine import BacktestConfig, simulate
from backtest.recycle import Policy, XFARules, recycle
from ict import data as D
from strategies.ltf_sweep import LTFSweepConfig, generate_orders
from coin_flip import flip

HISTORY_START = pd.Timestamp("2016-01-01", tz="UTC")


@dc.dataclass(frozen=True)
class Firm:
    """A product: what it charges, and the rules the chain is run under."""

    name: str
    rules: XFARules
    #: Charged once per evaluation bought (Lucid), or 0 for a subscription.
    per_account: float = 0.0
    #: Charged every month the chain is alive (Topstep's Combine, and any
    #: platform the bot needs to reach the broker at all).
    per_month: float = 0.0
    note: str = ""

    def cost(self, out: dict) -> float:
        if self.per_account:
            # The first is bought, the rest are replacements. Lucid prices a
            # reset within a dollar of a new account, so one rate covers both.
            return (self.per_account * out["accounts_bought"]
                    + self.per_month * out["cost_lines"]["months"])
        return out["cost_lines"]["total"] + self.per_month * out["cost_lines"]["months"]


#: Topstep's own figures are XFARules' defaults. The others carry only what
#: their pages state differently; where a page is silent the Topstep value
#: stands, which is noted rather than hidden.
def firms(crosstrade: float) -> list[Firm]:
    return [
        Firm("Topstep 50K (No-Activation)",
             dc.replace(XFARules(), monthly=85.0, reset=85.0, activation=0.0),
             note="TopstepX API $14.50/mo already in XFARules"),
        Firm("Topstep 50K (Standard)", XFARules(),
             note="$49/mo + $149 per XFA earned"),
        Firm("LucidFlex 50K (DLL on)",
             dc.replace(XFARules(), monthly=0.0, reset=0.0, activation=0.0,
                        api_monthly=0.0, payout_cap=2000.0),
             per_account=80.50, per_month=crosstrade,
             note=f"$80.50 one-time, no rebill; bot needs CrossTrade ${crosstrade:.0f}/mo"),
        Firm("LucidFlex 50K (DLL off)",
             dc.replace(XFARules(), monthly=0.0, reset=0.0, activation=0.0,
                        api_monthly=0.0, payout_cap=2000.0),
             per_account=115.50, per_month=crosstrade,
             note=f"$115.50 one-time; CrossTrade ${crosstrade:.0f}/mo"),
        Firm("DayTraders EOD 50K",
             dc.replace(XFARules(), monthly=0.0, reset=0.0, activation=5.0,
                        api_monthly=0.0, payout_cap=2000.0),
             per_account=105.0, per_month=crosstrade,
             note=f"$105 one-time, $5 on a pass; CrossTrade ${crosstrade:.0f}/mo"),
    ]


def run(trades: pd.DataFrame, firm: Firm, realtime: bool) -> dict:
    rules = dc.replace(firm.rules, realtime_mll=realtime)
    out = recycle(trades, rules=rules, policy=Policy.LOCK_FIRST)
    cost = firm.cost(out)
    return {"net": out["cash"] - cost, "cash": out["cash"], "cost": cost,
            "accounts": out["accounts_bought"], "xfa": out["funded_earned"],
            "payouts": out["payouts"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--risk", type=float, default=900.0)
    ap.add_argument("--flips", type=int, default=0,
                    help="coin-flip runs per firm. The fork's bar for a firm "
                         "is a flip median of $5,000: below it, the product "
                         "pays its own structure and not the strategy")
    ap.add_argument("--crosstrade", type=float, default=49.0,
                    help="monthly platform fee a bot needs at Lucid/DayTraders; "
                         "0 prices them the way the fork's table does")
    args = ap.parse_args(argv)

    bars = D.load("1m")
    t = simulate(generate_orders(bars, LTFSweepConfig(), one_per_day=True), bars,
                 BacktestConfig(risk_per_trade_usd=args.risk))
    t = t[t["filled"]].sort_values("exit_ts")
    t = t[pd.DatetimeIndex(t["exit_ts"]) >= HISTORY_START].reset_index(drop=True)
    print(f"{len(t):,} trades, {t.entry_ts.min().date()} -> {t.entry_ts.max().date()}, "
          f"${args.risk:,.0f} a trade\n")

    print(f"{'':<30}{'real-time P&L':>16}{'closed P&L':>14}{'the gap':>12}"
          f"{'accounts':>10}{'XFA':>6}")
    print(f"{'':<30}{'(Topstep: proven)':>16}{'(others: hoped)':>14}")
    rows = []
    for firm in firms(args.crosstrade):
        rt = run(t, firm, True)
        cl = run(t, firm, False)
        rows.append((firm, rt, cl))
        print(f"  {firm.name:<28}{rt['net']:>16,.0f}{cl['net']:>14,.0f}"
              f"{cl['net'] - rt['net']:>12,.0f}{rt['accounts']:>10}{rt['xfa']:>6}")

    if args.flips:
        print(f"\n  Coin flip ({args.flips} runs each, direction drawn at "
              f"random, real-time P&L).\n  A firm whose flip median is high is "
              "paying for its rules, not for the strategy.")
        rng = np.random.default_rng(1)
        for firm, rt, _ in rows:
            rules = dc.replace(firm.rules, realtime_mll=True)
            nets = []
            for _ in range(args.flips):
                out = recycle(flip(t, rng.choice([-1, 1], len(t))),
                              rules=rules, policy=Policy.LOCK_FIRST)
                nets.append(out["cash"] - firm.cost(out))
            nets = np.array(nets)
            print(f"    {firm.name:<28} median {np.median(nets):>9,.0f}   "
                  f"{(nets > 0).mean():>4.0%} positive   "
                  f"strategy beats {float((rt['net'] > nets).mean()):>4.0%}")

    base = rows[0][1]["net"]
    print(f"\n  Against Topstep No-Activation on the SAME assumption:")
    for firm, rt, cl in rows[1:]:
        print(f"    {firm.name:<28} real-time {rt['net'] - base:>+10,.0f}")

    print("\n  Each firm's note:")
    for firm, _, _ in rows:
        if firm.note:
            print(f"    {firm.name:<28} {firm.note}")

    print("\n  The gap column is what the unconfirmed rule is worth. Topstep's")
    print("  page settles it (real time); for the others it is an assumption,")
    print("  and no ranking that needs it should be acted on until a firm")
    print("  says in writing whether an intraday dip closes the account.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
