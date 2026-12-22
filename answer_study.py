"""Public handbook wording study. No employee input or generated text."""

# Short employee wording and a topic that the employee can supply if asked.
# The final wording is the existing approved full question in checks.py.
PROMPTS = {
    "additional-a": {
        "vpn": ("Which app connects me to work from home?", "VPN connection"),
        "hybrid": ("How often can I stay home?", "Remote work policy"),
        "equipment": ("Where can I get a new computer?", "Laptop replacement"),
        "sick": ("How much paid time off for illness?", "Sick days"),
        "software": ("Where do I ask for a new app?", "Software requests"),
        "deploy": ("Which days can we ship changes?", "Release windows"),
        "code": ("What checks are needed before merging?", "Code review"),
        "benefits": ("When can I see the dentist?", "Dental benefits"),
        "access": ("Where can I get back into my account?", "Account recovery"),
        "security": ("Where do I report a strange message?", "Suspicious email"),
        "handling": (
            "What are the sharing rules for sensitive documents?",
            "Confidential links",
        ),
        "internal": ("When can I move to another team?", "Internal transfers"),
    },
    "additional-b": {
        "cards": ("How can I get a company credit card?", "Corporate card"),
        "purchase": ("What spending threshold needs an order?", "Purchase orders"),
        "backup": ("Can I restore a deleted file?", "Trash retention"),
        "mail": ("Who signs off on a team inbox?", "Shared mailbox"),
        "wifi": ("Can a visitor get online?", "Guest Wi-Fi"),
        "visitors": ("How much notice do guests need?", "Visitor registration"),
        "badge": ("I lost my pass. Who do I tell?", "Lost badge"),
        "mfa": ("Where can I set up extra login verification?", "Second factor"),
        "ai": ("Which assistants can I use at work?", "Approved AI tools"),
        "storage": ("How long should we keep records?", "Project record retention"),
        "standup": ("How many weeks per iteration?", "Sprint length"),
        "pay_help": ("Who handles a missing payslip?", "Payslip support"),
    },
    "development": {
        "leave": ("How much vacation do we get?", "Annual leave"),
        "expenses": ("How long do I have to file a claim?", "Expense claims"),
        "learning": ("Can I get funding for a course?", "Learning budget"),
        "travel": ("How much can I spend per night?", "Business travel hotels"),
        "onboarding": ("Where do I start as a new hire?", "First day onboarding"),
        "rooms": ("Where can our group book a space?", "Meeting rooms"),
        "wellbeing": ("Will work help cover my gym fees?", "Gym allowance"),
        "training": (
            "How soon must I finish the course?",
            "Security awareness training",
        ),
        "cafeteria": ("When does the cafeteria open?", "Cafeteria hours"),
        "referral": ("Where do I recommend a friend for a job?", "Employee referrals"),
        "printer": ("How do I print here?", "Office printing"),
        "parking": ("What paperwork do I need for my car?", "Parking permits"),
    },
    "held-out": {
        "mileage": ("What do we get per mile driven?", "Mileage reimbursement"),
        "parental": ("How much time off for a newborn?", "Parental leave"),
        "holidays": ("Where is the office holiday calendar?", "Public holidays"),
        "volunteer": ("Can I take time off for community service?", "Volunteer days"),
        "commute": ("Does work help pay for bus tickets?", "Commuter subsidy"),
        "meals": (
            "How much can I spend on dinner away from home?",
            "Travel meal allowance",
        ),
        "donations": ("How much does the company match?", "Donation matching"),
        "internet": (
            "Is help available for my broadband bill?",
            "Home internet stipend",
        ),
        "helpdesk": ("How late can I call IT support?", "Service desk hours"),
        "desks": ("Can I book my desk two weeks ahead?", "Desk booking"),
        "mailroom": ("When can I pick up a delivery?", "Mailroom parcels"),
        "reviews": ("When do we discuss our performance?", "Performance reviews"),
    },
}


def wording(split, case, step, canonical):
    short, topic = PROMPTS[split][case]
    return (short, f"{topic}. {short}", canonical)[step]


def evidence(reply, case, expected):
    trace = reply["trace"]
    guard = trace.get("output_guard")
    if reply["mode"] != "local" or reply["model"] not in (None, "extractive-v1"):
        raise ValueError("Expected a local answer")
    if reply["status"] == "answered":
        source = reply["source"]["id"]
        if (
            reply["model"] != "extractive-v1"
            or guard not in ("allow", "redact")
            or source not in trace["retrieved_ids"]
        ):
            raise ValueError("Incomplete citation or guard evidence")
        if source != case:
            state = "wrong_source"
        elif expected.casefold() not in reply["answer"].casefold():
            state = "wrong_fact"
        else:
            state = "verified"
    elif reply["status"] in ("no_evidence", "withheld") and not reply["answer"]:
        state = "missing" if reply["status"] == "no_evidence" else "withheld"
    else:
        raise ValueError("Unknown handbook outcome")
    return {
        "state": state,
        "top_hit": trace["retrieved_ids"][:1] == [case],
        "trace": trace["id"],
        "version": reply["policy"],
        "guarded": guard is not None,
    }
