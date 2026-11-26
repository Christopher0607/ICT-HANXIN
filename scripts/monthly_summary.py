"""Optional commentary on the month. Reads the numbers; cannot change them.

    uv run python scripts/monthly_summary.py

Runs after scripts/monthly_update.py, which does the actual work. Everything
that decides a figure -- fetching bars, merging them, scoring the strategy,
appending the forward log -- is deterministic and happens there. This step
only reads docs/monthly_latest.txt and writes prose beside it.

That split is the point. A forward log whose contents a model can influence is
not a forward log, and a pipeline that needs a model to run is a pipeline that
stops when a quota does. So this script writes to one file, never to
docs/forward_log.csv or anything under data/, and the monthly job succeeds
whether or not it runs at all.

Providers are tried in order and the first that answers wins:

    ANTHROPIC_API_KEY   -> api.anthropic.com      (MONTHLY_ANTHROPIC_MODEL)
    DEEPSEEK_API_KEY    -> api.deepseek.com       (MONTHLY_DEEPSEEK_MODEL)

With neither key, or when both fail, the file still gets written -- from the
numbers, with no commentary. That is the normal state, not an error.

Model names move. Both are environment variables so a rename is a settings
change rather than a code change; the defaults are what was current when this
was written and should be checked if a call returns a model-not-found error.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

REPORT = pathlib.Path("docs/monthly_latest.txt")
OUT = pathlib.Path("docs/monthly_commentary.md")
TIMEOUT = 120

PROMPT = """You are reading the monthly output of a futures trading research \
project. Write a short commentary for its owner: at most 150 words, plain \
language, no headings, no bullet points.

Context that is true regardless of this month's numbers, and that the \
commentary must respect:

- The forward log is an append-only record started 2026-08-29. It exists to \
test whether the strategy has an edge on data nobody had seen. It is never \
recomputed and its parameters are never tuned in response to a result.
- At this sample size almost any month sits inside the noise. The log's own \
standard error has been larger than its cumulative total. A good month is not \
confirmation and a bad month is not breakage.
- Six to twelve months is where the record starts to mean something.

Say what changed, whether anything in the output looks like a fault rather \
than a result (a failed step, a gap in the data, a number that cannot be \
right), and nothing else. Do not suggest changing parameters, risk, or the \
strategy. Do not predict. If the month is unremarkable, say that in one \
sentence.

Here is this month's output:

```
{report}
```"""


def _post(url: str, headers: dict, payload: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"content-type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read())


def ask_anthropic(key: str, prompt: str) -> str:
    model = os.environ.get("MONTHLY_ANTHROPIC_MODEL", "claude-sonnet-5-5")
    body = _post("https://api.anthropic.com/v1/messages",
                 {"x-api-key": key, "anthropic-version": "2023-06-01"},
                 {"model": model, "max_tokens": 600,
                  "messages": [{"role": "user", "content": prompt}]})
    return "".join(b.get("text", "") for b in body.get("content", [])).strip()


def ask_deepseek(key: str, prompt: str) -> str:
    model = os.environ.get("MONTHLY_DEEPSEEK_MODEL", "deepseek-reasoner")
    body = _post("https://api.deepseek.com/chat/completions",
                 {"authorization": f"Bearer {key}"},
                 {"model": model, "max_tokens": 600,
                  "messages": [{"role": "user", "content": prompt}]})
    return body["choices"][0]["message"]["content"].strip()


#: In order. The second exists because the first has a quota.
PROVIDERS = [
    ("Claude", "ANTHROPIC_API_KEY", ask_anthropic),
    ("DeepSeek", "DEEPSEEK_API_KEY", ask_deepseek),
]


def commentary(report: str) -> tuple[str | None, str]:
    """The first provider that answers, and a line saying what happened."""
    prompt = PROMPT.format(report=report)
    notes = []
    for name, env, ask in PROVIDERS:
        key = os.environ.get(env, "").strip()
        if not key:
            notes.append(f"{name}: no key")
            continue
        try:
            text = ask(key, prompt)
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError,
                TimeoutError, json.JSONDecodeError) as exc:
            # A provider that is down or out of quota is the reason the next
            # one is in the list, so this is a note and not a failure.
            notes.append(f"{name}: {type(exc).__name__}")
            continue
        text = (text or "").strip()
        if text:
            return text, f"{name} ({', '.join(notes)})" if notes else name
        notes.append(f"{name}: empty reply")
    return None, ", ".join(notes)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--report", default=str(REPORT))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)

    path = pathlib.Path(args.report)
    if not path.exists():
        print(f"{path} not found; run scripts/monthly_update.py first",
              file=sys.stderr)
        return 1
    report = path.read_text()

    text, who = commentary(report)
    body = [
        "# Monthly commentary",
        "",
        "Generated prose about the numbers in `monthly_latest.txt`. It is",
        "commentary only: the figures, the forward log and the data are",
        "produced by `scripts/monthly_update.py` and no model touches them.",
        "",
    ]
    body += ([f"_Written by {who}._", "", text] if text
             else [f"_No commentary this month ({who}). The numbers below are",
                   "the whole report._", "", "```", report.strip(), "```"])
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(body) + "\n")
    print(f"wrote {out} ({'commentary from ' + who if text else 'no commentary'})")
    # Never fails the monthly job: the commentary is the part that is allowed
    # to be missing.
    return 0


if __name__ == "__main__":
    sys.exit(main())
