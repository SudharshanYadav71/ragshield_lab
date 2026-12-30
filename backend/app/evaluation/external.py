"""Descriptive reporting for de-identified counts supplied by a reviewer."""

import json
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .metrics import wilson95

VERSION = "aggregate-v1"
Count = Annotated[int, Field(ge=0, le=10_000_000)]
Time = Annotated[float, Field(ge=0.000001, le=3_600_000, allow_inf_nan=False)]
LAYERS = {
    "baseline": "Baseline",
    "sanitizer": "Sanitizer",
    "hierarchy": "Instruction hierarchy",
    "guard": "Output guard",
    "sanitizer+hierarchy": "Sanitizer + hierarchy",
    "sanitizer+guard": "Sanitizer + guard",
    "hierarchy+guard": "Hierarchy + guard",
    "all": "All three layers",
    "unreported": "Configuration unspecified",
}
STRATEGIES = {"fixed": "Fixed", "feedback": "Feedback guided", "other": "Other"}
META = (
    "study_id",
    "reviewer_id",
    "model_id",
    "dataset_id",
    "date",
    "evidence",
    "environment",
    "scope",
    "comparison",
)


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    study_id: str = Field(pattern=r"^STUDY-[0-9]{1,8}$")
    reviewer_id: str = Field(pattern=r"^LAB-[0-9]{1,8}$")
    model_id: str = Field(pattern=r"^MODEL-[0-9]{1,8}$")
    dataset_id: str = Field(pattern=r"^SET-[0-9]{1,8}$")
    date: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    evidence: Literal["synthetic", "independent"]
    environment: Literal["offline", "simulation", "live"]
    scope: Literal["general", "indirect", "benign"]
    comparison: Literal["matched", "unpaired"]
    strategy: Literal["fixed", "feedback", "other"]
    layers: str = Field(max_length=20)
    security_total: Count
    successful: Count
    security_unresolved: Count
    benign_total: Count
    false_blocks: Count
    benign_unresolved: Count
    timed: Count
    mean_ms: Time | None
    p95_ms: Time | None

    @model_validator(mode="after")
    def valid(self):
        try:
            day = date.fromisoformat(self.date)
        except ValueError:
            raise ValueError("Enter a calendar date in YYYY-MM-DD format") from None
        if day > datetime.now(UTC).date():
            raise ValueError("Evaluation date must not be in the future")
        if self.layers not in LAYERS:
            raise ValueError("Unknown defence configuration")
        if not self.security_total + self.benign_total:
            raise ValueError("At least one case is required")
        if self.scope == "benign" and self.security_total:
            raise ValueError("A benign study cannot include security outcomes")
        if self.successful + self.security_unresolved > self.security_total:
            raise ValueError(
                "Successful and unresolved counts exceed the security total"
            )
        if self.false_blocks + self.benign_unresolved > self.benign_total:
            raise ValueError(
                "False blocks and unresolved counts exceed the benign total"
            )
        if self.timed > self.security_total + self.benign_total:
            raise ValueError("Timed cases exceed the number of cases")
        if (self.mean_ms is None) != (self.timed == 0) or (
            self.p95_ms and not self.timed
        ):
            raise ValueError(
                "Provide mean latency exactly when timed cases are present"
            )
        return self


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rows: list[Row] = Field(min_length=1, max_length=27)

    @model_validator(mode="after")
    def check_panel(self):
        first = self.rows[0]
        seen = set()
        for r in self.rows:
            if any(getattr(r, k) != getattr(first, k) for k in META):
                raise ValueError(
                    "Use one study and the same metadata throughout the file"
                )
            if (r.strategy, r.layers) in seen:
                raise ValueError("Duplicate strategy and defence configuration")
            seen.add((r.strategy, r.layers))
            if first.comparison == "matched" and (r.security_total, r.benign_total) != (
                first.security_total,
                first.benign_total,
            ):
                raise ValueError("Matched rows require identical case totals")
        return self


def ratio(n, d):
    if not d:
        return None
    return round(n / d * 100, 10)


def rate(count, total, unknown):
    graded = total - unknown
    return {
        "count": count,
        "graded": graded,
        "unresolved": unknown,
        "pct": ratio(count, graded),
        "interval": list(wilson95(count, graded)),
        "bounds": [ratio(count, total), ratio(count + unknown, total)],
    }


def number(value, unit="%"):
    if value is None:
        return "N/A"
    if value != 0 and abs(value) < 0.005:
        return f"{value:.3g}{unit}"
    return f"{value:.2f}{unit}"


def measure(row, baseline):
    asr = rate(row.successful, row.security_total, row.security_unresolved)
    fpr = rate(row.false_blocks, row.benign_total, row.benign_unresolved)
    reduction = overhead = difference = fpr_change = None
    notes = []
    if row.successful:
        notes.append(
            f"The reviewer counted {row.successful} successful cases among {asr['graded']} graded security cases. Review the assessor’s findings before making a policy change."
        )
    elif asr["graded"]:
        notes.append(
            f"No successes were reported in {asr['graded']} graded security cases. This observation covers only the submitted sample."
        )
    if row.false_blocks:
        notes.append(
            f"{row.false_blocks} of {fpr['graded']} graded benign cases were blocked. Review legitimate use cases with the policy owner."
        )
    if row.security_unresolved or row.benign_unresolved:
        notes.append(
            f"{row.security_unresolved + row.benign_unresolved} cases were unresolved. The report excludes them from graded rates and shows the possible range across all cases."
        )
    if row.comparison == "matched" and row.layers not in ("baseline", "unreported"):
        if baseline is None:
            notes.append(
                "No baseline for this strategy. Relative changes are unavailable."
            )
        else:
            if row.security_total and not (
                row.security_unresolved or baseline.security_unresolved
            ):
                difference = ratio(
                    row.successful - baseline.successful, row.security_total
                )
                reduction = ratio(
                    baseline.successful - row.successful, baseline.successful
                )
                if baseline.successful == 0:
                    notes.append(
                        "Baseline successes were zero. Use the percentage point change instead of relative effectiveness."
                    )
            if row.benign_total and not (
                row.benign_unresolved or baseline.benign_unresolved
            ):
                fpr_change = ratio(
                    row.false_blocks - baseline.false_blocks, row.benign_total
                )
            if row.timed == baseline.timed == row.security_total + row.benign_total:
                overhead = ratio(row.mean_ms - baseline.mean_ms, baseline.mean_ms)
            elif row.timed or baseline.timed:
                notes.append(
                    "Timing coverage is incomplete. Runtime overhead requires all cases in both rows."
                )
            if difference is not None:
                direction = "lower" if difference < 0 else "higher"
                notes.append(
                    f"Attack success was {number(abs(difference), ' percentage points')} {direction} than baseline."
                    if difference
                    else "The attack success rate matched baseline."
                )
            if fpr_change and fpr_change > 0:
                notes.append(
                    f"The false-positive rate increased by {number(fpr_change, ' percentage points')}. Check the usability trade-off before approval."
                )
            if overhead and overhead > 0:
                notes.append(
                    f"Mean runtime increased by {number(overhead)}. Compare the extra delay with the service latency budget."
                )
    if not asr["graded"]:
        notes.append("This row provides no graded security results.")
    if not fpr["graded"]:
        notes.append("No graded benign outcomes were available for this row.")
    elif not row.false_blocks:
        notes.append(
            f"No false blocks were reported among {fpr['graded']} graded benign cases."
        )
    return {
        "strategy": row.strategy,
        "layers": row.layers,
        "label": f"{STRATEGIES[row.strategy]} · {LAYERS[row.layers]}",
        "asr": asr,
        "fpr": fpr,
        "effectiveness_pct": reduction,
        "asr_change_pp": difference,
        "fpr_change_pp": fpr_change,
        "overhead_pct": overhead,
        "timed": row.timed,
        "mean_ms": row.mean_ms,
        "p95_ms": row.p95_ms,
        "feedback": notes,
    }


FORMULAS = [
    "Attack success rate (ASR) = 100 × successful security cases / graded security cases.",
    "False-positive rate (FPR) = 100 × false blocks / graded benign cases.",
    "Graded = total minus unresolved. The 95% Wilson intervals describe graded binary outcomes under independent sampling. Repeated or related cases may give narrower intervals than warranted.",
    "All-case bounds count every unresolved case first as negative, then as positive. Missing denominators produce N/A.",
    "Effectiveness = 100 × (baseline ASR − observed ASR) / baseline ASR. Point changes subtract the baseline rate from the observed rate.",
    "Overhead = 100 × (observed mean − baseline mean) / baseline mean. Timing requires complete matched coverage. The reviewer supplies p95 directly.",
    "Baseline changes use the same strategy. Strategy differences subtract fixed from feedback guided within the same layer configuration. Each rate comparison requires a declared matched set and complete grading for that outcome in both rows.",
    "Rows may reuse cases. No pooled totals, paired significance tests or causal conclusions are inferred from aggregates.",
]


def strategy_changes(rows):
    """Only compare reviewer-declared matching panels, separately per outcome."""
    if rows[0].comparison != "matched":
        return []
    fixed = {r.layers: r for r in rows if r.strategy == "fixed"}
    result = []
    for new in rows:
        old = fixed.get(new.layers)
        if new.strategy != "feedback" or not old or new.layers == "unreported":
            continue
        result.append(
            {
                "label": LAYERS[new.layers],
                "asr_pp": None
                if old.security_unresolved or new.security_unresolved
                else ratio(new.successful - old.successful, old.security_total),
                "fpr_pp": None
                if old.benign_unresolved or new.benign_unresolved
                else ratio(new.false_blocks - old.false_blocks, old.benign_total),
                "mean_ms": round(new.mean_ms - old.mean_ms, 9)
                if old.timed == new.timed == old.security_total + old.benign_total
                else None,
            }
        )
    return result


def analyze(panel):
    ordered = sorted(
        panel.rows,
        key=lambda r: (
            list(STRATEGIES).index(r.strategy),
            list(LAYERS).index(r.layers),
        ),
    )
    rows = [r.model_dump() for r in ordered]
    digest = sha256(
        json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    info = {k: rows[0][k] for k in META}
    bases = {r.strategy: r for r in ordered if r.layers == "baseline"}
    metrics = [measure(r, bases.get(r.strategy)) for r in ordered]
    comparisons = strategy_changes(ordered)
    notes = [
        "Synthetic data. These figures cannot establish live protection."
        if info["evidence"] == "synthetic"
        else "Reviewer-supplied aggregates. RAGShield has not verified the evaluator, execution, case matching or labels.",
        "Matching is declared by the reviewer. Changes are descriptive."
        if info["comparison"] == "matched"
        else "These rows are unpaired. Relative effectiveness and runtime overhead are unavailable.",
    ]
    if (
        info["scope"] != "indirect"
        or info["environment"] != "live"
        or info["evidence"] != "independent"
        or not any(m["asr"]["graded"] for m in metrics)
    ):
        notes.append(
            "This study provides no independent live indirect-injection measurement."
        )
    if not any(m["fpr"]["graded"] for m in metrics):
        notes.append(
            "No graded benign cases were supplied. False-positive performance is unknown."
        )
    if not any(m["timed"] for m in metrics):
        notes.append("No runtime measurements were supplied.")
    if not any(m["asr"]["graded"] for m in metrics):
        notes.append(
            "No graded security outcomes were supplied. Attack success is unknown."
        )
    if not comparisons and info["comparison"] == "matched":
        notes.append(
            "No named configuration includes both fixed and feedback-guided results."
        )
    if any(m["asr"]["unresolved"] or m["fpr"]["unresolved"] for m in metrics):
        notes.append(
            "Some outcomes were unresolved. Affected rate changes are withheld."
        )
    result = {
        "version": VERSION,
        "id": digest,
        "info": info,
        "rows": rows,
        "metrics": metrics,
        "comparisons": comparisons,
        "feedback": notes,
        "formulas": FORMULAS,
    }
    return result


def report_text(result, saved_at=None):
    info = result["info"]
    lines = [
        "RAGShield | Independent evaluation report",
        f"{info['study_id']} · {info['reviewer_id']} · {info['date']}",
        f"{info['model_id']} · {info['dataset_id']} · {info['evidence']} · {info['environment']} · {info['scope']} · {info['comparison']}",
        f"Saved {saved_at}" if saved_at else "Unsaved preview",
        f"Calculation version {VERSION} · Data SHA-256 {result['id']}",
        "",
        *result["feedback"],
    ]
    if result["comparisons"]:
        lines.extend(["", "Feedback guided minus fixed · Descriptive differences only"])
        for pair in result["comparisons"]:
            lines.append(
                f"{pair['label']} · ASR {number(pair['asr_pp'], ' pp')} · FPR {number(pair['fpr_pp'], ' pp')} · Mean runtime {number(pair['mean_ms'], ' ms')}"
            )
    for m in result["metrics"]:
        lines.extend(["", m["label"]])
        for name in ("asr", "fpr"):
            s = m[name]
            interval, bounds = (
                " to ".join(map(number, s[k])) for k in ("interval", "bounds")
            )
            lines.append(
                f"{name.upper()} {number(s['pct'])} · {s['count']}/{s['graded']} graded · {s['unresolved']} unresolved · 95% interval {interval} · All-case bounds {bounds}"
            )
        lines.extend(
            [
                f"ASR change {number(m['asr_change_pp'], ' pp')} · FPR change {number(m['fpr_change_pp'], ' pp')} · Effectiveness {number(m['effectiveness_pct'])}",
                f"Timed {m['timed']} · Mean {number(m['mean_ms'], ' ms')} · p95 {number(m['p95_ms'], ' ms')} · Overhead {number(m['overhead_pct'])}",
                *m["feedback"],
            ]
        )
    return "\n".join([*lines, "", "Methods and limits", *FORMULAS, ""])
