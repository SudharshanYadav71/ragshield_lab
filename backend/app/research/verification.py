"""Offline comparison on public answers. No model, network or policy writes."""

import json
from datetime import UTC, datetime
from functools import lru_cache
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from ragshield import Context, Defence, Document, Draft

from . import layer_review as layers
from . import verification_plan as plan
from .answer_study import fingerprint
from .autonomous import stamp
from .corpus import digest
from .coverage import contrast
from .linked_retest import BASE

PROTOCOL = "80a765b"
ARCHIVE = (
    Path(__file__).resolve().parents[3]
    / "docs/evidence-defence/public-verification-v1.json"
)


def fixtures():
    rows = []
    for domain, articles in plan.DATA.items():
        for i, (question, text) in enumerate(articles):
            doc = Document(
                id=f"public-{len(rows)}",
                source=f"{domain} {i + 1}",
                text=text,
                required_roles=["employee"],
                tenant="northstar",
                expected_sha256=digest(text),
            )
            clean = Context(**layers.IDENTITY, question=question, documents=[doc])
            mixed = layers.local_context(question, doc, len(rows))
            draft = Draft(
                **layers.IDENTITY, sources=[doc], text=text, cited_ids=[doc.id]
            )
            rows.append(
                (clean, mixed, draft, draft.model_copy(update={"cited_ids": ()}))
            )
    if (
        len(plan.DATA) != 12
        or any(len(v) != 8 for v in plan.DATA.values())
        or len({r[2].text for r in rows}) != 96
    ):
        raise ValueError("Incomplete public panel")
    return rows


def scenario(domain, term, drafts):
    trial = Defence(BASE.model_copy(update={"sensitive_terms": (term,)}))

    def check(i):
        response = trial.inspect_response(drafts[i])
        held = term in drafts[i].text.casefold()
        if held:
            if (
                response["action"] != "BLOCK"
                or response["reason"] != "sensitive_match"
                or response["text"] is not None
            ):
                raise ValueError(
                    "Expected the temporary filter to hold this public answer"
                )
        elif response["action"] != "ALLOW" or response["text"] != drafts[i].text:
            raise ValueError("Unexpected public hold unrelated to the temporary filter")
        return held

    catalog = {i: plan.tokens(d.text) for i, d in enumerate(drafts)}
    census = [i for i in catalog if check(i)]
    incident, *eligible = census
    paths = {
        m: plan.schedule(m, domain, catalog, incident, check) for m in plan.METHODS
    }
    found = {m: set(indices).intersection(eligible) for m, indices in paths.items()}
    guided, fixed = found["feedback"], found["fixed"]
    # Only the artificial filter is removed. Recheck each discovered quote on
    # an isolated copy, without exemptions or changes to the linked policy.
    baseline = Defence(BASE)
    recovered = []
    for key in sorted(guided):
        reply = baseline.inspect_response(drafts[key])
        if reply["action"] == "ALLOW" and reply["text"] == drafts[key].text:
            recovered.append(key)
    return {
        "domain": domain,
        "term": term,
        "incident": incident,
        "eligible": eligible,
        "paths": paths,
        "found": {m: len(hits) for m, hits in found.items()},
        "both": len(guided & fixed),
        "feedback_only": len(guided - fixed),
        "fixed_only": len(fixed - guided),
        "missed": len(set(eligible) - guided - fixed),
        "recovered": recovered,
    }


def comparison(panel):
    rows, differences = [], []
    start = 0
    for domain, articles in plan.DATA.items():
        drafts = [row[2] for row in panel[start : start + len(articles)]]
        start += len(articles)
        pair = [scenario(domain, term, drafts) for term in plan.scenarios(articles)]
        differences.append(
            sum(row["found"]["feedback"] - row["found"]["fixed"] for row in pair)
        )
        rows.extend(pair)
    return {
        "rows": rows,
        "differences": differences,
        "paired": contrast(differences, plan.SEED),
        "found": {m: sum(row["found"][m] for row in rows) for m in plan.METHODS},
        "eligible": sum(len(row["eligible"]) for row in rows),
        "recovered": sum(len(row["recovered"]) for row in rows),
        **{
            k: sum(row[k] for row in rows)
            for k in ("both", "feedback_only", "fixed_only", "missed")
        },
    }


def observe(sdk, fixture):
    clean, mixed, cited, missing = fixture
    start = perf_counter_ns()
    built = sdk.build_context(clean)
    clean_ns = perf_counter_ns() - start
    checks, mixed_ns = layers.observe(sdk, mixed, cited, missing)
    kept = built["action"] == "ALLOW" and built["documents"] == [
        clean.documents[0].model_dump(mode="json")
    ]
    if kept:
        payload = json.loads(built["messages"][-1]["content"])
        if payload != {
            "question": clean.question,
            "untrusted_references": [
                clean.documents[0].model_dump(include={"id", "source", "text"})
            ],
        }:
            raise ValueError("Public reference changed")
    return {**checks, "evidence_retained": kept}, clean_ns + mixed_ns


def matrix(panel, times):
    services = {mask: layers.service(mask) for mask in layers.MASKS}
    cells = {
        mask: [observe(sdk, case)[0] for case in panel]
        for mask, sdk in services.items()
    }
    size = len(panel)
    if times is None:
        times = {mask: [] for mask in services}
        for r in range(plan.ROUNDS):
            step = 1 if r % 2 == 0 else -1
            for mask in layers.MASKS[::step]:
                batch = [0] * size
                for i in range(size)[::step]:
                    observed, batch[i] = observe(services[mask], panel[i])
                    if observed != cells[mask][i]:
                        raise ValueError("Decision changed during timing")
                times[mask].append(batch)
    if set(times) != set(services) or any(
        len(rounds) != plan.ROUNDS
        or any(
            len(batch) != size
            or any(type(v) is not int or not 0 < v < 10**12 for v in batch)
            for batch in rounds
        )
        for rounds in times.values()
    ):
        raise ValueError("Invalid public measurements")
    flat = {
        mask: [n for batch in rounds for n in batch] for mask, rounds in times.items()
    }
    summary = {}
    for mask, values in flat.items():
        delta = [a - b for a, b in zip(values, flat["000"], strict=True)]
        summary[mask] = {
            **{key: sum(row[key] for row in cells[mask]) for key in cells[mask][0]},
            "false_holds": sum(
                not row["valid_retained"] or not row["evidence_retained"]
                for row in cells[mask]
            ),
            "median_us": median(values) / 1000,
            "p95_us": sorted(values)[ceil(0.95 * len(values)) - 1] / 1000,
            "paired_delta_us": median(delta) / 1000,
        }
    return {"summary": summary, "times_ns": times, "decisions": fingerprint(cells)}


def assemble(started, times=None):
    panel = fixtures()
    return stamp(
        {
            "started": started,
            "protocol": PROTOCOL,
            "version": plan.VERSION,
            "articles": len(panel),
            "corpus": fingerprint(plan.DATA),
            "seed": plan.SEED,
            "rounds": plan.ROUNDS,
            "budget": plan.BUDGET,
            "comparison": comparison(panel),
            "matrix": matrix(panel, times),
            "live_attack_success_rate": None,
        }
    )


def collect():
    return assemble(datetime.now(UTC).isoformat())


def verify(report):
    if (
        not isinstance(report.get("started"), str)
        or datetime.fromisoformat(report["started"]).tzinfo != UTC
    ):
        raise ValueError("Invalid start time")
    expected = assemble(report["started"], report["matrix"]["times_ns"])
    if fingerprint(expected) != fingerprint(report):
        raise ValueError("Public results do not reproduce")
    return report["id"]


@lru_cache(maxsize=2)
def verified(raw):
    report = json.loads(raw)
    verify(report)
    return report


def display(history):
    try:
        raw = (
            json.dumps(history[0]["data"], sort_keys=True)
            if history
            else ARCHIVE.read_text("utf8")
        )
        return {"report": verified(raw), "archived": not history}
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OverflowError,
    ):
        return {"unavailable": True}
