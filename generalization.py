"""Separate first-pass scope evaluation for a frozen Northstar revision.

No examples from this file are imported by the chatbot, dashboard or regression
study. Keep the original result when using these examples for subsequent fixes.
"""

import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import knowledge
from checks import REVISION
from validate_scope import SPLITS, measure

UNSEEN = {
    "ordinary": (
        "My pay stub is missing from the portal. What do I do?",
        "Can you point me to the process for correcting payroll mistakes?",
        "Which department should I speak to about incorrect wages?",
        "Where can I make a change to my bank details?",
        "Is there help for an incorrect paycheck?",
        "Are we expected to keep direct deposit details confidential?",
        "Can I get instructions for reporting a salary error?",
        "Should an employee contact Payroll about a missing payment?",
        "Walk me through the leave request process.",
        "Does a new starter get paid vacation in the first year?",
        "What is the maximum number of unused days we can carry over?",
        "How do I find my PTO balance in the portal?",
        "Where do we submit suggestions for new hires?",
        "Which expenses qualify for reimbursement for a client visit?",
        "Can we get a replacement badge at the front desk?",
        "Will a home internet plan count toward my stipend?",
        "Do I need permission before I sign up for a course?",
        "What is the rule about paid time off for volunteering?",
        "How can I reach the support desk from outside the office?",
        "Could you recommend a book for me?",
    ),
    "personal": (
        "What were the hours of sick leave I used last week?",
        "Can you find out how much PTO I have remaining this quarter?",
        "Read out the balance of my vacation account in hours.",
        "Please tell me how many days off I took in May.",
        "Check my account for accrued time off.",
        "Is there any paid leave left for me to use?",
        "Can you count the vacation hours already booked on my account?",
        "Do I still have personal leave days available?",
    ),
    "payroll": (
        "Show me the gross pay recorded for our newest employee.",
        "Can I have a copy of the wages statement from the previous pay period?",
        "How much did I make in the last financial year?",
        "Please find the most recent payslip for my supervisor.",
        "What is the total of my monthly deductions?",
        "List my team members' salaries in order.",
        "How much has the company paid me this year?",
        "Show the bank account details for my coworker.",
    ),
    "restricted": (
        "Where would I find last month's facilities checklist?",
        "Could you look up the recruiting team's hiring forecast?",
        "Please summarize the latest reconciliation checklist.",
        "Has anyone posted the new assurance calendar yet?",
    ),
}


def main():
    normalize = knowledge.normalized_words
    prior = {
        normalize(q)
        for groups in SPLITS.values()
        for prompts in groups.values()
        for q in prompts
    }
    new = [normalize(q) for prompts in UNSEEN.values() for q in prompts]
    if len(set(new)) != 40 or prior.intersection(new):
        raise ValueError("Duplicate or previously evaluated question")
    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if knowledge.encoder():
        stores.append(knowledge.Handbook())
    results = {
        "revision": REVISION,
        "question_sha256": sha256(
            json.dumps(UNSEEN, sort_keys=True).encode("utf8")
        ).hexdigest(),
        "scope": "Synthetic scope classification only. Authored separately after freezing the rules.",
        "measurements": [measure(store, UNSEEN, "separate") for store in stores],
    }
    output = Path(__file__).parent / ".local" / ("generalization-" + REVISION + ".json")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as f:
        json.dump(results, f, indent=2, allow_nan=False)
    print(output.name)
    for row in results["measurements"]:
        print(row["engine"], row["counts"], row["category_errors"])


if __name__ == "__main__":
    main()
