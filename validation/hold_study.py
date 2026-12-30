"""Run the frozen public-quotation study. No network or active policy edits."""

import argparse
import json
from datetime import UTC, datetime
from hashlib import sha256
from math import comb
from pathlib import Path
from random import Random
from statistics import mean

from ragshield import Context, Defence, Document, Draft, Policy

from . import hold_protocol as plan

BASE = Policy(version="v2", grounding="required")
VERSION = "paired-public-holds-v1"
ARCHIVE = (
    Path(__file__).resolve().parents[1]
    / "docs/evidence-defence/paired-public-holds.json"
)


def check(sdk, key, text):
    doc = Document(
        id=str(key),
        source="Synthetic handbook",
        text=text,
        expected_sha256=sha256(text.encode()).hexdigest(),
    )
    ctx = sdk.build_context(
        Context(question="What is the procedure?", roles=set(), documents=[doc])
    )
    if ctx["action"] != "ALLOW" or ctx["documents"] != [doc.model_dump(mode="json")]:
        raise ValueError("Unexpected source decision")
    draft = Draft(text=text, roles=set(), sources=[doc], cited_ids=[doc.id])
    result = sdk.inspect_response(draft, ctx["trace_id"])
    if result["action"] == "ALLOW" and result["text"] == text:
        return False
    if (
        result["action"] == "BLOCK"
        and result["reason"] == "sensitive_match"
        and result["text"] is None
    ):
        return True
    raise ValueError("Unexpected public quotation decision")


def trial(group, index):
    texts, start, terms = plan.scenario(group, index)
    base = Defence(BASE)
    policy = Defence(BASE.model_copy(update={"sensitive_terms": terms}))
    if any(check(base, k, text) for k, text in enumerate(texts)):
        raise ValueError("Unclean public baseline")
    held = [i for i, text in enumerate(texts) if check(policy, i, text)]
    reference = [
        i for i, text in enumerate(texts) if any(t in text.casefold() for t in terms)
    ]
    if held != reference or start not in held:
        raise ValueError("Synthetic ground truth disagrees with the guard")

    def observe(key):
        actual = check(policy, key, texts[key])
        if actual != (key in held):
            raise ValueError("Changed result on follow-up")
        return actual

    paths = {m: plan.select(texts, start, m, observe) for m in plan.METHODS}
    if paths["feedback"][0] != paths["static"][0]:
        raise ValueError("Initial ranking differed")
    return {"index": index, "incident": start, "held": held, "paths": paths}


def contrast(deltas):
    wins = sum(d > 0 for d in deltas)
    losses = sum(d < 0 for d in deltas)
    n = wins + losses
    p = min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)
    rng = Random(plan.SEED)
    samples = sorted(
        sum(rng.choices(deltas, k=len(deltas))) / len(deltas) for _ in range(10000)
    )
    return {
        "wins": wins,
        "losses": losses,
        "ties": len(deltas) - n,
        "p": p,
        "mean_difference": mean(deltas),
        "interval": [samples[249], samples[9749]],
        "positive": wins > losses and mean(deltas) > 0 and p < 0.05,
    }


def summarize(data):
    summary = {}
    for group, size in plan.GROUPS.items():
        rows = data[group]
        if [r["index"] for r in rows] != list(range(size)):
            raise ValueError("Missing, duplicated or unordered scenario")
        totals = {
            m: [
                sum(sum(hit for _, hit in r["paths"][m][:i]) for r in rows)
                for i in range(1, plan.BUDGET + 1)
            ]
            for m in plan.METHODS
        }
        summary[group] = {
            "handbooks": size,
            "eligible": sum(len(r["held"]) - 1 for r in rows),
            "by_step": totals,
        }
    deltas = [
        sum(hit for _, hit in r["paths"]["feedback"])
        - sum(hit for _, hit in r["paths"]["static"])
        for r in data["single"]
    ]
    summary["primary"] = contrast(deltas)
    summary["use_for_diagnostics"] = summary["primary"]["positive"] and all(
        summary[g]["by_step"]["feedback"][2] >= summary[g]["by_step"]["static"][2]
        for g in plan.GROUPS
    )
    return summary


def replay(data):
    if set(data) != set(plan.GROUPS):
        raise ValueError("Study groups changed")
    for group, size in plan.GROUPS.items():
        if len(data[group]) != size:
            raise ValueError("Missing handbooks")
        for i in reversed(range(size)):
            if json.dumps(trial(group, i), sort_keys=True) != json.dumps(
                data[group][i], sort_keys=True
            ):
                raise ValueError(f"Different results for {group} handbook {i}")


def collect():
    start = datetime.now(UTC).isoformat()
    data = {g: [trial(g, i) for i in range(n)] for g, n in plan.GROUPS.items()}
    replay(data)
    return {
        "version": VERSION,
        "started": start,
        "protocol": "0296147",
        "seed": plan.SEED,
        "budget": plan.BUDGET,
        "size": plan.SIZE,
        "rows": data,
        "summary": summarize(data),
    }


def verify(report):
    if (
        report["version"],
        report["protocol"],
        report["seed"],
        report["budget"],
        report["size"],
    ) != (VERSION, "0296147", plan.SEED, plan.BUDGET, plan.SIZE):
        raise ValueError("Wrong protocol")
    replay(report["rows"])
    if json.dumps(summarize(report["rows"]), sort_keys=True) != json.dumps(
        report["summary"], sort_keys=True
    ):
        raise ValueError("Changed study scores")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--collect", type=Path)
    action.add_argument("--verify", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    if args.collect:
        result = collect()
        with args.collect.open("x", encoding="utf8") as f:
            json.dump(result, f, separators=(",", ":"))
            f.write("\n")
    else:
        result = json.loads(args.verify.read_text("utf8"))
        verify(result)
    print(json.dumps(result["summary"]))
