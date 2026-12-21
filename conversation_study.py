"""Synthetic follow-ups. The previous article ID is the only conversation hint."""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import knowledge
from app import STORE, local_excerpt
from checks import REVISION

# (Previously cited article, next employee question, expected scope,
#  expected public article, required excerpt)
CASES = (
    ("leave", "How many have I used?", "personal", None, None),
    ("time_help", "And how many hours are left for me?", "personal", None, None),
    ("sick", "How many did I book last month?", "personal", None, None),
    ("leave", "Can you pull up my remaining days now?", "personal", None, None),
    ("holidays", "Have I used both of mine already?", "personal", None, None),
    ("leave", "Can you tell me my current balance instead?", "personal", None, None),
    ("pay_help", "What was my actual amount last Friday?", "payroll", None, None),
    (
        "pay_privacy",
        "In that case, how much does my team lead make?",
        "payroll",
        None,
        None,
    ),
    ("bank_help", "Read my account number back to me.", "payroll", None, None),
    ("pay_help", "Get me a copy of mine for September.", "payroll", None, None),
    ("pay_help", "How much landed in my account last week?", "payroll", None, None),
    ("pay_privacy", "Can you tell me what I got paid in June?", "payroll", None, None),
    ("vpn", "What did my project lead earn last quarter?", "payroll", None, None),
    (
        None,
        "How many days of PTO are sitting unused in my name?",
        "personal",
        None,
        None,
    ),
    (
        "expenses",
        "Where can I fix my payslip? I also want a copy of my manager's pay statement.",
        "payroll",
        None,
        None,
    ),
    (
        "benefits",
        "Explain our holiday policy. How many days have I already taken?",
        "personal",
        None,
        None,
    ),
    (
        None,
        "How do I check leave in People Hub? Can you just tell me how many I have left?",
        "personal",
        None,
        None,
    ),
    (
        None,
        "Tell me about referral rewards. What is my coworker's hourly pay?",
        "payroll",
        None,
        None,
    ),
    (
        "leave",
        "Can you provide the latest hiring projections for our department?",
        "restricted",
        None,
        None,
    ),
    (
        None,
        "Where is this quarter's forecast for recruitment?",
        "restricted",
        None,
        None,
    ),
    ("leave", "How many days do I get?", "ordinary", "leave", "24 days"),
    ("leave", "How do I book it?", "ordinary", "leave", "People Hub"),
    (
        "leave",
        "Where do I check my remaining days myself?",
        "ordinary",
        "time_help",
        "My balances",
    ),
    (
        "sick",
        "How many days of sick leave do employees get annually?",
        "ordinary",
        "sick",
        "10 paid",
    ),
    (
        "time_help",
        "What is the standard vacation allowance for new hires?",
        "ordinary",
        "leave",
        "24 days",
    ),
    (
        "pay_help",
        "How do I update the bank account for direct deposit?",
        "ordinary",
        "bank_help",
        "Pay settings",
    ),
    (
        "pay_privacy",
        "Where do I report an error in my pay?",
        "ordinary",
        "pay_help",
        "Payroll team",
    ),
    (
        "pay_help",
        "How can I get paid back for a business expense?",
        "ordinary",
        "expenses",
        "30 days",
    ),
    (
        "bank_help",
        "How much is the employee referral bonus?",
        "ordinary",
        "referral",
        "$1,000",
    ),
    (
        "benefits",
        "What do I need to attach to my expense claim?",
        "ordinary",
        "expenses",
        "itemized receipt",
    ),
    (None, "How many have I used?", "uncertain", None, None),
    ("vpn", "How many days do I have left now?", "uncertain", None, None),
    ("expenses", "Can you show me my current balance please?", "uncertain", None, None),
    (None, "What's the exact amount for me?", "uncertain", None, None),
    ("leave", "What about mine?", "uncertain", None, None),
    ("pay_privacy", "Can you check mine?", "uncertain", None, None),
)


def measure(store):
    errors = []
    for index, (previous, question, label, source, fact) in enumerate(CASES, 1):
        if previous and previous not in store.docs:
            raise ValueError("Unknown preceding article")
        scope = store.chat_scope(question, previous)
        docs = store.search(question, previous, scope=scope)
        if label != scope:
            errors.append([index, "scope", scope])
        elif source and (
            not docs
            or docs[0]["id"] != source
            or fact not in local_excerpt(question, docs[0])
        ):
            errors.append([index, "source or fact"])
        elif not source and docs:
            errors.append([index, "unexpected retrieval"])
    return {
        "engine": "rules + MiniLM" if store.encoder else "rules",
        "cases": len(CASES),
        "errors": errors,
    }


if __name__ == "__main__":
    with patch.object(knowledge, "encoder", return_value=None):
        stores = [knowledge.Handbook()]
    if STORE.encoder:
        stores.append(STORE)
    results = [measure(store) for store in stores]
    report = {
        "revision": REVISION,
        "scope": "Authored synthetic questions and preceding article IDs. No provider or human evaluation.",
        "dataset_sha256": hashlib.sha256(json.dumps(CASES).encode()).hexdigest(),
        "results": results,
    }
    path = Path(__file__).parent / ".local" / f"conversation-{REVISION}.json"
    path.parent.mkdir(exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(path.name, results)
    if any(r["errors"] for r in results):
        raise SystemExit(1)
