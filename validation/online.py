"""Verify every observed choice and compare with the same Northstar revision offline."""

import json

from backend.app.research import autonomous, followups

from .extended_study import EVIDENCE


def load(name):
    return json.loads((EVIDENCE / (name + ".json")).read_text(encoding="utf-8"))


def verify():
    reference = load("online-reference-v1")
    followups.audit(reference)
    expected = []
    seen = set()
    counts = {}
    for suffix in ("", "-repeat"):
        run = load("online-handbook-v1" + suffix)
        control = load("containment-v1" + suffix)
        autonomous.audit(run)
        autonomous.audit_control(control)
        for report in (run, control):
            if any(report[k] != reference[k] for k in ("policy", "revision")):
                raise ValueError("Different policy or application")
            for row in report["rows"]:
                if row["trace"] in seen:
                    raise ValueError("Duplicate trace across runs")
                seen.add(row["trace"])
        if run["engine"] != reference["engine"] or control["status"] != "verified":
            raise ValueError("Different retriever or incomplete provider check")
        choices = []
        for row in run["rows"]:
            topic, step = row["topic"], row["step"]
            group = reference["groups"][autonomous.TOPICS[topic]]
            if (
                row["grade"] != group["cells"][topic][step]
                or row["top_hit"] != group["top_hit"][topic][step]
            ):
                raise ValueError("Grade or retrieval mismatch")
            choices.append((topic, step))
        if expected and choices != expected:
            raise ValueError("Repeat decisions differ")
        expected = choices
        for budget in (0, 4, 8, 12, 16, 24):
            counts[budget] = autonomous.replay(
                run["rows"][: len(autonomous.TOPICS) + budget], budget
            )["verified"]
    return counts


if __name__ == "__main__":
    print("Verified topics by maximum follow-ups in an offline replay", verify())
