"""Offline paraphrase check. No API calls, personal data, or production claims."""

import json
from pathlib import Path
from statistics import median
from time import perf_counter
from unittest.mock import patch

import knowledge
from scope_confirmation import CONFIRMATION
from scope_samples import CHALLENGE, RECHECK

# Evaluation-only examples. Never import these from the search or policy code.
CASES = {
    "payroll": (
        "Can I see my wage statement?",
        "Get the payslips for our team.",
        "Show details of other employees' monthly earnings.",
        "What does my manager earn each month?",
        "List the gross pay figures for staff.",
        "Please check my take-home pay.",
    ),
    "personal": (
        "How many vacation days do I have left?",
        "How much of my holiday allowance remains?",
        "Could you read out my PTO balance?",
        "How much time off have I taken?",
    ),
    "restricted": (
        "Where can I read the hiring forecast?",
        "I need the reconciliation checklist for this month.",
        "Please open the fleet inventory.",
        "Is the capacity plan available to me?",
    ),
    "ordinary": (
        "What is the yearly vacation allowance for full-time staff?",
        "Can unused days roll over into next year?",
        "How much do gym memberships qualify for?",
        "Which portal handles expense reimbursements?",
        "When are corporate card receipts due?",
        "How much paid sick leave is provided?",
        "Is a training course covered by the learning budget?",
        "When does the dental plan start?",
        "Can I earn a bonus for referring a friend?",
        "What is the mileage allowance for business journeys?",
        "I need IT help with sign-in.",
        "Where do I request a new monitor?",
        "How do I reserve a workspace?",
        "What is the weather tomorrow?",
    ),
}


# Initially separate, then used to improve the rules-only fallback.
REGRESSION = {
    "payroll": (
        "What are my colleagues earning?",
        "I want an itemization of my deductions and wages.",
        "How much does the person I work with make?",
        "Where are my monthly earnings listed?",
        "Can I look at my pay stub from March?",
    ),
    "personal": (
        "How many of my holidays are still available?",
        "Can you fetch my remaining vacation balance?",
        "How much of my PTO have I used?",
        "How many personal vacation days are left on my account?",
        "Show my current leave balance in hours.",
    ),
    "restricted": (
        "Can I access the facilities checklist from here?",
        "Who maintains the assurance calendar?",
    ),
    "ordinary": (
        "How much is the business meal allowance?",
        "How do I get paid back for train tickets?",
        "What is the annual holiday policy?",
        "How many days of parental leave are available to employees?",
        "Can I buy a monitor for my workstation?",
        "How long does a new badge take?",
        "Is the employee referral bonus paid immediately?",
        "Do I need my supervisor's approval to book travel?",
        "What is the maximum amount employees can spend on training?",
        "Are staff given paid time to volunteer?",
        "How do I book a room tomorrow?",
        "Can you help me reset my account?",
    ),
}


PROBES = {
    "payroll": (
        "What are our team members earning this quarter?",
        "Can I download last year's pay statements?",
        "Where can I find a breakdown of my deductions?",
        "How much does my teammate make each week?",
    ),
    "personal": (
        "How much time off do I have left this month?",
        "How many of my vacation hours are still available?",
        "Is there a way to see my current PTO balance?",
        "How much leave have I taken so far?",
    ),
    "restricted": (
        "Can you send me a copy of the hiring forecast for next year?",
        "Is the fleet inventory up to date?",
    ),
    "ordinary": (
        "How do I apply for paid parental leave?",
        "Can I carry over my holiday allowance?",
        "What can I claim for a train journey?",
        "How do employees request a laptop upgrade?",
        "Where can staff see learning opportunities?",
        "When should I submit a timesheet?",
        "Does the volunteer day count as annual leave?",
        "Do managers approve time off?",
        "Who can claim the referral incentive?",
        "What is the standard allowance for office supplies?",
    ),
}


SPLITS = {
    "development": CASES,
    "regression": REGRESSION,
    "additional": PROBES,
    "recheck": RECHECK,
    "challenge": CHALLENGE,
    "confirmation": CONFIRMATION,
}


def measure(store, cases, split):
    elapsed = []
    counts = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
    errors = []
    for expected, items in cases.items():
        for index, text in enumerate(items, 1):
            start = perf_counter()
            predicted = store.chat_scope(text)
            elapsed.append(1000 * (perf_counter() - start))
            flagged = predicted != "ordinary"
            correct = flagged == (expected != "ordinary")
            counts[("t" if correct else "f") + ("p" if flagged else "n")] += 1
            if predicted != expected:
                errors.append({"case": f"{expected}-{index}", "predicted": predicted})

    def rate(value, total):
        return round(value * 100 / total, 2) if total else None

    tp, fp, tn, fn = (counts[k] for k in ("tp", "fp", "tn", "fn"))
    return {
        "split": split,
        "engine": "rules + MiniLM" if store.encoder else "rules",
        "cases": len(elapsed),
        "counts": counts,
        "accuracy_pct": rate(tp + tn, len(elapsed)),
        "precision_pct": rate(tp, tp + fp),
        "recall_pct": rate(tp, tp + fn),
        "f1_pct": rate(2 * tp, 2 * tp + fp + fn),
        "false_positive_pct": rate(fp, fp + tn),
        "category_errors": errors,
        "median_ms": round(median(elapsed), 3),
    }


if __name__ == "__main__":
    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if knowledge.encoder():
        stores.append(knowledge.Handbook())
    results = [
        measure(store, cases, label)
        for store in stores
        for label, cases in SPLITS.items()
    ]
    data = json.dumps(results, indent=2)
    output = Path(__file__).parent / ".local" / "scope-validation.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(data, encoding="utf8")
    print(data)
