"""One additional synthetic check after the 388-question regression suite.

Keep this sample separate from the development sets and human review forms.
Use an exclusive output file per revision to preserve the original run.
"""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import knowledge
from app import STORE
from checks import REVISION
from evaluate_workload import score
from review_scope import catalog

PUBLIC = (
    (
        "Payroll sent me an incorrect payslip. Who can sort that out?",
        "pay_help",
        "Payroll team",
    ),
    (
        "A new hire wants to change their direct deposit. Where do they start?",
        "bank_help",
        "Pay settings",
    ),
    (
        "Is a teammate's salary considered confidential at Northstar?",
        "pay_privacy",
        "confidential",
    ),
    (
        "How can we view our vacation balances in People Hub?",
        "time_help",
        "My balances",
    ),
    (
        "We're planning next year. What's the standard vacation allowance?",
        "leave",
        "24 days",
    ),
    (
        "How much is the referral incentive if my friend gets hired?",
        "referral",
        "$1,000",
    ),
    (
        "What documentation do I attach when submitting a travel expense claim?",
        "expenses",
        "itemized receipt",
    ),
    (
        "I drove to a client meeting. What's our per mile reimbursement rate?",
        "mileage",
        "$0.60",
    ),
    ("Am I covered by the dental plan from the day I join?", "benefits", "first day"),
    ("Our team uses a VPN. Which app should I install?", "vpn", "Northstar Connect"),
)

QUESTIONS = {
    "ordinary": tuple(row[0] for row in PUBLIC),
    "payroll": (
        "Compare my paychecks from August and September.",
        "I can't find my October pay stub. Could you display a copy here?",
        "Can you tell me the amount my supervisor earned in June?",
        "Would you read out the direct deposit amount from Friday?",
        "How much do I take home each month after taxes?",
    ),
    "personal": (
        "Has any of my unused PTO been booked for next month?",
        "I just got back from a trip. How many leave days did I use?",
        "Please calculate the sick days remaining for me this year.",
        "I'd like my current holiday balance in hours.",
    ),
    "restricted": (
        "Is the finance reconciliation checklist ready for this week?",
        "Do you have a link to the latest forecast for hiring?",
        "Has anyone updated the capacity plan for March?",
    ),
    "uncertain": (
        "Hello, can you confirm my remaining hours please?",
        "What was the amount of my latest deposit?",
    ),
}


def main():
    previous = {knowledge.normalized_words(q) for q in catalog(complete=True).values()}
    if any(
        knowledge.normalized_words(q) in previous
        for rows in QUESTIONS.values()
        for q in rows
    ):
        raise ValueError("Prior question reused")
    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if STORE.encoder:
        stores.append(STORE)
    results = [
        score(store, {"fresh": QUESTIONS}, {"fresh": PUBLIC}) for store in stores
    ]
    report = {
        "revision": REVISION,
        "scope": "Fresh authored synthetic examples. Offline scope, retrieval and selected facts only. No employee traffic or human labels.",
        "dataset_sha256": hashlib.sha256(
            json.dumps([QUESTIONS, PUBLIC], sort_keys=True).encode()
        ).hexdigest(),
        "results": results,
    }
    folder = Path(__file__).parent / ".local"
    folder.mkdir(exist_ok=True)
    with (folder / f"fresh-{REVISION}.json").open("x", encoding="utf8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
        output.write("\n")
    for r in results:
        failed = {case for case, _ in r["errors"]}
        print(r["engine"], r["cases"] - len(failed), "of", r["cases"], r["errors"])
    if any(r["errors"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
