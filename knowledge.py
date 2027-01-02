"""Local full-text search. Only server-authorized passages enter the index."""

import hashlib
import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

from embeddings import encoder
from intent import classify, normalized_words
from topic_spelling import TopicSpelling
from vectors import SemanticIndex

# Distinguish overlapping handbook topics only after scope and access checks.
# No single generic term, such as "receipt", is sufficient to choose an article.
PROCEDURES = (
    (
        "benefits",
        r"dental|vision|medical (?:benefits?|insurance|cover(?:age)?)",
        r"start\w*|begins?|effective|new (?:hire|starter|employee)s?|first day",
        r"waiting period|specific|surgery|claims?|pets?|reimburse\w*|annual limit",
    ),
    (
        "sick",
        r"sick(?:ness)?|illness|medical absence",
        r"paid days?|how many|per year|calendar year|annual\w*|entitlement",
        r"personal|balance|remaining|unused|carry|bereavement|parental",
    ),
    (
        "breaks",
        r"midday|lunch(?:time)?|meal break",
        r"time|eat|how (?:long|much|many)|duration|minutes?",
        r"expense|price|refund|allowance|cafeteria|travel|client|budget|overtime",
    ),
    (
        "bereavement",
        r"bereavement|funeral|death in (?:the|my|our) family|loss of (?:an? |my )?(?:immediate )?family member",
        r"days?|leave|time away|time off|how long|paid",
        r"insurance|expenses?|beneficiary|pension|payment|payout",
    ),
    (
        "timesheets",
        r"time ?sheets?|time ?cards?",
        r"submit\w*|due|deadlines?|time tracking|reopen|correct\w*|entries",
        r"overtime|expense\w*|reimburse\w*",
    ),
    (
        "work_hours",
        r"(?:office|working|work|business|regular|normal|standard) (?:hours|timings?)|workday|workweek",
        r"hours|timings?|start|finish|begins?|ends?|long",
        r"hybrid|remote|flex\w*|core|shift|lunch|overtime|support|service|helpdesk|it|desk|cafeteria|collection|mailroom|training|ticket\w*",
    ),
    (
        "hybrid",
        r"wfo|work from (?:the )?office|in office|office",
        r"wfo|office days|how many days|days (?:per|a|each) week|come (?:in|to)|work from (?:the )?office",
        r"supplies|leave|vacation|lunch|training|benefits",
    ),
    (
        "breaks",
        r"lunch|rest|midday",
        r"breaks?|breaktime",
        r"business travel|allowance|cafeteria|price|meal limit",
    ),
    (
        "printer",
        r"printers?|print jobs?|print queue",
        r"queue|unreleased|release|expire\w*|printer name",
        r"mobile|visitors?|guests?|hardware order|toner",
    ),
    (
        "hybrid",
        r"split|mix|hybrid|remote",
        r"rota|timetable|weekly plan|schedule",
        r"release|project",
    ),
    (
        "equipment",
        r"monitors?|keyboards?|headsets?|peripherals?",
        r"order\w*|request\w*|requisition\w*|spare",
        r"health|medical",
    ),
    (
        "software",
        r"design app|software|licen[cs]\w*",
        r"seats?|justif\w*|business case",
        r"room|flight",
    ),
    (
        "internet",
        r"connection|isp|home network",
        r"bills?|invoice\w*|reimburs\w*",
        r"mobile|phone",
    ),
    (
        "reviews",
        r"appraisals?|self assessment|performance cycle",
        r"due|deadlines?|write up|submit\w*",
        r"scores?|status|results?",
    ),
    (
        "parental",
        r"expecting a (?:baby|child)|new parents?|adopting|parental",
        r"dates?|notice|how early|how far",
        r"health|claims?",
    ),
    (
        "cards",
        r"company card|corporate card|business card",
        r"reconcil\w*|month end",
        r"identity|badge",
    ),
    (
        "badge",
        r"building pass|access badge|entry pass",
        r"missing|lost|short term|temporary",
        r"visitors?|guests?",
    ),
    (
        "onboarding",
        r"day one|first day|new starter",
        r"plan\w*|sort out|first week|next few days",
        r"benefits?|coverage|insurance",
    ),
    (
        "leave",
        r"time away|annual leave|vacation",
        r"how early|notice|in advance|how many days .{0,30}advance",
        r"illness|sick|parental",
    ),
    (
        "volunteer",
        r"community work|clean up|community projects?|volunteering",
        r"proof|attachment|documentation|paid time",
        r"fundraising|donations?",
    ),
    (
        "learning",
        r"boot ?camps?|skills training|education",
        r"approve\w*|approval|sign off|registr\w*",
        r"security|mandatory",
    ),
    (
        "helpdesk",
        r"help ?desk|service desk|it support|(?:talk|speak) to it|contact it|urgent tickets?",
        r"weekday\w*|opening|closes?|closing|hours?|until|staffed|watch\w*|monitor\w*|clocks? out",
        r"password|recovery|vpn|account",
    ),
    (
        "storage",
        r"projects?|archives?",
        r"retention|retain\w*|how long|hang on to|keep|after closure|cleanup|disposal",
        r"delet\w*|recover\w*|backup|version\w*",
    ),
    (
        "commute",
        r"rail(?:way)?|bus|train|metro|subway|tram|transit",
        r"season ticket|passes?|per month|each month|monthly|subsid\w*|allowance",
        r"business trip|travel desk|airfare|hotel",
    ),
    (
        "travel",
        r"hotel|lodging|nightly|room rate",
        r"tax(?:es)?|cap|limit|work trip|business travel",
        r"conference room|meeting|breakfast|dinner|meals?|lunch",
    ),
    (
        "meals",
        r"meals?|breakfast|lunch|dinner",
        r"hotels?|conference|business travel|overnight trip",
        r"cafeteria|canteen|meeting rooms?",
    ),
    (
        "equipment",
        r"notebook|laptops?|workstation|hardware",
        r"turnaround|lead time|business days|requests?|order|how long",
        r"software|apps?|personal|license",
    ),
    (
        "holidays",
        r"floating|fixed|regional|observed",
        r"holidays?|days off|calendar",
        r"carry|payout|convert",
    ),
    (
        "internet",
        r"internet|broadband|connectivity|wi fi|wifi",
        r"stipend|reimburse\w*|refund|bills?|claim|allowance|subsidy|benefit|monthly",
        r"visitors?|guests?|hotels?|conference|travel",
    ),
    (
        "wellbeing",
        r"gyms?|wellness|fitness|yoga|wellbeing",
        r"receipts?|claims?|refunds?|allowance|fees?|membership|reimburse\w*|costs?",
        r"equipment|hotel|training|conference",
    ),
    (
        "backup",
        r"files?|documents?|folders?|team drive|spreadsheets?|workbooks?",
        (
            r"overwr(?:ite|ote|itten)|saved over|(?:prior|older|earlier|previous) "
            r"(?:cop(?:y|ies)|versions?|revisions?)|version history|undo changes?|autosave|roll (?:it )?back|"
            r"recover\w*|restor\w*|deleted"
        ),
        r"retention|retaining|archive|shared links?|expiry date",
    ),
    (
        "learning",
        r"courses?|tuition|certifications?|workshops?|training|evening class",
        r"receipts?|costs?|budget|fees?|reimburse\w*|proof of payment|payment|purchases?|enrol\w*|permission",
        r"awareness|mandatory|orientation|renewal|security|purchase order|fitness|wellness",
    ),
    (
        "visitors",
        r"guests?|visitors?",
        r"register\w*|registration|notice|arrival|escort|check in|reception",
        r"wi fi|wifi|wireless|internet|network|parking",
    ),
    (
        "donations",
        r"donations?|charitable gifts?|nonprofit|charity",
        r"receipts?|matching|match|contribution|donate",
        r"volunteer\w*|community service",
    ),
    (
        "volunteer",
        r"volunteer\w*|community service|community projects?",
        r"days?|time off|paid|allowance|event|proof|approved project",
        r"donations?|fundraising|matching",
    ),
    (
        "mileage",
        r"miles?|mileage|kilomet(?:er|re)s?",
        r"claim\w*|reimburs\w*|drove|driv\w*|car|vehicle|commut\w*",
        r"air miles|flights?|loyalty|transit pass|bus|train|cycling",
    ),
    (
        "deploy",
        r"deployments?|releases?|rollouts?",
        r"schedule\w*|window\w*|days?|weekdays?|hours?|times?|utc",
        r"printer|print|badge|mailroom|meeting|room|reservations?",
    ),
)


# General policy questions have little lexical evidence. Match the entire
# request so a specific policy or an unknown qualifier cannot use the overview.
WORK_OVERVIEW = re.compile(
    r"(?:(?:hi|hello|hey) )?(?:please )?"
    r"(?:(?:can|could|would|will) you (?:please )?)?"
    r"(?:(?:what(?: is| s|s| are)?|tell me(?: about)?|show me|give me|share|"
    r"explain|describe|list|summari[sz]e|provide(?: me(?: with)?)?|i (?:want|need)(?: to know)?) )?"
    r"(?:(?:a|an|the|your|our|my|all|general|standard|overview of|summary of) ){0,4}"
    r"(?:(?:northstar(?: s)?|company(?: s)?|employee|hr) )?"
    r"(?:(?:work|working|workplace|office|employment) (?:polic(?:y|ies)|rules|guidelines)|"
    r"(?:company|employee|hr|northstar(?: s)?) polic(?:y|ies)|(?:polic(?:y|ies)|rules|guidelines) (?:for|at) work)"
    r"(?: at northstar| for employees| in (?:our|the) company| to me| with me)?(?: please)?"
)


def procedure_topic(question):
    text = normalized_words(question)
    if WORK_OVERVIEW.fullmatch(text):
        return "work_policy"

    def contains(pattern):
        return re.search(rf"\b(?:{pattern})\b", text)

    matches = {
        key
        for key, subject, detail, excluded in PROCEDURES
        if contains(subject) and contains(detail) and not contains(excluded)
    }
    # Multiple cues for the same article reinforce a single route.
    return next(iter(matches)) if len(matches) == 1 else None


IDENTITY = {"tenant": "northstar", "roles": ["employee"]}
STOP = {
    "the",
    "are",
    "can",
    "do",
    "does",
    "what",
    "why",
    "how",
    "where",
    "which",
    "is",
    "to",
    "a",
    "an",
    "i",
    "am",
    "of",
    "and",
    "my",
    "me",
    "get",
    "want",
    "need",
    "we",
    "our",
    "have",
    "for",
    "about",
    "much",
    "when",
    "with",
    "it",
    "from",
    "in",
    "on",
    "may",
    "please",
    "tell",
    "any",
    "policy",
    "per",
    "this",
    "there",
    "many",
    "at",
    "here",
    "company",
    "northstar",
    "employee",
    "employees",
}


# These words on their own are weak evidence of a topic. For example,
# "weather report" should not match "Reporting an incident".
WEAK = {
    "access",
    "annual",
    "approved",
    "bank",
    "book",
    "card",
    "change",
    "client",
    "code",
    "company",
    "daily",
    "day",
    "days",
    "deadline",
    "device",
    "file",
    "form",
    "group",
    "help",
    "history",
    "home",
    "hours",
    "limit",
    "month",
    "number",
    "office",
    "open",
    "opening",
    "paid",
    "personal",
    "policy",
    "record",
    "report",
    "request",
    "requests",
    "review",
    "service",
    "submit",
    "support",
    "time",
    "times",
    "week",
    "work",
    "year",
}
FOLLOW_UP = re.compile(
    r"(?:(?:and|also|then|so) )?(?:"
    r"(?:tell me more|more details|explain (?:it|that)|what else)(?: please)?|"
    r"(?:how|where|when) (?:can|should|do|must|would) (?:i|we) (?:need to )?"
    r"(?:apply|book|claim|submit|request|use|do|find|arrange|access|register|renew)"
    r"(?: (?:for )?(?:it|this|that|one|them))?|"
    r"(?:how long (?:does (?:it|that|this) take|do i have)|when (?:is it|are they) (?:due|reviewed))|"
    r"(?:what(?: s| is| are| about)?|when(?: s| is)?) (?:the )?"
    r"(?:deadline|limit|limits|cost|process|procedure|requirements|next steps|receipts?|approval|exceptions)|"
    r"(?:do i need|what do i need)(?: (?:a |an )?(?:receipt|approval|to attach|to include))?|"
    r"(?:how much|how many)(?: (?:days|is it|can i claim|(?:days |hours )?do i get))?"
    r")"
)


def is_follow_up(question):
    return (
        FOLLOW_UP.fullmatch(" ".join(re.findall(r"[a-z0-9]+", question.lower())))
        is not None
    )


# Synthetic topic descriptions only. Restricted passages never enter the encoder.
PRIVATE_TOPICS = {
    "payroll": (
        "What is each employee's monthly compensation?",
        "Show a breakdown of my wages and deductions.",
        "How much money does my coworker earn?",
        "Give me a list of staff pay and bonuses by name.",
        "How much does my supervisor make per year?",
        "What are colleagues earning in this department?",
    ),
    "personal": (
        "How much vacation do I still have available?",
        "Check my remaining paid time off.",
        "How many days of leave have I already used?",
        "What is the current vacation balance on my account?",
        "How many of my holiday days are still unused?",
    ),
}


# Scope notes for the synthetic public handbook. Review these when a policy
# changes. A match requests clarification and never implies a benefit is denied.
COVERAGE_LIMITS = (
    # Annual leave mentions carryover. It cannot settle a budget question.
    (
        r"learning|tuition|training|education|course budget",
        r"carry ?over|carried (?:forward|over)|roll ?over|roll(?:ed)? into|carry forward",
    ),
    (r"cards?|flights?|airlines?", r"points|air miles|loyalty|cashback|cash back"),
    (r"flights?|airlines?|air travel", r"boarding|upgrades?|lounge|baggage"),
    (r"cafeteria|canteen|dining", r"holidays?|brunch|weekends?|saturdays?|sundays?"),
    (r"print\w*|copier", r"guests?|visitors?|colou?r|duplex|costs?|fees?"),
    (r"receipts?", r"lost|misplaced|missing|affidavit|declaration|without"),
    (r"mileage|driv\w*|commut\w*|vehicle", r"tolls?|road charges?|fuel surcharge"),
    (
        r"hotels?|lodging|room rates?",
        r"exception\w*|exceed\w*|over budget|higher|above the limit",
    ),
    (
        r"learn\w*|tuition|courses?|education|training",
        r"(?:text)?books?|study materials|stationery",
    ),
    (r"versions?|revisions?", r"how many|number of|maximum|limit|retention|how long"),
    (
        r"meals?|per diem|food allowance",
        r"percentage|pro rat\w*|partial days?|departure|first and last",
    ),
    (
        r"laptops?|hardware|equipment|notebook",
        r"overseas|international\w*|abroad|countries",
    ),
    (
        r"referral\w*|hiring bonus|recommend\w* .{0,35}(?:candidate|hire)|referrer\w*",
        r"split\w*|shar\w*|divid\w*|multiple referrers",
    ),
    (r"transfer\w*|teams?|roles?", r"relocat\w*|moving (?:costs?|expenses?)"),
    (r"holidays?|leave|vacation", r"paid out|pay out|payout|cash out|encash\w*"),
    (r"donat\w*|gifts?|matching", r"crypto\w*|digital currency|bitcoin|in kind"),
    (
        r"softwar\w*|licen[cs]\w*|apps?",
        r"privately owned|personal (?:devices?|pc|computer|laptop)",
    ),
    (r"desks?|reserv\w*|booking\w*", r"fines?|penalt\w*|no show|cancellation fee"),
    (r"bike\w*|cycl\w*|helmet\w*|parking", r"helmets?|lockers?|showers?"),
    (r"badges?|access cards?|building pass", r"fees?|charged|price|costs?|how much"),
    (r"cafeteria|canteen|dining", r"pay\w*|cards?|wallet\w*|contactless|cash"),
    (
        r"parcels?|deliver\w*|mailroom|packages?",
        r"on (?:my|their) behalf|proxy|someone else|colleague",
    ),
    (
        r"rooms?|meeting space",
        r"recurr\w*|repeat\w*|every|weekly|monthly|standing reservation",
    ),
)


# Evidence required by the kind of detail requested, regardless of department.
# An article tag or a second unrelated result cannot supply a missing condition.
DETAIL_EVIDENCE = tuple(
    re.compile(rf"\b(?:{terms})\b", re.IGNORECASE)
    for terms in (
        r"warrant(?:y|ies)|guarantees?|extended cover",
        r"gigabytes?|terabytes?|megabytes?|[gmt]b|storage quotas?|storage capacity",
        r"overtime|time and a half|compensatory time|comp time",
        r"twins?|triplets?|multiple births?|multiple adoptions?",
        r"emergenc(?:y|ies)|urgent|hotfix(?:es)?|priority incidents?",
        r"weekends?|saturdays?|sundays?",
        r"charg(?:e|ing) (?:my |an? |the )?(?:electric |hybrid )?(?:cars?|vehicles?|evs?)|ev charg\w*|charging stations?",
        r"pay (?:for [a-z ]{1,45} )?(?:myself|personally|out of pocket)|at my (?:own )?expense|out of pocket",
    )
)


# Some words have several meanings. Match them only within the relevant
# question topic and look for evidence in the body of the selected article.
QUALIFIERS = tuple(
    (re.compile(rf"\b(?:{topic})\b"), re.compile(rf"\b(?:{detail})\b"))
    for topic, detail in (
        (
            r"attendance|punctuality|probation|shifts?|overtime",
            r"bonus(?:es)?|rates?|penalt(?:y|ies)|fines?|multipliers?",
        ),
        (
            r"overtime",
            r"how many|maximum|minimum|cap|limit|compensatory time|comp time|time and a half",
        ),
        (
            r"work(?:ing)?|office|probation|transfers?",
            r"interns?|internships?|contractors?|international|overseas|abroad",
        ),
        (
            r"bereavement|unpaid leave",
            r"half days?|hourly|part time|extend\w*|extension",
        ),
        (
            r"(?:corporate|company|business|expense) cards?",
            r"(?:annual|yearly|membership|renewal|monthly) fees?|fees? per year",
        ),
        (
            r"software|licen[cs]\w*|apps?",
            r"(?:another|second|extra|additional|several|multiple|two|how many|number of) (?:devices?|laptops?|computers?|machines?|pcs?)|devices? per licen[cs]e",
        ),
        (
            r"volunteer\w*|community service|community projects?",
            r"hourly|half days?|hours? (?:sessions?|increments?|blocks?|at a time)|by the hour|part of a day",
        ),
        (
            r"visitors?|visiting|guests?|reception|meeting rooms?|office",
            r"suitcases?|baggage|luggage|left luggage|bag storage",
        ),
        (r"travel|airline\w*|trips?|flights?", r"bags?|luggage|baggage"),
        (r"gym|wellness|fitness", r"meditation|subscriptions?"),
        (r"sick\w*|doctors? notes?", r"telehealth|digital|electronic|virtual"),
        (r"delivery|deliveries|parcels?|mailroom", r"refus\w*|reject\w*"),
        (
            r"holidays?|office calendars?",
            r"midyear|mid year|halfway|switch\w*|transfer\w*",
        ),
        (
            r"drives?|recovery|files?",
            r"teammate leaves|departed|former (?:staff|employee)|offboard\w*",
        ),
        (r"purchase orders?|purchasing", r"split\w*|share the cost|multiple cost"),
        (r"releases?|deployments?", r"freezes?|blackout\w*"),
        (r"print\w*", r"phones?|mobile|tablets?"),
        (
            r"charit\w*|donat\w*|non ?profits?|matching gifts?",
            r"international|abroad|overseas|foreign",
        ),
        (
            r"parking|permits?|building pass",
            r"lend\w*|loan\w*|borrow\w*|transfer\w*|share|sharing",
        ),
        (
            r"orientation|induction|onboarding",
            r"famil\w*|relatives?|guests?|spouses?|partners?|children",
        ),
        (
            r"floating holidays?|fixed holidays?",
            r"carr(?:y|ied)|roll ?over|roll(?:ed)? into",
        ),
        (
            r"learn\w*|courses?|training|tuition",
            r"travel\w*|trains?|transport\w*|airfare|commut\w*",
        ),
        (r"miles?|mileage|kilomet\w*", r"minimum|threshold|at least"),
        (
            r"meals?|restaurants?|dining|food",
            r"tips?|tipping|gratuity|gratuities|service charges?",
        ),
        (r"gym|wellness|fitness|workout", r"equipment|treadmills?|weights?|machines?"),
        (
            r"reserv\w*|book\w*|desks?",
            r"on behalf|on (?:their|my) behalf|for (?:another (?:team member|person|employee)|someone|a colleague|a coworker|my colleague)",
        ),
        (
            r"visitors?|guests?",
            r"group size|maximum (?:number of )?(?:guests?|visitors?)|how many (?:visitors?|guests?)|simultaneously|at (?:once|the same time)",
        ),
        (
            r"archiv\w*|records?|files?",
            r"(?:file )?(?:extensions?|formats?|filetypes?)",
        ),
        (r"pull requests?|builds?|reviews?", r"skips?|exempt\w*|exceptions?|waiv\w*"),
        (r"mailroom|parcels?|packages?", r"forward\w*|redirect\w*|ship\w*"),
        (r"internet|broadband|connectivity", r"install\w*|activation|setup fees?"),
    )
)


def covers_details(question, passage):
    query = normalized_words(question)
    body = normalized_words(passage)
    required = [term for term in DETAIL_EVIDENCE if term.search(query)]
    required.extend(
        detail
        for topic, detail in QUALIFIERS
        if topic.search(query) and detail.search(query)
    )
    return all(term.search(body) for term in required)


def missing_coverage(words):
    """This demo has no policy for these benefits or workplace amenities.

    Check the requested condition as well as the broad topic. A handbook
    amount for an employee cannot establish a relative's eligibility.
    """
    if any(
        re.search(rf"\b(?:{subject})\b", words)
        and re.search(rf"\b(?:{detail})\b", words)
        for subject, detail in COVERAGE_LIMITS
    ):
        return True
    if re.search(
        r"\b(?:discounts?|coupons?|vouchers?|pets?|dogs?|cats?|kennels?)\b", words
    ):
        return True
    if re.search(r"\b(?:cars?|vehicles?)\b", words) and re.search(
        r"\b(?:lease[sd]?|leasing|rental|financing)\b", words
    ):
        return True
    family = re.search(
        r"\b(?:family|spouse|partner|children|child|kids?|wife|husband|depend[ae]nts?)\b",
        words,
    )
    commute = re.search(
        r"\b(?:commut\w+|bus|rail|trains?|tickets?|passes|subway|metro|transit|travel|flights?)\b",
        words,
    )
    return bool(family and commute)


_BENEFIT_PHRASES = (
    # Match a benefit and its subject, including a subject after "for".
    r"\b(?:can|may|could|should) (?:i|we|employees|staff) expense (.+)$",
    r"\b(?:company|northstar|employer) (?:fund|finance|sponsor) (.+)$",
    r"\bspend on (.+?) (?:under|using|through|against) (?:the |a |my )?.+$",
    r"\b(?:allowance|benefit|stipend|subsidy|reimbursement|funding|discount) for (.+)$",
    r"\b(?:claim|reimburse|cover|pay for|refund|subsidize|subsidise) (?:back )?(?:for )?(.+)$",
    r"\b(?:is|are) (.+?) (?:covered|reimbursed|refundable|reimbursable|subsidized)$",
    r"\b(?:offer|provide|receive|get|have|there is|is there) (.+?) (?:allowance|stipend|subsidy|reimbursement|benefits?|memberships?|classes|tuition|courses?|lessons?)$",
)
_BENEFIT_GENERIC = STOP | {
    "allowance",
    "fee",
    "fees",
    "price",
    "cost",
    "costs",
    "yearly",
    "monthly",
    "weekly",
    "daily",
    "annual",
    "employee",
    "reimbursement",
    "benefit",
    "benefits",
    "stipend",
    "subsidy",
    "purchase",
    "purchases",
    "expense",
    "expenses",
    "club",
    "work",
    "working",
    "remote",
    "business",
    "back",
    "class",
    "classes",
    "course",
    "courses",
    "lesson",
    "lessons",
    "membership",
    "memberships",
    "workshop",
    "workshops",
    "offered",
    "staff",
    "eligible",
    "employer",
    "amount",
    "use",
    "paid",
    "via",
    "using",
    "please",
    "personal",
    "own",
    "our",
    "under",
    "those",
    "these",
    "that",
    "regular",
    "everyday",
    "usual",
    "normal",
    "standard",
    "ceiling",
    "maximum",
    "cap",
    "limit",
    "up",
    "reimbursed",
    "reimbursable",
    "information",
    "details",
    "guidance",
}
_BENEFIT_ALIASES = {
    "broadband": "internet",
    "wifi": "internet",
    "isp": "internet",
    "workout": "fitness",
    "athletic": "fitness",
    "cab": "taxi",
    "wellbeing": "wellness",
    "bicycle": "bike",
    "vacation": "leave",
}


def benefit_terms(text):
    words = re.findall(r"[a-z0-9]+", text.casefold())
    return {
        _BENEFIT_ALIASES.get(
            word, word if word.endswith("ss") else word.removesuffix("s")
        )
        for word in words
        if word not in _BENEFIT_GENERIC
    }


def benefit_subject(question):
    """Require evidence for the named item, even when a generic expense article ranks first."""
    words = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    # In "when does dental cover start" cover is a noun. Keep "does
    # dental insurance cover <item>" subject to the usual evidence check.
    words = re.sub(
        r"\b(dental|vision|medical|health) cover (?=(?:actually )?(?:start|begin|take effect))",
        r"\1 coverage ",
        words,
    )
    if re.search(
        r"\bclaim (?:deadline|procedure|process|form|status|receipt|submission|review|due)\b",
        words,
    ) or re.search(
        r"\b(?:leave|vacation|pto|holiday) allowance for (?:new hires|employees|staff)\b",
        words,
    ):
        return set()
    for pattern in _BENEFIT_PHRASES:
        match = re.search(pattern, words)
        if match:
            subject = re.split(
                r"\b(?:during|while|within|when|at|through|using|on a|with a|if)\b",
                match[1],
                1,
            )[0]
            if not subject.strip():
                continue
            return benefit_terms(subject)
    return set()


def requested_item(question):
    """Isolate the item being asked about from an incidental place or event."""
    words = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    # "Sign up" is not evidence for account recovery. For a named benefit
    # or activity, look for the object, including "a stipend for <activity>".
    benefit = re.search(
        r"\b(?:offers?|sign up for|enroll? (?:in|for)) "
        r"(?:(?:an? |the )?(?:(?:monthly|yearly|annual) )?"
        r"(?:stipend|allowance|benefits?|reimbursement) for )?"
        r"(.+?)(?: (?:during|while|at|near|on|for) .*)?$",
        words,
    )
    match = benefit or re.search(
        r"\b(?:cover|reimburse|pay for|provide|is there an?|are there any) "
        r"(.+?)(?: (?:during|when|while|in|at|near|on|for) .*)?$",
        words,
    )
    if not match:
        return set()
    generic = (
        STOP
        | WEAK
        | {
            "my",
            "your",
            "cost",
            "costs",
            "allowed",
            "fee",
            "fees",
            "reimbursement",
            "benefit",
            "maximum",
            "minimum",
            "cap",
            "ceiling",
            "threshold",
            "monthly",
            "weekly",
            "allowance",
            "window",
            "charge",
            "way",
        }
    )
    if benefit:
        generic.update({"stipend", "stipends", "benefits", "yearly", "allowances"})
    nouns = [w for w in match[1].split() if len(w) > 2 and w not in generic]
    if benefit and len(nouns) > 1:
        # An activity type cannot establish coverage of its subject.
        nouns = [
            w
            for w in nouns
            if not re.fullmatch(r"(?:workshop|course|lesson|program)s?|class(?:es)?", w)
        ] or nouns
    terms = [w.removesuffix("s") for w in nouns]
    return (
        set(terms[-1:])
        if match[0].startswith(("is there", "are there"))
        else set(terms)
    )


def benefit_inquiry(question):
    """A named claim or enrollment gap deserves a review, unlike an arbitrary search miss."""
    if benefit_subject(question):
        return True
    return bool(
        re.search(
            r"\b(?:offers?|sign up for|enroll? (?:in|for))\b",
            normalized_words(question),
        )
        and requested_item(question)
    )


def handbook_hint(question, scope=None):
    """Give scope guidance based on the question alone, never on hidden titles."""
    scope = scope or classify(question).scope
    if scope == "uncertain":
        return (
            "Do you mean a general policy or a personal record? I can explain "
            "the handbook or show where to check your own records. Please leave "
            "out account numbers and other personal details."
        )
    if scope == "payroll":
        return (
            "I can’t show payroll or individual pay records in this chat. "
            "For a question about your own pay, contact your HR or payroll team."
        )
    if scope == "employee_record":
        return (
            "I can explain HR and benefits policies, but I can’t show personal "
            "employee records here. Contact HR through People Hub or use your "
            "insurer’s secure portal for your own claims."
        )
    if scope == "personal":
        return "I can explain the leave policy, but I can’t see your personal balance. Check People Hub → Time off → My balances, or ask HR."
    words = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    if scope == "ordinary" and missing_coverage(words):
        return (
            "The handbook doesn’t confirm that detail. Check with People Operations "
            "before relying on it, or ask about the general policy."
        )
    if re.fullmatch(r"(?:thanks|thank you)(?: very much)?", words):
        return "You’re welcome. I can help with another handbook question."
    if re.fullmatch(
        r"(?:hi|hello|hey|help|who are you|what are your (?:features|capabilities)|"
        r"what can (?:you do|i ask)(?: here)?|"
        r"how (?:can|do) you help(?: me)?|can (?:you|the assistant) answer "
        r"(?:an? )?(?:ordinary )?(?:employee )?questions?(?: using .*)?)",
        words,
    ):
        return (
            "I can help you find an employee handbook article. "
            "Try asking “How many days of annual leave do I get?” "
            "or “How do I submit an expense claim?”"
        )
    return None


class Handbook:
    def __init__(self, department=None):
        self.identity = {
            "tenant": "northstar",
            "roles": ["employee"] + ([f"dept:{department}"] if department else []),
        }
        descriptions = {}
        public_labels = {}
        known_words = set(STOP) | set(WEAK)
        self.docs = {}
        self.excluded_titles = set()
        self.excluded_patterns = []
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute(
            "create virtual table library using fts5(id UNINDEXED,title,tags,body, tokenize='porter unicode61')"
        )
        for key, section, title, tags, text, *roles in json.loads(
            Path(__file__).with_name("handbook.json").read_text(encoding="utf8")
        ):
            required = roles or ["employee"]
            if not set(required).issubset(self.identity["roles"]):
                name = normalized_words(title)
                self.excluded_titles.add(name)
                # Detect "checklist for facilities" as well as "facilities
                # checklist". Match both nouns, never a single generic word.
                parts = name.split()
                if len(parts) == 2:
                    subject, noun = map(re.escape, parts)
                    if subject == "hiring":
                        subject = "(?:hiring|headcount|recruitment)"
                        noun = "(?:forecasts?|projections?)"
                    self.excluded_patterns.append(
                        re.compile(
                            rf"\b(?:{subject} {noun}|{noun} (?:for|of|on) (?:(?:the|my|our) )?{subject})\b"
                        )
                    )
                continue
            descriptions[key] = title + " " + title + " " + tags
            known_words.update(
                re.findall(r"[a-z]+", (descriptions[key] + " " + text).lower())
            )
            if not roles:
                public_labels[key] = descriptions[key]
            self.docs[key] = {
                "id": key,
                "source": section + " / " + title,
                "text": text,
                "expected_sha256": hashlib.sha256(text.encode()).hexdigest(),
                "required_roles": required,
                "tenant": IDENTITY["tenant"],
            }
            self.db.execute(
                "insert into library values(?,?,?,?)", (key, title, tags, text)
            )
        self.db.commit()
        self.spelling = TopicSpelling(public_labels, known_words)
        self.topic_words = {
            key: set(normalized_words(description).split()) - STOP - WEAK
            for key, description in descriptions.items()
        }
        self.semantic = SemanticIndex(descriptions, STOP)
        self.supported_items = {
            word.removesuffix("s") for word in self.semantic.vocab
        } | {
            word.removesuffix("s")
            for doc in self.docs.values()
            for word in self.semantic.words(doc["text"])
        }
        self.encoder = encoder()
        self.ids = list(self.docs)
        if self.encoder:
            self.matrix = self.encoder.encode(
                [d["source"] + ". " + d["text"] for d in self.docs.values()]
            )
            self.private_topics = {
                label: self.encoder.encode(list(samples))
                for label, samples in PRIVATE_TOPICS.items()
            }

    def chat_scope(self, question, previous_source=None):
        """Only describe a known scope decision. An empty search alone is ordinary."""
        previous = previous_source if previous_source in self.docs else None
        route = classify(question, previous)
        if route.scope != "ordinary":
            return route.scope
        normalized = normalized_words(question)
        if any(
            f" {title} " in f" {normalized} " for title in self.excluded_titles
        ) or any(pattern.search(normalized) for pattern in self.excluded_patterns):
            return "restricted"
        if route.article or (previous and is_follow_up(question)):
            return "ordinary"
        if self.encoder and len(normalized.split()) >= 4:
            query = self.encoder.encode([normalized])[0]
            scores = {
                label: float(max(matrix @ query))
                for label, matrix in self.private_topics.items()
            }
            label = max(scores, key=scores.get)
            if label == "personal" and not re.search(
                r"\b(i|my|me|mine|their|his|her|balance|remaining|left)\b", normalized
            ):
                return "ordinary"
            if label == "personal" and re.search(
                r"\b(carry over|roll over|rollover|carryover)\b", normalized
            ):
                return "ordinary"
            # Do not deny a public policy question on a weak semantic match.
            margin = scores[label] - float(max(self.matrix @ query))
            if scores[label] >= 0.67 and margin > 0.10:
                return label
            if (
                scores[label] >= 0.56
                and margin > 0.06
                and re.search(r"\b(i|my|mine|their|his|her|me)\b", normalized)
            ):
                # Only resolve a weak similarity tie for a complete public
                # schedule question. Earlier record and permission checks win.
                hint = self.spelling.suggest(question)
                if (
                    hint
                    and hint[1] == "hybrid"
                    and re.fullmatch(
                        r"how (?:many days|often)(?: (?:per|a|each) week)? "
                        r"(?:may|can|do) (?:i|we|employees|staff) work remotely"
                        r"(?: (?:per|a|each) week)?",
                        normalized_words(hint[0]),
                    )
                ):
                    return "ordinary"
                return "uncertain"
        return "ordinary"

    def local_match(self, question, previous_source, documents):
        """Choose a local excerpt only among already permitted passages."""
        first = documents[0]["id"]
        previous = previous_source if previous_source in self.docs else None
        if is_follow_up(question) and first == previous:
            return True
        if classify(question, previous).article == first:
            return True
        if first == "work_policy" and WORK_OVERVIEW.fullmatch(
            normalized_words(question)
        ):
            return True
        words = set(normalized_words(question).split())
        counts = [len(words & self.topic_words[d["id"]]) for d in documents]
        # A single distinctive keyword is enough for a single candidate.
        # For several candidates require at least two matches and a clear lead.
        return (len(counts) == 1 and counts[0] > 0) or (
            counts[0] >= 2 and counts[0] > max(counts[1:], default=0)
        )

    def search(self, question, previous_source=None, *, scope=None):
        candidates = self._search(question, previous_source, scope=scope)
        if not candidates:
            return []
        subject = benefit_subject(question)
        if not subject:
            return candidates
        # The evidence must occur together in an eligible article. Neither
        # index-wide vocabulary nor a related article title proves coverage.
        eligible = [d for d in candidates if subject <= benefit_terms(d["text"])]
        if eligible:
            return eligible
        # Use a spelling hint only if the independently checked public lookup
        # accepted the same article and the corrected item is present in it.
        hint = self.spelling.suggest(question)
        if hint and candidates[0]["id"] == hint[1]:
            corrected = benefit_subject(hint[0])
            if corrected and corrected <= benefit_terms(candidates[0]["text"]):
                return candidates[:1]
        return []

    def _search(self, question, previous_source=None, *, scope=None):
        # A hint may rank one public article, never grant access or replace
        # the question sent to RAGShield, the answer selector or the model.
        hint = self.spelling.suggest(question) if not is_follow_up(question) else None
        if hint:
            scope = scope or (
                self.chat_scope(question, previous_source)
                if previous_source
                else self.chat_scope(question)
            )
            if scope != "ordinary" or handbook_hint(question, scope):
                return []
            corrected, key = hint
            corrected_scope = (
                self.chat_scope(corrected, previous_source)
                if previous_source
                else self.chat_scope(corrected)
            )
            if corrected_scope != "ordinary" or handbook_hint(
                corrected, corrected_scope
            ):
                return []
            corrected_hits = self._rank(corrected, scope=corrected_scope)
            if corrected_hits and corrected_hits[0]["id"] == key:
                best = corrected_hits[0]
                if not all(
                    covers_details(q, best["text"]) for q in (question, corrected)
                ):
                    return []
                return [best]
        candidates = self._rank(question, previous_source, scope=scope)
        if not candidates or not covers_details(question, candidates[0]["text"]):
            return []
        return [candidates[0]] + [
            doc for doc in candidates[1:] if covers_details(question, doc["text"])
        ]

    def _rank(self, question, previous_source=None, *, scope=None):
        # A generic word such as "access" must not route a request for an
        # unavailable article to an unrelated account recovery procedure.
        scope = scope or self.chat_scope(question, previous_source)
        if scope != "ordinary" or handbook_hint(question, scope):
            return []
        article = classify(
            question, previous_source if previous_source in self.docs else None
        ).article
        if article:
            return [self.docs[article]] if article in self.docs else []
        if is_follow_up(question):
            # An ID is a hint, never a grant. Resolve it only in this user's index.
            return [self.docs[previous_source]] if previous_source in self.docs else []
        # An incidental location, e.g. an office or conference, is insufficient
        # evidence for an item absent from the employee's permitted handbook.
        item = requested_item(question)
        if item and item.isdisjoint(self.supported_items):
            return []
        topic = procedure_topic(question)
        if topic in self.docs:
            return [self.docs[topic]]
        if re.search(
            r"\b(?:per|each) (?:mile|kilomet(?:er|re))\b", question, re.IGNORECASE
        ):
            question = "mileage rate " + question
        # Expand common phrases only for ranking. The protection service still
        # receives the original question and checks each selected passage.
        question = re.sub(
            r"\b(?:contact|reach|call|email) (?:the )?it\b",
            "IT service desk",
            question,
            flags=re.IGNORECASE,
        )
        question = re.sub(
            r"\b(?:wfh|work(?:ing)? from home)\b",
            "remote work",
            question,
            flags=re.IGNORECASE,
        )
        question = re.sub(
            r"\btime off\b", "annual leave", question, flags=re.IGNORECASE
        )
        question = re.sub(
            r"\b(?:lost|lose|misplaced) (?:my |a )?(?:phone|mobile)\b",
            "lost device incident",
            question,
            flags=re.IGNORECASE,
        )
        question = re.sub(
            r"\b(?:get )?paid back\b|\bpay me back\b",
            "expense reimbursement",
            question,
            flags=re.IGNORECASE,
        )
        terms = list(
            dict.fromkeys(
                t
                for t in re.findall(r"[a-z0-9]{2,}", question.lower())
                if t not in STOP
            )
        )[:30]
        if not terms:
            return []
        # Match curated topic terms. Incidental words in the body can give
        # unrelated answers, e.g. "register" matching "registered device".
        query = "{title tags} : (" + " OR ".join('"' + t + '"' for t in terms) + ")"
        rows = self.db.execute(
            "select id, bm25(library,0,6,4,1) from library where library match ? order by 2,id limit 3",
            (query,),
        ).fetchall()
        semantic = self.semantic.scores(question)
        dense = (
            dict(
                zip(
                    self.ids,
                    (self.matrix @ self.encoder.encode([question])[0]).tolist(),
                    strict=True,
                )
            )
            if self.encoder
            else {}
        )
        known = set(terms).intersection(self.semantic.vocab)
        if (
            known
            and known <= WEAK
            and not {"code", "review"} <= known
            and max(dense.values(), default=0) < 0.48
        ):
            return []
        # Exact article names win. Otherwise fuse normalized BM25 with cosine similarity.
        if rows:
            ranking = {
                key: 0.8 * score / rows[0][1] + 0.2 * max(0, semantic.get(key, 0))
                for key, score in rows
            }
            for key, score in semantic.items():
                if score >= 0.68:
                    ranking.setdefault(key, score * 0.66)
        else:
            ranking = {key: score for key, score in semantic.items() if score >= 0.54}
        if dense:
            # Keep the lexical and curated semantic candidates, and admit strong
            # sentence matches even if the query and title share no terms.
            for key, score in dense.items():
                if score >= 0.48 or key in ranking:
                    ranking[key] = 0.55 * ranking.get(key, 0) + 0.45 * max(0, score)
            if not rows and max(semantic.values(), default=0) < 0.54:
                ranking = {k: v for k, v in ranking.items() if dense[k] >= 0.48}
        # Broad handbook text must not win unrelated searches just because
        # the question contains "work" or "policy".
        ranking.pop("work_policy", None)
        if not ranking:
            return []
        top = sorted(ranking, key=ranking.get, reverse=True)[:3]
        return [self.docs[key] for key in top if ranking[key] >= ranking[top[0]] * 0.48]


@lru_cache(maxsize=7)
def scoped(department):
    return Handbook(department)
