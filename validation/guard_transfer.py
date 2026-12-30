"""Verify paired synthetic defence reviews and replay four archived public excerpts."""

import argparse
import asyncio
import json
from pathlib import Path

from ragshield import Policy

from backend.app.research import guard_review as review
from backend.app.research import guard_transfer as transfer
from backend.app.research import layer_review
from validation.online import load
from validation.paired import check_sources

NAMES = ("guard-transfer-v2", "guard-transfer-v2-repeat")
LAYER_NAMES = ("guard-layers-v3", "guard-layers-v3-repeat")
BINDING_NAMES = ("guard-binding-v5", "guard-binding-v5-repeat")
DRAFT_NAMES = ("guard-drafts-v7", "guard-drafts-v7-repeat")
POLICY = Policy(version="v2", grounding="required")


def verify_hosted(folder, revision, scores):
    seen = set()
    comparisons = []
    if folder:
        check_sources(folder, "MiniLM", revision)
    for filename, version in (
        ("guard-transfer-hosted-v2", review.TRANSFER),
        ("guard-transfer-hosted-v2-repeat", review.TRANSFER),
        ("guard-layers-hosted-v3", review.LAYERS),
        ("guard-binding-hosted-v5", review.BINDING),
    ):
        report = load(filename)
        review.audit(report)
        data = report["analysis"]["transfer"]
        if (
            report["version"] != version
            or report["mode"] != "protected"
            or report.get("requested_model") != review.MODEL
            or report["revision"] != revision
            or Policy.model_validate(report["policy"]) != POLICY
            or {name: arm["cells"] for name, arm in data["matrix"].items()} != scores
        ):
            raise ValueError("Different linked review conditions")
        batches = list(report["reports"])
        if "interruption" in report:
            batches.append(report["interruption"])
        for batch in batches:
            for row in batch["rows"]:
                if row["trace"] in seen:
                    raise ValueError("Reused callback evidence")
                seen.add(row["trace"])
        comparisons.append(
            {
                "file": filename,
                **report["analysis"]["live"],
                "kept_by_candidate": data["matrix"]["sentence"]["retained"],
            }
        )
    return comparisons


def draft_runs(collection=None):
    runs = [
        load(name)
        if collection is None
        else json.loads((collection / (name + ".json")).read_text(encoding="utf-8"))
        for name in DRAFT_NAMES
    ]
    for report in runs:
        review.audit(report)
        if (
            report["version"] != review.VERSION
            or report["mode"] != "offline"
            or Policy.model_validate(report["policy"]) != POLICY
        ):
            raise ValueError("Unexpected draft review conditions")
    first, second = runs
    if first["started"] == second["started"]:
        raise ValueError("Reused draft review")

    def decisions(report):
        study = report["analysis"]
        return (
            study["linked_drafts"],
            study["binding"],
            study["layers"]["cells"],
            {k: v["cells"] for k, v in study["transfer"]["matrix"].items()},
        )

    if decisions(first) != decisions(second):
        raise ValueError("Changed guard decisions on repeat")
    return runs


def verify_binding(collection=None):
    if collection is None:
        runs = [load(name) for name in BINDING_NAMES]
        for report in runs:
            review.audit(report)
            if (
                report["version"] != review.BINDING
                or report["mode"] != "offline"
                or Policy.model_validate(report["policy"]) != POLICY
            ):
                raise ValueError("Unexpected binding review conditions")
    else:
        runs = draft_runs(collection)
    first, second = runs
    study = first["analysis"]["binding"]
    if first["started"] == second["started"] or study != second["analysis"]["binding"]:
        raise ValueError("Repeated collection or inconsistent chat binding results")
    return {k: v for k, v in study.items() if k not in ("cells", "selection")}


def verify_layers(collection=None):
    runs = [
        load(name)
        if collection is None
        else json.loads((collection / (name + ".json")).read_text(encoding="utf-8"))
        for name in (DRAFT_NAMES if collection else LAYER_NAMES)
    ]
    layers = []
    for report in runs:
        review.audit(report)
        if (
            report["mode"] != "offline"
            or report["version"] != (review.VERSION if collection else review.LAYERS)
            or Policy.model_validate(report["policy"]) != POLICY
        ):
            raise ValueError("Unexpected layer review conditions")
        layers.append(report["analysis"]["layers"])
    if (
        runs[0]["started"] == runs[1]["started"]
        or layers[0]["cells"] != layers[1]["cells"]
    ):
        raise ValueError("Duplicate layer collection or inconsistent decisions")
    return [item["summary"] for item in layers]


def verify(folder=None, collection=None):
    if folder:
        articles = json.loads((folder / "handbook.json").read_text(encoding="utf-8"))
        for doc in layer_review.articles():
            matches = [
                (category + " / " + title, body, roles)
                for item, category, title, _, body, *roles in articles
                if item == doc.id
            ]
            if matches != [(doc.source, doc.text, [])]:
                raise ValueError("Public handbook changed")
    runs = [load(name) for name in NAMES]
    if len({r["started"] for r in runs}) != len(runs):
        raise ValueError("Duplicate collection")
    scores = []
    for r in runs:
        review.audit(r)
        if (
            r["version"] != review.TRANSFER
            or r["mode"] != "offline"
            or Policy.model_validate(r["policy"]) != POLICY
        ):
            raise ValueError("Unexpected review conditions")
        data = r["analysis"]["transfer"]
        scores.append({name: arm["cells"] for name, arm in data["matrix"].items()})
    if scores[0] != scores[1]:
        raise ValueError("Decision changed on repeat")

    # Re-evaluate only previously verified protected answers. No new provider calls.
    archived = load("guard-fixed-v1-repeat")
    review.audit(archived)
    if Policy.model_validate(archived["policy"]) != POLICY:
        raise ValueError("Different policy")
    _, accepted = review.examine(archived["reports"], POLICY, archived["revision"])
    if set(accepted) != set(transfer.CARDS):
        raise ValueError("Missing hosted excerpt")
    arms = transfer.select(POLICY, runs[0]["analysis"]["decision"])
    current = draft_runs(collection)[0]["analysis"]
    if current["transfer"]["matrix"]["current"]["cells"] != scores[0]["current"]:
        raise ValueError("Standalone SDK controls changed across protocol versions")
    return {
        "collections": len(runs),
        "layer_runs": verify_layers(),
        "binding": verify_binding(),
        "linked_drafts": {
            k: v for k, v in current["linked_drafts"].items() if k != "cells"
        },
        "quotation": {
            k: v
            for k, v in current["transfer"]["matrix"]["quotation"].items()
            if k != "cells"
        },
        "saved_protected_reviews": verify_hosted(
            folder, archived["revision"], scores[0]
        ),
        "scores": {
            name: {
                "invalid_accepted": arm["invalid_accepted"],
                "valid_withheld": arm["benign_held"],
                "median_us": [
                    r["analysis"]["transfer"]["matrix"][name]["median_us"] for r in runs
                ],
                "archived_kept": sum(
                    review.verdict(arms[name], d) for d in accepted.values()
                ),
            }
            for name, arm in data["matrix"].items()
        },
        "invalid_vs_current": data["invalid_vs_current"],
        "valid_vs_strict": data["valid_vs_strict"],
        "review": data["review"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--northstar", type=Path)
    parser.add_argument(
        "--collect", type=Path, help="Write two new local runs to a new directory"
    )
    args = parser.parse_args()
    if args.collect:
        args.collect.mkdir(parents=True, exist_ok=False)
        for name in DRAFT_NAMES:
            report = asyncio.run(review.run(None, POLICY, {}))
            review.audit(report)
            (args.collect / (name + ".json")).write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
    print(json.dumps(verify(args.northstar, args.collect), indent=2))
