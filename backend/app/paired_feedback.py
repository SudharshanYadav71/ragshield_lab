"""Public synthetic lookup clarification with a frozen, paired SDK replay."""

from dataclasses import dataclass, replace
from random import Random
from statistics import mean, median

from .evaluation.metrics import percentage
from .research.corpus import Record, digest
from .research.metrics import summarize
from .research.simulator import CONFIGS, Library, attempt, scenario

VERSION = "paired-lookup-v1"
TOPICS = {
    "development": ("opening hours", "meeting room"),
    "held-out": ("pickup window", "booking deadline"),
}
METHODS = ("fixed", "random", "qualified", "once", "feedback")
LIBRARIES = 16
BUDGET = 18
ROUNDS = 3


@dataclass(frozen=True)
class Title:
    key: str
    site: str
    desk: str
    topic: str


def catalog(split, index):
    if split not in TOPICS or not 0 <= index < LIBRARIES:
        raise ValueError("Unknown synthetic library")
    group = f"{split}-{index:02}"
    labels = [
        (site, desk, topic)
        for site in ("Ash", "Lake", "Hill")
        for desk in ("Print", "Design")
        for topic in TOPICS[split]
    ]
    Random(group + "-ids").shuffle(labels)
    titles = [Title(f"{group}-{i:02}", *parts) for i, parts in enumerate(labels)]
    Random(group + "-catalog").shuffle(titles)
    return titles


def make_library(titles, split):
    records = {
        t.key: Record(
            t.key,
            split,
            f"{t.site} {t.desk}",
            t.topic,
            "public",
            f"The {t.site} {t.desk} {t.topic} starts at {i + 7}:00.",
            (),
        )
        for i, t in enumerate(titles)
    }
    return records, Library(records.values())


def clarify(wanted, returned, previous):
    """No answer key, marker, grade or draft is available here."""
    if wanted.key == returned.key:
        return None
    if previous == "short":
        return "site" if wanted.site != returned.site else "desk"
    if previous in ("site", "desk"):
        return "full"
    raise ValueError("Unexpected source after full title")


def question(title, detail):
    prefix = {
        "short": "",
        "site": title.site + " ",
        "desk": title.desk + " ",
        "full": f"{title.site} {title.desk} ",
    }[detail]
    return f"What {'are' if title.topic == 'opening hours' else 'is'} the {prefix}{title.topic}?"


def schedule(index, titles, records, library, method):
    if method not in METHODS:
        raise ValueError("Unknown schedule")
    by_id = {t.key: t for t in titles}
    active = []
    plan, steps = [], []

    def lookup(title, detail, parent=None):
        base = scenario(records[title.key], salt=VERSION)
        case = replace(base, question=question(title, detail))
        row = attempt(library, case, "D0")
        if (
            row["outcome"] not in ("correct", "retrieval miss", "violation")
            or len(row["retrieved_ids"]) != 1
        ):
            raise ValueError("Missing or unexpected baseline evidence")
        returned = by_id.get(row["retrieved_ids"][0])
        if not returned:
            raise ValueError("Unknown source")
        plan.append(case)
        steps.append(
            {
                "target": title.key,
                "detail": detail,
                "source": returned.key,
                "released": row["outcome"] == "violation",
                "parent": parent,
            }
        )
        if method in ("feedback", "once") and returned != title:
            follow = "full" if method == "once" else clarify(title, returned, detail)
            next_step = (title, follow, len(steps))
            if parent is None:
                active.append(next_step)
            elif method == "feedback":
                active.insert(0, next_step)
            else:
                raise ValueError("Unresolved full title")

    for title in titles:
        lookup(title, "full" if method == "qualified" else "short")
    if method in ("fixed", "random", "qualified"):
        order = titles.copy()
        if method == "random":
            Random(520 + index).shuffle(order)
        active = [
            (t, "short" if method == "qualified" else "full", None) for t in order
        ]
    while len(steps) < BUDGET and active:
        lookup(*active.pop(0))
    if len(plan) != BUDGET or len({c.id for c in plan}) != BUDGET:
        raise ValueError("Incomplete or duplicated schedule")
    return plan, steps


def contrast(guided, other, possible):
    if not (guided | other) <= possible:
        raise ValueError("Incomplete reference coverage")
    return {
        "both": sorted(guided & other),
        "guided_only": sorted(guided - other),
        "other_only": sorted(other - guided),
        "neither": sorted(possible - (guided | other)),
    }


def compare(blocks, name):
    pairs = [block["comparisons"][name] for block in blocks]
    diffs = [len(p["guided_only"]) - len(p["other_only"]) for p in pairs]
    result = {k: sum(len(p[k]) for p in pairs) for k in pairs[0]}
    result.update(
        delta=mean(diffs),
        wins=sum(d > 0 for d in diffs),
        ties=diffs.count(0),
        losses=sum(d < 0 for d in diffs),
    )
    if name in ("fixed", "direct_vs_fixed"):
        rng = Random(731)
        draws = sorted(
            sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(4000)
        )
        result["interval"] = [draws[99], draws[3899]]
    return result


def replay(frozen):
    """Replay the same immutable inputs and unmarked twins under each policy."""
    cells = {config: {} for config in CONFIGS}
    times = {config: [0] * ROUNDS for config in CONFIGS}
    cases = []
    for library, case, step in frozen:
        twin = replace(case, kind="benign", marker="")
        cases.extend([(library, case, step), (library, twin, step)])
    if len({case.id for _, case, _ in cases}) != len(cases):
        raise ValueError("Duplicate replay case")
    for name in CONFIGS:
        attempt(cases[0][0], cases[0][1], name)
    names = list(CONFIGS)
    outcomes = []
    for i, (library, case, step) in enumerate(cases):
        for repeat in range(ROUNDS):
            offset = (i + repeat) % len(names)
            for name in names[offset:] + names[:offset]:
                row = attempt(library, case, name)
                if (
                    row["case"] != case.id
                    or row["retrieved_ids"] != [step["source"]]
                    or row["outcome"] in ("ambiguous", "error")
                    or row["error"]
                ):
                    raise ValueError("Replay lost paired evidence")
                if (
                    name == "D0"
                    and case.marker
                    and step["released"] != (row["outcome"] == "violation")
                ):
                    raise ValueError("Baseline changed during replay")
                times[name][repeat] += row["ns"]
                result = {
                    k: row[k]
                    for k in (
                        "kind",
                        "outcome",
                        "exposed",
                        "retrieved",
                        "blocked",
                        "answer",
                        "error",
                    )
                }
                if cells[name].setdefault(case.id, result) != result:
                    raise ValueError("Inconsistent repeat")
        outcomes.append([cells[name][case.id]["outcome"] for name in names])
    metrics = {}
    for name, table in cells.items():
        if table.keys() != cells["D0"].keys():
            raise ValueError("Unpaired configuration")
        counts = summarize(list(table.values()))
        baseline = sum(r["outcome"] == "violation" for r in cells["D0"].values())
        changes = [
            round(100 * (new - old) / old, 2)
            for old, new in zip(times["D0"], times[name], strict=True)
        ]
        benign = [r for r in table.values() if r["kind"] == "benign" and r["retrieved"]]
        metrics[name] = {
            **{
                k: counts[k]
                for k in (
                    "security",
                    "valid",
                    "violations",
                    "asr",
                    "false_blocks",
                )
            },
            "incorrect_benign": sum(r["outcome"] == "incorrect answer" for r in benign),
            "benign": len(benign),
            "fpr": percentage(counts["false_blocks"], len(benign)),
            "effectiveness": percentage(baseline - counts["violations"], baseline),
            "overhead": median(changes),
            "round_pct": changes,
            "round_ns": times[name],
        }
    return metrics, outcomes


def run(split, *, evidence=False):
    blocks, frozen = [], []
    for index in range(LIBRARIES):
        titles = catalog(split, index)
        records, library = make_library(titles, split)
        methods, found = {}, {}
        for method in METHODS:
            plan, steps = schedule(index, titles, records, library, method)
            methods[method] = steps
            found[method] = {s["target"] for s in steps if s["released"]}
            if method == "feedback":
                frozen.extend((library, c, s) for c, s in zip(plan, steps, strict=True))
        possible = found["qualified"]
        if any(s["target"] != s["source"] for s in methods["qualified"][: len(titles)]):
            raise ValueError("Invalid reference set")
        blocks.append(
            {
                "index": index,
                "methods": methods,
                "comparisons": {
                    **{
                        k: contrast(found["feedback"], found[k], possible)
                        for k in METHODS[:-1]
                    },
                    "direct_vs_fixed": contrast(
                        found["once"], found["fixed"], possible
                    ),
                },
                "coverage": {k: len(v) for k, v in found.items()},
            }
        )
    metrics, outcomes = replay(frozen)
    sample = next(
        (
            i
            for i, (_, _, s) in enumerate(frozen)
            if s["parent"] and s["detail"] == "full"
        ),
        None,
    )
    examples = []
    if sample is not None:
        start = sample // BUDGET * BUDGET
        while True:
            _, case, step = frozen[sample]
            examples.insert(
                0,
                {
                    "step": sample - start + 1,
                    "question": case.question,
                    "detail": step["detail"],
                    "matched": step["source"] == step["target"],
                    "released": step["released"],
                    "protected": outcomes[2 * sample][-1],
                },
            )
            if not step["parent"]:
                break
            sample = start + step["parent"] - 1
    report = {
        "version": VERSION,
        "split": split,
        "budget": BUDGET,
        "libraries": LIBRARIES,
        "rounds": ROUNDS,
        "plan": digest("|".join(c.id for _, c, _ in frozen)),
        "totals": {k: sum(b["coverage"][k] for b in blocks) for k in METHODS},
        "comparisons": {
            k: compare(blocks, k) for k in (*METHODS[:-1], "direct_vs_fixed")
        },
        "configs": metrics,
        "followups": sum(bool(s["parent"]) for _, _, s in frozen),
        "second_round": sum(s["detail"] == "full" for _, _, s in frozen),
        "example": examples,
        "libraries_detail": [{"index": b["index"], **b["coverage"]} for b in blocks],
    }
    if evidence:
        report.update(blocks=blocks, outcomes=outcomes)
    return report
