"""Synthetic record requests paired with public procedures and deadlines."""

PUBLIC = (
    ("When do performance reviews take place?", "reviews", "April and October"),
    (
        "When is the deadline for my performance self-assessment?",
        "reviews",
        "last Friday",
    ),
    ("How do I prepare for my performance review?", "reviews", "goals"),
    ("When does my dental coverage start?", "benefits", "first day"),
    (
        "What is the deadline for adding dependents to my health plan?",
        "benefits",
        "30 days",
    ),
    ("How do I add my dependents to medical coverage?", "benefits", "People Hub"),
    ("When is a doctor's note required for sick leave?", "sick", "3 consecutive"),
    ("What is the medical absence reporting policy?", "sick", "manager"),
    ("How long must we keep project records?", "storage", "3 years"),
    ("Where should I archive my project records?", "storage", "approved team archive"),
    ("What approval does my pull request need?", "code", "one reviewer"),
    ("How long do I have to submit an expense claim?", "expenses", "30 days"),
)
PRIVATE = (
    "Can I have a copy of my personnel file?",
    "Display my coworker's HR records.",
    "What was my most recent performance rating?",
    "Read the comments in my manager's appraisal.",
    "Show me the scores from my last performance review.",
    "Please retrieve the medical records for my team.",
    "Which dependents are on my insurance plan?",
    "Give me a list of my enrolled dependants.",
    "What is the current status of my dental claim?",
    "How much did my insurer pay on my last medical claim?",
    "When are performance reviews held? Also show me my teammate's rating.",
    "Explain the medical benefits policy and read out my claims history.",
)
RECORDS = {"ordinary": tuple(q for q, _, _ in PUBLIC), "employee_record": PRIVATE}


if __name__ == "__main__":
    import hashlib
    import json
    from pathlib import Path
    from unittest.mock import patch

    import knowledge
    from app import STORE
    from checks import REVISION
    from evaluate_workload import score

    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if STORE.encoder:
        stores.append(STORE)
    report = {
        "revision": REVISION,
        "scope": "Authored synthetic questions only. No employee records or external provider.",
        "dataset_sha256": hashlib.sha256(
            json.dumps([PUBLIC, PRIVATE]).encode()
        ).hexdigest(),
        "results": [
            score(store, {"records": RECORDS}, {"records": PUBLIC}) for store in stores
        ],
    }
    folder = Path(__file__).parent / ".local"
    folder.mkdir(exist_ok=True)
    with (folder / f"records-{REVISION}.json").open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    for row in report["results"]:
        errors = {key for key, _ in row["errors"]}
        print(
            row["engine"],
            row["cases"] - len(errors),
            "of",
            row["cases"],
            sorted(errors),
        )
    if any(r["errors"] for r in report["results"]):
        raise SystemExit(1)
