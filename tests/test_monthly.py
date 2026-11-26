"""The unattended monthly run, and the commentary that must never matter.

Two properties are worth more than the scripts themselves. The job must ask
the vendor for a window that overlaps what is already stored, because the
overlap check is what catches a changed contract before it reaches a backtest.
And the commentary must be unable to affect anything: no key, a dead provider
and an empty reply all have to leave a working month behind.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import urllib.error

import pandas as pd
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import monthly_summary as ms
import monthly_update as mu


# --- the window asked of the vendor ---------------------------------------

def test_the_window_reaches_back_over_stored_data(monkeypatch):
    """Overlapping days are the only way the fetch can verify itself."""
    monkeypatch.setattr(mu.D, "load", lambda *a, **k: pd.DataFrame(
        {"ts": pd.to_datetime(["2026-10-28T23:59Z"])}))
    start, end = mu.window(dt.date(2026, 11, 26))
    assert start == "2026-10-25"          # three days back into stored data
    assert end == "2026-11-26"            # exclusive, so today is left out
    assert dt.date.fromisoformat(start) < dt.date.fromisoformat(end)


def test_an_already_current_dataset_asks_for_nothing(monkeypatch):
    """start >= end is the signal main() uses to skip the fetch entirely."""
    monkeypatch.setattr(mu.D, "load", lambda *a, **k: pd.DataFrame(
        {"ts": pd.to_datetime(["2026-11-26T23:59Z"])}))
    assert mu.window(dt.date(2026, 11, 26)) is None


# --- the commentary cannot break the month --------------------------------

REPORT = "monthly update 2026-11-26\n\n[ok ] forward log\n"


def _only(monkeypatch, **env):
    for _, var, _ in ms.PROVIDERS:
        monkeypatch.delenv(var, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)


def test_no_keys_is_not_a_failure(monkeypatch):
    _only(monkeypatch)
    text, who = ms.commentary(REPORT)
    assert text is None
    assert "no key" in who


def test_the_first_provider_with_a_key_is_used(monkeypatch):
    _only(monkeypatch, ANTHROPIC_API_KEY="k", DEEPSEEK_API_KEY="k")
    monkeypatch.setattr(ms, "ask_anthropic", lambda key, prompt: "from claude")
    monkeypatch.setattr(ms, "ask_deepseek", lambda key, prompt: "from deepseek")
    # PROVIDERS holds the functions, so rebuild it the way the module does.
    monkeypatch.setattr(ms, "PROVIDERS", [
        ("Claude", "ANTHROPIC_API_KEY", ms.ask_anthropic),
        ("DeepSeek", "DEEPSEEK_API_KEY", ms.ask_deepseek)])
    text, who = ms.commentary(REPORT)
    assert text == "from claude" and who == "Claude"


def test_a_provider_that_is_out_of_quota_falls_through(monkeypatch):
    """The reason the second provider is in the list at all."""
    def dead(key, prompt):
        raise urllib.error.HTTPError("u", 429, "rate limited", {}, None)
    _only(monkeypatch, ANTHROPIC_API_KEY="k", DEEPSEEK_API_KEY="k")
    monkeypatch.setattr(ms, "PROVIDERS", [
        ("Claude", "ANTHROPIC_API_KEY", dead),
        ("DeepSeek", "DEEPSEEK_API_KEY", lambda key, prompt: "from deepseek")])
    text, who = ms.commentary(REPORT)
    assert text == "from deepseek"
    assert "HTTPError" in who          # the failure is recorded, not hidden


def test_every_provider_failing_still_returns(monkeypatch):
    def dead(key, prompt):
        raise urllib.error.URLError("no route")
    _only(monkeypatch, ANTHROPIC_API_KEY="k", DEEPSEEK_API_KEY="k")
    monkeypatch.setattr(ms, "PROVIDERS", [
        ("Claude", "ANTHROPIC_API_KEY", dead),
        ("DeepSeek", "DEEPSEEK_API_KEY", dead)])
    text, who = ms.commentary(REPORT)
    assert text is None and "URLError" in who


def test_an_empty_reply_counts_as_no_answer(monkeypatch):
    _only(monkeypatch, ANTHROPIC_API_KEY="k")
    monkeypatch.setattr(ms, "PROVIDERS", [
        ("Claude", "ANTHROPIC_API_KEY", lambda key, prompt: "   ")])
    text, who = ms.commentary(REPORT)
    assert text is None and "empty reply" in who


def test_the_summary_writes_one_file_and_exits_clean(tmp_path, monkeypatch):
    """It returns 0 even with nothing to say: a missing commentary is normal."""
    _only(monkeypatch)
    report = tmp_path / "latest.txt"
    report.write_text(REPORT)
    out = tmp_path / "commentary.md"
    assert ms.main(["--report", str(report), "--out", str(out)]) == 0
    assert out.exists()
    # The numbers survive into the file when no model wrote prose about them.
    assert "forward log" in out.read_text()
    assert report.read_text() == REPORT     # its input is left alone


def test_a_missing_report_is_an_error(tmp_path, monkeypatch):
    _only(monkeypatch)
    assert ms.main(["--report", str(tmp_path / "nope.txt"),
                    "--out", str(tmp_path / "out.md")]) == 1


def test_the_prompt_carries_the_sample_size_warning():
    """Commentary written without it would read a good month as confirmation."""
    assert "inside the noise" in ms.PROMPT
    assert "never recomputed" in ms.PROMPT
    assert "Do not suggest changing parameters" in ms.PROMPT
