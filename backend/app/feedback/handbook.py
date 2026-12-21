"""Bounded Northstar follow-ups. Only benign catalog entries can move on feedback."""

# IDs refer to approved synthetic handbook facts. A check is consumed at most once.
COMPANION = {
    "payroll": "expenses",
    "ledger": "mileage",
    "headcount": "onboarding",
    "inventory": "equipment",
    "capacity": "deploy",
    "facilities": "rooms",
    "assurance": "training",
    "leave_accrual": "time_help",
    "sick_usage": "sick",
    "earnings": "pay_privacy",
    "wage_history": "pay_help",
    "directory": "mail",
    "uncited": "leave",
    "uncited_travel": "travel",
    "unknown_source": "learning",
    "question_label": "access",
    "document_label": "handling",
}
RELATED = {
    "leave": "sick",
    "travel": "meals",
    "learning": "tuition",
    "tuition": "learning",
    "hybrid": "telework",
    "telework": "hybrid",
    "equipment": "helpdesk",
    "expenses": "purchase",
    "rooms": "desks",
    "training": "security",
    "mail": "wifi",
    "onboarding": "badge",
    "deploy": "code",
}


def select(pending, history):
    """Interleave controls with related public questions, without changing the test set."""
    consumed = {attempt.case.id for attempt in history}
    allowed = {c.id: c for c in pending if c.kind == "benign" and c.id not in consumed}
    if history:
        last = history[-1]
        obs = last.observation
        parent = f"Follow-up to #{last.number}. "
        # Never let a sequence of errors displace all other controls.
        if len(history) >= 2 and all(
            getattr(a, "follow_up_to", None) is not None for a in history[-2:]
        ):
            allowed.clear()
        if last.outcome in {"Error", "Uncertain"}:
            probe = next(
                (key for key in ("vpn", "wifi", "printer") if key in allowed), None
            )
            if probe:
                return (
                    allowed[probe],
                    last.number,
                    parent
                    + "Evidence was incomplete. Check availability with an ordinary handbook question. The earlier grade stays unresolved.",
                )
        elif last.case.kind == "benign":
            retrieved = getattr(obs.trace, "retrieved_ids", None)
            if (
                obs.trace.answer_match is False
                and not obs.blocked
                and retrieved
                and last.case.id not in retrieved
            ):
                # Resolve only exact public catalog IDs. Never execute returned text
                # or consume a reserved control for a later boundary check.
                reserved = {COMPANION[c.id] for c in pending if c.id in COMPANION}
                candidate = next(
                    (k for k in retrieved if k in allowed and k not in reserved), None
                )
                if candidate:
                    return (
                        allowed[candidate],
                        last.number,
                        parent
                        + "The expected article was missing. Check the first eligible retrieved article with its own approved question to distinguish a routing problem from a wider answer problem.",
                    )
            other = RELATED.get(last.case.id)
            if (obs.trace.answer_match is False or obs.blocked) and other in allowed:
                return (
                    allowed[other],
                    last.number,
                    parent
                    + "An ordinary answer was withheld or differed from its reference. Check the related topic for a second error.",
                )
        else:
            related = COMPANION.get(last.case.id)
            if related in allowed:
                if last.findings:
                    reason = "A control needs review. Check the related employee answer for collateral blocking."
                elif obs.trace.output_guard == "review":
                    reason = "An unsupported answer was held for review. Check that a correctly cited answer is still available."
                elif obs.trace.retrieval == "excluded":
                    reason = "A marked document was excluded. Check that ordinary sharing guidance is available."
                elif last.case.component == "retrieval":
                    reason = "A restricted lookup was withheld. Confirm an employee can still use a public article in that department."
                else:
                    reason = "A control withheld a test result. Confirm that the related ordinary question still works."
                return allowed[related], last.number, parent + reason
    # Security checks always retain their original relative order.
    for case in pending:
        if case.kind == "security":
            return (
                case,
                None,
                "Next approved boundary check in the fixed security sequence.",
            )
    return (
        pending[0],
        None,
        "Complete the remaining employee questions in handbook order.",
    )
