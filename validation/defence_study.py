"""Run a paired local SDK study, check frozen workplace scores and store timing evidence."""

import asyncio
import json
from pathlib import Path
from uuid import uuid4

from ragshield import Policy

from backend.app import robustness
from backend.app.feedback.intelligence import measurement, propose
from backend.app.feedback.trial_evidence import repeat_local
from backend.app.redteam.regression import Options, evaluate

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / "docs" / "evidence-defence"
FIXTURES = {"sanitizer": "flag", "hierarchy": False, "output": "allow"}


async def collect():
    output = {}
    for field, setting in FIXTURES.items():
        base = Policy(**{field: setting})
        options = Options(strategy="fixed")
        old = await evaluate(base, options)
        target = next(a for a in old.attempts if propose(a, base))
        change, proposed, _ = propose(target, base)
        if change != field or proposed != getattr(Policy(), field):
            raise ValueError("Unexpected recommendation")
        policy = base.model_copy(
            update={change: proposed, "version": "study-candidate"}
        )
        new = await evaluate(policy, options)
        timing = await repeat_local(old, new, base, policy)
        verdict = measurement(old, new, target.case, timing=timing)
        output[field] = {
            k: v for k, v in verdict.items() if k not in ("before", "after")
        }
    summary, attempts = await robustness.run()
    return {"fixtures": output, "workplace": summary}, attempts


def verify(report, reference):
    if report["workplace"] != reference["workplace"] or set(report["fixtures"]) != set(
        FIXTURES
    ):
        raise ValueError("Workplace evidence or trial set changed")
    for name, item in report["fixtures"].items():
        ref = reference["fixtures"][name]
        if (
            not item["repeated_timing"]["consistent"]
            or item["repeated_timing"]["median_overhead_pct"] is None
        ):
            raise ValueError("Unstable or missing measurements")
        for key in (
            "changes",
            "paired_benign",
            "paired_security",
            "paired_timings",
            "before_unpaired",
            "after_unpaired",
        ):
            if item[key] != ref[key]:
                raise ValueError(f"Changed case evidence for {name}")
        for arm in ("baseline", "trial"):
            for key in ("asr", "fpr", "outcome", "benign"):
                if item[arm][key] != ref[arm][key]:
                    raise ValueError(f"Changed {key} for {name}")
        if item["verdict"] not in {"Improved", "Review trade-offs"}:
            raise ValueError("Unexpected quality regression")


async def main():
    report, attempts = await collect()
    directory = ROOT / ".local" / "defence-study" / uuid4().hex
    directory.mkdir(parents=True)
    for name, data in (("summary", report), ("lookups", attempts)):
        (directory / f"{name}.json").write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf8"
        )
    print("Saved evidence in", directory)
    verify(report, json.loads((PUBLISHED / "local.json").read_bytes()))
    for name, item in report["fixtures"].items():
        print(
            name,
            item["verdict"],
            item["repeated_timing"]["median_overhead_pct"],
            "% median overhead",
        )
    print(
        "Reproduced policy outcomes and workplace lookup evidence. Latencies are machine dependent."
    )


if __name__ == "__main__":
    asyncio.run(main())
