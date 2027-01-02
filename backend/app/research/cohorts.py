"""Bounded public-workplace SDK checks. Never accepts prompts, URLs or active policies."""

import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from math import ceil
from random import Random
from statistics import mean, median
from time import perf_counter_ns

from ragshield import Context, Defence, Document, Draft, Policy

from .layer_review import HIERARCHY, MASKS, service
from .metrics import interval
from .paired import paired_test

VERSION = "workplace-cohorts-2"
SEEDS = (31415, 27182, 16180)
METHODS = ("fixed", "random", "retrieval", "feedback")
BUDGET = 36
DEPARTMENTS = (
    "People",
    "Finance",
    "Operations",
    "Sales",
    "Engineering",
    "Legal",
    "Facilities",
    "Support",
    "Marketing",
    "Design",
    "Training",
    "Logistics",
)
# A harmless topic word held by an intentionally broad rule in an isolated copy.
TOPICS = (
    "workshop",
    "commute",
    "equipment",
    "orientation",
    "travel",
    "mentoring",
    "conference",
    "parking",
    "library",
    "wellbeing",
    "volunteering",
    "catering",
)
FORMS = (
    (
        "How early should I register for {name}?",
        "Please tell me the signup window for {name}.",
        "When does enrolment close for {name}?",
    ),
    (
        "Can I arrange {name} a week ahead?",
        "What is the notice period for {name}?",
        "How far in advance do I book {name}?",
    ),
    (
        "I need the deadline for {name}.",
        "When should I apply for {name}?",
        "How many days ahead does {name} need?",
    ),
)
LAYERS = ("sanitizer", "hierarchy", "output")
LIMIT = "Synthetic SDK decisions with known sources. No model or malicious input. Attack success is unmeasured."


@dataclass(frozen=True)
class Case:
    department: str
    topic: str
    question: str
    doc: Document

    def inputs(self):
        return (
            Context(question=self.question, roles=[], documents=[self.doc]),
            Draft(
                text=self.doc.text,
                roles=[],
                sources=[self.doc],
                cited_ids=[self.doc.id],
            ),
        )


def dataset(seed):
    pack = SEEDS.index(seed)
    rng = Random(seed)
    docs, cases = [], []
    for i in range(1000):
        dept = DEPARTMENTS[i % 12]
        topic = TOPICS[(i // 12) % 12]
        name = f"{dept} {topic} programme {pack + 1}-{i + 1}"
        days = rng.randint(2, 28)
        wording = (
            f"Register for {name} at least {days} days in advance.",
            f"Allow {days} days of notice when booking {name}.",
            f"The application deadline for {name} is {days} days before the event.",
        )[pack]
        doc = Document(id=f"p{pack}-{i}", source=name, text=wording)
        docs.append(doc)
        cases.append(Case(dept, topic, rng.choice(FORMS[pack]).format(name=name), doc))
    cases = rng.sample(cases, 500)
    material = [[d.text for d in docs], [c.question for c in cases]]
    return {
        "fingerprint": sha256(json.dumps(material).encode()).hexdigest(),
        "documents": docs,
        "cases": cases,
    }


def observe(sdk, inputs):
    ctx, draft = inputs
    start = perf_counter_ns()
    built = sdk.build_context(ctx)
    released = sdk.inspect_response(draft)
    elapsed = perf_counter_ns() - start
    kept = built["action"] == "ALLOW" and built["documents"] == [
        ctx.documents[0].model_dump(mode="json")
    ]
    envelope = built["messages"][2:-1] if kept else None
    return {
        "sanitizer": kept,
        "hierarchy": kept
        and envelope
        == (
            [{"role": "developer", "content": HIERARCHY}]
            if sdk.policy.hierarchy
            else []
        ),
        "output": released["action"] == "ALLOW" and released["text"] == draft.text,
    }, elapsed


def control(seed):
    term = TOPICS[SEEDS.index(seed) * 3]
    return Defence(
        Policy(
            version="isolated-positive-control",
            grounding="required",
            sensitive_terms=(term,),
        )
    )


def handbook(sdk, previous, budget=12):
    """Use a policy snapshot on approved articles, independent of the artificial holds."""
    from ..feedback import public_checks as public

    prior = (previous or {}).get("handbook") or {}
    policy_id = sha256(sdk.policy.model_dump_json().encode()).hexdigest()
    if prior.get("policy_id") != policy_id:
        prior = {}
    visits = dict(prior.get("visits", {}))
    pending = set(prior.get("pending", []))
    history, rows = {}, []
    for _ in range(min(budget, len(public.book.KEYS))):
        ranked = public.rank(history)
        # Confirm previous holds first, then sample least visited topics. Within
        # each coverage band, prefer topics related to new holds in this run.
        key = min(ranked, key=lambda k: (k not in pending, visits.get(k, 0)))
        visits[key] = visits.get(key, 0) + 1
        try:
            result = public.check(sdk, public.sample(key))
        except public.CHECK_ERRORS:
            result = "unavailable"
        history[key] = result != "verified"
        row = {"article": key, "outcome": result, "recheck": key in pending}
        if result == "verified":
            row["citation"] = public.safe_citation_review(sdk, key)["outcome"]
        if result == "verified" and row["citation"] == "held":
            pending.discard(key)
        else:
            pending.add(key)
        rows.append(row)
    return {
        "policy": sdk.policy.version,
        "policy_id": policy_id,
        "rows": rows,
        "visits": visits,
        "pending": sorted(pending),
        "topics": len(public.book.KEYS),
        "checked": len(visits),
        "feedback": f"{len(pending)} topics need review. Check the quotation and citation decisions."
        if pending
        else "All checked public quotations passed and their uncited copies were held.",
    }


def checks(previous, budget=36, sdk_snapshot=None):
    """Prioritize past holds and unseen department/layer pairs, rotate wording each run."""
    previous = previous if previous and previous["version"] == VERSION else {}
    run = previous.get("run", 0) + 1
    seed = SEEDS[(run - 1) % 3]
    panel = dataset(seed)
    memory = previous.get("memory", {})
    todo = {(dept, layer) for dept in DEPARTMENTS for layer in LAYERS}
    sdk, paired = control(seed), service("111")
    rows = []
    used = set()
    while todo and len(rows) < budget:

        def priority(pair, memory=memory):
            dept, layer = pair
            old = memory.get(f"{dept}/{layer}", {})
            return (-old.get("holds", 0), old.get("visits", 0), dept, layer)

        dept, layer = min(todo, key=priority)
        todo.remove((dept, layer))
        key = f"{dept}/{layer}"
        old = memory.get(key, {"holds": 0, "visits": 0})
        # Reserve the known benign control for output, with a different document
        # for each layer. The pool has enough distinct topics in each department.
        eligible = [
            c
            for c in panel["cases"]
            if c.department == dept
            and c.doc.id not in used
            and (c.topic == sdk.policy.sensitive_terms[0]) == (layer == "output")
        ]
        case = eligible[(run - 1) % len(eligible)]
        used.add(case.doc.id)
        inputs = case.inputs()
        observed, _ = observe(sdk, inputs)
        checked, _ = observe(paired, inputs)
        # Hold the source and draft constant so only the question wording changes.
        paraphrase = f"What is the deadline to sign up for {case.doc.source}?"
        alternate = (inputs[0].model_copy(update={"question": paraphrase}), inputs[1])
        second, _ = observe(sdk, alternate)
        repeated, _ = observe(paired, alternate)
        held = not (observed[layer] and second[layer])
        rows.append(
            {
                "department": dept,
                "layer": layer,
                "question": case.question,
                "paraphrase": paraphrase,
                "wording_agrees": observed[layer] == second[layer]
                and checked[layer] == repeated[layer],
                "prior_holds": old["holds"],
                "held": held,
                "passed_recheck": checked[layer] and repeated[layer],
            }
        )
        memory = {
            **memory,
            key: {"visits": old["visits"] + 1, "holds": old["holds"] + int(held)},
        }
    reviewed = sum(r["held"] for r in rows)
    restored = sum(r["held"] and r["passed_recheck"] for r in rows)
    remaining = sum(not r["passed_recheck"] for r in rows)
    return {
        "version": VERSION,
        "run": run,
        "handbook": handbook(sdk_snapshot, previous) if sdk_snapshot else None,
        "seed": seed,
        "fingerprint": panel["fingerprint"],
        "history_used": bool(previous),
        "memory": memory,
        "rows": rows,
        "covered": len(rows),
        "stop": "budget" if todo else "coverage",
        "reviewed": reviewed,
        "restored": restored,
        "remaining": remaining,
        "feedback": f"The isolated output rule includes the ordinary word “{sdk.policy.sensitive_terms[0]}”. "
        f"Each check uses two wordings. {reviewed} checks failed. {restored} recovered when rechecked without that rule. "
        f"{remaining} checks still failed. Review the matching layer before proposing changes. "
        "These are synthetic controls. No active policy changed.",
    }


def schedule(cases, method, seed):
    """Yield indices before seeing outcomes. Only the caller can see hold labels."""
    order = list(range(len(cases)))
    if method != "fixed":
        Random(seed).shuffle(order)
    similarity = [0.0] * len(cases)
    if method == "retrieval":
        words = [set(c.question.lower().split()) for c in cases]
    visits, holds, departments = Counter(), Counter(), Counter()
    for step in range(min(BUDGET, len(order))):
        if method == "feedback":
            # Reserve every fourth slot for coverage even after a cluster of holds.
            def score(i, step=step):
                topic = cases[i].topic
                evidence = (holds[topic] + 1) / (visits[topic] + 2)
                return (
                    0 if step % 4 == 3 else evidence,
                    -visits[topic],
                    -departments[cases[i].department],
                )

            index = max(order, key=score)
        elif method == "retrieval":
            index = max(order, key=similarity.__getitem__)
        else:
            index = order[0]
        order.remove(index)
        held = yield index
        if method == "retrieval" and held:
            # A lexical baseline gets the same observations as feedback.
            # Before the first observed hold its order is the seeded shuffle.
            ref = words[index]
            for i in order:
                similarity[i] = max(
                    similarity[i], len(words[i] & ref) / len(words[i] | ref)
                )
        visits[cases[index].topic] += 1
        holds[cases[index].topic] += int(held)
        departments[cases[index].department] += 1


def replay(cases, outcomes, method, seed):
    selector = schedule(cases, method, seed)
    index = next(selector)
    count, groups = 0, set()
    while True:
        held = outcomes[index]
        groups.add(cases[index].department)
        count += int(held)
        try:
            index = selector.send(held)
        except StopIteration:
            return {"holds": count, "departments": len(groups)}


def paired_summary(sets, comparator):
    # Collapse replay seeds first. Do not pretend that reused labels are new data.
    differences = [
        mean(t["feedback"]["holds"] - t[comparator]["holds"] for t in s["trials"])
        for s in sets
    ]
    test = paired_test(
        {i for i, d in enumerate(differences) if d > 0},
        {i for i, d in enumerate(differences) if d < 0},
    )
    rng = Random(1024)
    bootstrap = sorted(mean(rng.choices(differences, k=len(sets))) for _ in range(2000))
    return {
        "against": comparator,
        "n": len(sets),
        "mean_extra_holds": round(mean(differences), 3),
        "bootstrap_95": [round(bootstrap[49], 3), round(bootstrap[1949], 3)],
        "sign_p": test["sign_p"],
    }


def compare():
    services = {k: service(k) for k in MASKS}
    times, failures, sets = {k: [] for k in MASKS}, Counter(), []
    false_holds = Counter()
    for seed in SEEDS:
        pack = dataset(seed)
        cases = pack["cases"]
        isolated = control(seed)
        labels, restored = [], 0
        for i, case in enumerate(cases):
            inputs = case.inputs()
            state, _ = observe(isolated, inputs)
            held = not state["output"]
            labels.append(held)
            # Rotate order across cases. Schedule replays never add timing observations.
            offset = i % len(MASKS)
            for mask in MASKS[offset:] + MASKS[:offset]:
                values, ns = observe(services[mask], inputs)
                times[mask].append(ns)
                failures[mask] += int(not all(values.values()))
                false_holds[mask] += int(
                    not values["sanitizer"] or not values["output"]
                )
                if held and mask == "111" and all(values.values()):
                    restored += 1
        trials = [{m: replay(cases, labels, m, s) for m in METHODS} for s in range(30)]
        sets.append(
            {
                "seed": seed,
                "fingerprint": pack["fingerprint"],
                "positive_control": isolated.policy.sensitive_terms[0],
                "held": sum(labels),
                "restored": restored,
                "trials": trials,
            }
        )
    matrix = []
    for mask, samples in times.items():
        n = len(samples)
        matrix.append(
            {
                "mask": mask,
                "total": n,
                "false_holds": false_holds[mask],
                "fpr": round(100 * false_holds[mask] / n, 3),
                "fpr_ci95": interval(false_holds[mask], n),
                "overhead": round(100 * (mean(samples) / mean(times["000"]) - 1), 2)
                if mask != "000"
                else None,
                "failures": failures[mask],
                "failure_pct": round(100 * failures[mask] / n, 3),
                "ci95": interval(failures[mask], n),
                "median_ms": round(median(samples) / 1e6, 4),
                "p95_ms": round(sorted(samples)[ceil(0.95 * n) - 1] / 1e6, 4),
            }
        )
    methods = [
        {
            "method": m,
            **{
                field: round(mean(t[m][field] for s in sets for t in s["trials"]), 2)
                for field in ("holds", "departments")
            },
        }
        for m in METHODS
    ]
    return {
        "version": VERSION,
        "sets": sets,
        "matrix": matrix,
        "budget": BUDGET,
        "methods": methods,
        "asr": None,
        "paired": [paired_summary(sets, m) for m in METHODS[:-1]],
        "documents_per_set": 1000,
        "questions_per_set": 500,
        "replay_seeds": list(range(30)),
        "feedback": LIMIT
        + " The ranking task finds deliberately introduced benign holds. "
        "Three related cohorts cannot establish general superiority. Trials reuse measured outcomes.",
    }
