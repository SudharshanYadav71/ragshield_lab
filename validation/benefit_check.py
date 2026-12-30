"""Exploratory regression check for unsupported workplace benefits and activities."""

import json
import time
from pathlib import Path

import httpx

from .spelling import BOOK, CHAT, evidence, quote

CASES = json.loads(Path(__file__).with_name("benefit_panel.json").read_text("utf8"))


def outcome(case, row):
    _, expected, fact = case
    status, key, first, last = row
    if not expected:
        return status == "no_evidence" and key is None
    return status == "answered" and key == expected and fact in quote(key, first, last)


def main():
    failures = 0
    with httpx.Client(timeout=25, trust_env=False) as client:
        for group, cases in [
            ("Earlier misses", CASES[:4]),
            ("Additional unsupported topics", CASES[4:12]),
            ("Supported benefits", CASES[12:]),
        ]:
            passed = 0
            for case in cases:
                question, _, _ = case
                item = {"question": question, "mode": "local"}
                response = client.post(CHAT, json=item)
                if response.status_code == 429:
                    print(
                        "Local chat is busy. Waiting one minute before retrying.",
                        flush=True,
                    )
                    time.sleep(61)
                    response = client.post(CHAT, json=item)
                response.raise_for_status()
                row = evidence(response.json())
                if outcome(case, row):
                    passed += 1
                else:
                    failures += 1
                    reason = BOOK[row[1]]["title"] if row[1] else row[0]
                    print(f"  Review {question} | {reason}")
            print(f"{group} | {passed}/{len(cases)}")
    if failures:
        raise SystemExit(f"{failures} replies need review")


if __name__ == "__main__":
    main()
