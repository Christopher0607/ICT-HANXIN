"""The monthly run: fetch, ingest, extend the forward log, prove it still works.

    uv run python scripts/monthly_update.py

Runs unattended from .github/workflows/monthly.yml on the 1st of each month.
Nothing here needs a model: fetching bars, merging them and scoring the
strategy are deterministic, and a step that needs judgement is a step that
breaks silently when nobody reads it. The optional commentary lives in
scripts/monthly_summary.py and cannot change a number.

The forward log is the one record in this repo that cannot be recomputed, so
the job is careful in one direction only: every step either appends or refuses.
A run that cannot fetch re-checks what is stored and says so, rather than
writing a shorter month.

Exit code 0 means every step the run attempted passed. Anything else means
read the output before trusting the month.
"""

from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import subprocess
import sys

import pandas as pd

from ict import data as D

#: Days of already-stored data to re-request, so the fetch can prove the
#: vendor still returns the same bars for days we already hold. Three covers a
#: weekend; the overlap check is what catches a changed contract or a revised
#: timestamp convention before it reaches a backtest.
OVERLAP_DAYS = 3

REPORT = pathlib.Path("docs/monthly_latest.txt")


class Step:
    """One command, its output, and whether it passed."""

    def __init__(self, name: str, argv: list[str], optional: bool = False):
        self.name, self.argv, self.optional = name, argv, optional
        self.code, self.output = None, ""

    def run(self) -> bool:
        print(f"\n{'=' * 70}\n{self.name}\n{'=' * 70}")
        print("$ " + " ".join(self.argv))
        proc = subprocess.run(self.argv, capture_output=True, text=True)
        self.output = (proc.stdout + proc.stderr).strip()
        self.code = proc.returncode
        print(self.output)
        return self.code == 0


def window(today: dt.date) -> tuple[str, str] | None:
    """The range to request, or None when the stored data already has it all.

    ``--end`` is exclusive, so the newest session obtainable today is
    yesterday's; once the stored data reaches it there is nothing to ask for.
    Otherwise the request starts inside stored data, because re-requesting
    days we already hold is how the fetch proves the vendor still returns the
    same bars for them.
    """
    stored = D.load("1m", with_time_columns=False)["ts"].max().date()
    if stored >= today - dt.timedelta(days=1):
        return None
    return (stored - dt.timedelta(days=OVERLAP_DAYS)).isoformat(), today.isoformat()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--skip-fetch", action="store_true",
                    help="re-check stored data without calling the vendor")
    ap.add_argument("--max-cost-usd", type=float, default=1.00)
    ap.add_argument("--today", default=None, help="override the end date (tests)")
    args = ap.parse_args(argv)

    today = (dt.date.fromisoformat(args.today) if args.today
             else dt.datetime.now(dt.timezone.utc).date())
    py = [sys.executable]

    steps: list[Step] = []
    if not args.skip_fetch:
        span = window(today)
        if span is None:
            print("stored data is already current; nothing to fetch")
        else:
            start, end = span
            out = f"data/raw/NQ_v_0_1m_{start}_{end}.parquet"
            steps.append(Step(
                f"fetch {start} -> {end}",
                py + ["scripts/fetch_databento.py", "--start", start, "--end", end,
                      "--out", out, "--max-cost-usd", str(args.max_cost_usd)]))

    steps += [
        Step("ingest", py + ["scripts/ingest.py"]),
        Step("forward log", py + ["scripts/forward_log.py"]),
        Step("tests", py + ["-m", "pytest", "-q"]),
    ]

    failed = [s for s in steps if not s.run()]

    lines = [f"monthly update {today.isoformat()}", ""]
    for s in steps:
        lines.append(f"[{'ok ' if s.code == 0 else 'FAIL'}] {s.name}")
    log = pd.read_csv("docs/forward_log.csv", dtype={"date": str})
    lines += [
        "",
        f"forward log: {len(log)} trades, {log['date'].min()} -> {log['date'].max()}",
        f"net ${log['net_pnl'].sum():+,.2f} at the risk the log was started with",
        "",
        "--- forward log ---",
        next(s.output for s in steps if s.name == "forward log"),
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n")
    print(f"\nwrote {REPORT}")

    if failed:
        print("\nFAILED: " + ", ".join(s.name for s in failed), file=sys.stderr)
        return 1
    print("\nall steps passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
