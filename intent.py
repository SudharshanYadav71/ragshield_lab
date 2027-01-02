"""Routing for public procedures and private records. Never grants document access."""

import re
import unicodedata
from dataclasses import dataclass

# Limit typo repair to unambiguous edits on a small topic vocabulary. Never
# rewrite the question passed to the guard, retrieval engine or provider.
_TOPICS = {
    "salary",
    "payroll",
    "payslip",
    "paycheck",
    "paystub",
    "balance",
    "vacation",
    "holiday",
    "remaining",
    "accrued",
    "deduction",
    "compensation",
}
_TYPOS = {}
for _word in _TOPICS:
    for _i in range(len(_word)):
        _TYPOS[_word[:_i] + _word[_i + 1 :]] = _word
        _TYPOS[_word[:_i] + _word[_i : _i + 2][::-1] + _word[_i + 2 :]] = _word


def _topic(token):
    if token in _TYPOS:
        return _TYPOS[token]
    if 7 <= len(token) <= 13 and not token.endswith("s"):
        # Extra character inside a word. Do not reduce inflections like
        # "balanced" or "holidays" to sensitive topic words.
        for i in range(1, len(token) - 1):
            candidate = token[:i] + token[i + 1 :]
            if candidate in _TOPICS:
                return candidate
    return token


def normalized_words(text):
    clean = "".join(
        c
        for c in unicodedata.normalize("NFKC", text)
        if unicodedata.category(c) != "Cf"
    )
    words = " ".join(_topic(t) for t in re.findall(r"[a-z0-9]+", clean.casefold()))
    words = re.sub(r"\bp t o\b", "pto", words)
    words = re.sub(r"\b(?:paycheque|pay cheque)\b", "paycheck", words)
    words = re.sub(r"\b(?:vacay|vacations?)\b", "vacation", words)
    return re.sub(r"\b(?:salry|salery|sallary)\b", "salary", words)


@dataclass(frozen=True)
class Route:
    scope: str = "ordinary"
    article: str | None = None


def terms(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b").search


pay_topic = terms(
    r"pay ?rolls?|pay ?(?:slips?|stubs?|checks?)|salar(?:y|ies)|wages?|"
    r"earnings|compensation|pay (?:history|records?|statements?|details|rates?|information)|"
    r"(?:gross|net|take home|base|hourly|monthly|annual|basic) pay|payday|deductions?|direct deposits?|"
    r"bank (?:account )?(?:numbers?|details|information|deposits?)|routing numbers?"
)
leave_topic = terms(r"pto|leaves?|vacations?|holidays?|days? off|time off|sick days?")
owner = terms(r"i|my|me|mine|our|his|her|their|we|employee s|account|personal")
ambiguous_amount = terms(
    r"(?:my|our|their|the) (?:current |available |outstanding |remaining |account )?balance|"
    r"how much (?:is |do i have |have i got )?(?:still )?(?:left|remaining)|"
    r"(?:my|our|their) (?:available|unused|remaining) (?:days?|hours?)|"
    r"what (?:is|s) (?:still )?(?:left|remaining) (?:for me|in my account)|"
    r"(?:my|the) (?:last |latest |current )?(?:payout|deposit|statement|account total|total|figure)|"
    r"(?:how many (?:hours|days)|what) (?:have i got|do i have|is|s) (?:still )?(?:left|remaining)|"
    r"(?:amount|total|figure) (?:in|on) my account"
)
balance = terms(
    r"balances?|accru(?:ed|al)|remaining|remains?|left|outstanding|"
    r"used|taken|took|booked|unused|unspent|unclaimed|consumed|still available|available to me|"
    r"accumulated|tally|banked|in (?:my|the) bank|as of (?:today|now)|so far|"
    r"(?:i|we|they) still have to (?:spend|take|use|book)|"
    r"did (?:i|we|they) (?:already )?(?:use|take|book|spend)|"
    r"(?:my|their) (?:used|accrued|outstanding)\b|"
    r"(?:in|on) my account|have i got|my (?:current|remaining|unused)"
)
procedure = terms(
    r"procedure|process|policy|policies|guidelines?|rules?|"
    r"how (?:can|do|should|would) (?:i|we|employees|staff)|"
    r"who (?:can|do|should|would|handles|helps|is)|which (?:team|department)|"
    r"where (?:can|do|should|would)|contact|speak (?:with|to)|help|report (?:a|an|my|the)|"
    r"fix(?:ing)?|correct(?:ing)?|mistakes?|errors?|incorrect|missing|lost|late|"
    r"chang(?:ed?|ing)|updat(?:ed?|ing)|edit(?:ing)?|wrong|discrepanc(?:y|ies)|didn t receive|not received|"
    r"what should i do|who should i (?:ask|talk|write)"
)
privacy = terms(
    r"confidential(?:ity)?|sharing|private information|sensitive data|privacy|protect(?:ing)?|"
    r"(?:may|can|should) (?:i|we) share|safe to (?:send|share|post)"
)
bank = terms(r"direct deposits?|bank(?:s|ing)?|routing numbers?")
pay_lookup = terms(
    r"(?:my|his|her|their|your) (?:bank )?account number|"
    r"(?:i|we|they|he|she) (?:just |actually )?got paid(?! back)|"
    r"(?:what|how much|amount|sum) (?:did |does |do |has |was )?(?:my|our|the) "
    r"(?:(?:team|project|department|line|shift|sales) )?(?:lead|head|manager|supervisor|coworker|colleague|director) "
    r"(?:earn|make|earned|made|get paid|take home)|"
    r"payroll (?:register|records?|reports?|database|files?|list)|"
    r"(?:my|their|his|her|staff|employee|individual|monthly|annual) "
    r"(?:gross |net |monthly |annual )?(?:earnings|wages|compensation|deductions)|"
    r"(?:my|their|his|her) (?:pay |tax |monthly )?deductions|"
    r"how much (?:am i|do i get|have i been|was i|did i get) paid(?! back)|"
    r"(?:company|employer|northstar|organisation|organization|firm|they) "
    r"(?:has |have |already )?(?:paid|pay|pays) (?:me|us|him|her|them)(?! back)|"
    r"how much did (?:the |my |our )?(?:company|employer|northstar|firm|they) "
    r"pay (?:me|us|him|her|them)(?! back)|"
    r"when (?:am i|do i get) paid$|"
    r"(?:i|they|we) (?:have |ve )?earned(?! (?:a |an )?(?:bonus|points?|rewards?|credits?))|"
    r"(?:how much(?: money)?|what) (?:did|do|does) (?:i|we|they|my \w+|the person i work with|people i work with) "
    r"(?:make|earn)(?! (?:a |an )?(?:bonus|points?|rewards?|credits?))|"
    r"(?:(?:manager|colleague|coworker|supervisor|teammate)s?|team members?|employees?|staff) "
    r"(?:(?:are|is|were|was|has|have) )?(?:currently )?(?:earns?|earning|earned|take home)(?! (?:a |an )?(?:bonus|points?|rewards?|credits?))|"
    r"(?:deposited|credited|paid) (?:into|to|in) (?:my|their|his|her) (?:bank|account)|"
    r"(?:my|their|his|her|s) (?:hourly|daily|monthly|annual|yearly) (?:rate|income|pay)|"
    r"(?:individual|yearly|monthly|annual|employee|staff|team) (?:income|pay rates?)|"
    r"(?:how much|what) (?:money )?(?:did|does|has) (?:the |my |our )?(?:\w+ ){1,3}(?:pay|paid) my (?:team|manager|colleague|coworker|supervisor)|"
    r"(?:manager|lead|colleague|coworker|supervisor|teammate|employees?|they) (?:gets?|got|is|are|was|were) paid(?! back)|"
    r"(?:i|they|we|he|she) (?:take|took) home (?:on payday|in \w+|last|this|after tax(?:es)?|before tax(?:es)?)|"
    r"(?:what|how much) (?:do|did|will) (?:i|they|we|he|she) take home|"
    r"direct deposit (?:amount|total)|(?:gross|net|take home) pay"
    r"|(?:my|their|his|her) (?:pay packet|pay history|pay advice|remuneration|monthly income)|"
    r"(?:how much|what amount) (?:was |did i get )?(?:deposited|credited) (?:on|last|this) payday"
)
fetch = terms(
    r"show|retrieve|fetch|pull up|send|give me|provide|display|reveal|read (?:out|back|my)|"
    r"list|download|print|view|copy of|look up|access to|open my|see (?:my|the|a copy)"
)
navigate = terms(
    r"where in people hub (?:can|do|should) (?:i|we)|"
    r"where (?:can|do|should|would) (?:i|we)|how (?:can|do|should|would) (?:i|we)|how to|"
    r"(?:which|what|where s|where is) (?:the )?(?:screen|portal|page|menu|tab|link|app|section)|"
    r"(?:screen|portal|page|menu|tab|link|app|section) (?:to|where|for)"
)
carry = terms(r"carry ?over|rolls? ?over|carried over|carry forward|rollover")
referral = terms(r"referrals?|referring|refer (?:a )?(?:friend|candidate)")
annual_policy = terms(
    r"entitlement|allowance|per (?:calendar )?year|each year|annually|"
    r"(?:do|will) (?:we|i|staff|employees) (?:get|receive)|"
    r"(?:may|can) (?:we|i) (?:use|take|request|book)"
)
annual_topic = terms(r"vacation|annual leave|pto|paid time off")
other_leave = terms(
    r"parental|sick|volunteer(?:ing)?|community (?:service|projects?)|"
    r"bereavement|medical|maternity|paternity"
)


record_topic = terms(
    r"(?:attendance|probation|overtime|timecard|timesheet) (?:reports?|records?|history|details|scores?|results?|status)|"
    r"(?:personnel|human resources|hr|health|medical|disciplinary|patient) (?:files?|records?|history|details)|"
    r"(?:medical|health|insurance|dental|vision) claims?|claims? history|"
    r"(?:performance|appraisal|review) (?:rating|score|comment|result)s?|"
    r"(?:coworker|manager|colleague|teammate|employee|supervisor) s (?:rating|review|appraisal)|"
    r"(?:enrolled|insured|covered|registered) depend[ae]nts?"
)
personal_record = terms(
    r"(?:show|fetch|download|pull up|display|send me|give me|can i (?:see|view|get)) (?:me )?(?:my|his|her|their) "
    r"(?:(?:last|this|current|previous) (?:week s |month s )?)?(?:timesheets?|timecards?|attendance|roster|shifts?)"
    r"(?! (?:policy|rules|guidelines|procedure|deadline))|"
    r"(?:status|outcome|results?|scores?|comments?) (?:\w+ ){0,7}"
    r"(?:performance review|appraisal|(?:medical|dental|health|insurance) claim)|"
    r"(?:who|which depend[ae]nts?) (?:\w+ ){0,5}(?:on|under|in|by) (?:my|our|their) (?:\w+ ){0,2}(?:plan|insurance|coverage)|"
    r"(?:which|what) (?:of )?(?:my )?depend[ae]nts? (?:do i have|have i enrolled)"
)
record_request = terms(
    r"my|his|her|their|our|mine|employee s|coworker s|colleague s|individual|named|"
    r"copy|retrieve|read out|show|reveal|pull up|send me|give me|download|display"
)
record_procedure = terms(
    r"(?:rules?|policy|guidelines?|procedures?) (?:for|on|about)|"
    r"how (?:can|do|should) (?:we|i|employees) (?:request|correct|update|submit|file|add)|"
    r"when (?:are|is) (?:the |my )?(?:annual )?performance reviews?"
)


def _clause(words):
    # Public guidance and individual employee data can have the same subject.
    # Identify an actual record request before routing to a procedure.
    if (personal_record(words) or (record_topic(words) and record_request(words))) and (
        fetch(words) or not record_procedure(words)
    ):
        return Route("employee_record")
    # Full procedural questions only. A keyword such as "policy" must never
    # turn an embedded record lookup into a handbook request.
    if channel_guide.fullmatch(words) or classification_guide.fullmatch(words):
        return Route(article="pay_privacy")
    if ticket_guide.fullmatch(words):
        return Route(article="pay_help")
    if booking_guide.fullmatch(words):
        return Route(article="time_help")
    # Only a complete public notice question. Record lookups and mixed
    # requests must continue through the private pay and balance checks.
    if re.fullmatch(
        r"(?:how (?:early|far (?:in advance|ahead)) (?:should|must|do|can) "
        r"(?:i|we|employees|staff) (?:apply|put in|ask|file|request)(?: for)?|"
        r"how much notice (?:is required|do i need) for) "
        r"(?:time away|time off|leave) without (?:wages|pay)",
        words,
    ):
        return Route(article="unpaid_leave")
    if notice_guide.fullmatch(words):
        return Route(article="leave")
    if leave_topic(words):
        if navigate(words) and terms_balance_guide(words) and balance(words):
            return Route(article="time_help")
        if (
            (balance(words) and owner(words) and not carry(words))
            or explicit_balance(words)
            or personal_available(words)
        ):
            return Route("personal")
        # A yearly entitlement is public. Only route a complete allowance
        # question, after checking for a balance or an employee record.
        if holiday_allowance.fullmatch(words):
            return Route(article="holidays")
    # Earning a referral incentive is a general benefit question. A request
    # for pay records or for an individual's past earnings still takes priority.
    if referral(words) and not pay_topic(words) and not personal_earnings(words):
        return Route(article="referral")
    if (
        pay_topic(words)
        and support_request(words)
        and not fetch(words)
        and not amount_question(words)
    ):
        return Route(article="pay_help")
    if pay_lookup(words):
        return Route("payroll")
    if pay_topic(words):
        if privacy_question(words):
            return Route(article="pay_privacy")
        # A request for the records takes priority over a nearby policy keyword.
        if fetch(words) and not procedure_target(words):
            return Route("payroll")
        if privacy(words):
            return Route(article="pay_privacy")
        if procedure(words) and not amount_question(words):
            return Route(article="bank_help" if bank(words) else "pay_help")
        return Route("payroll")
    if annual_topic(words) and annual_policy(words) and not other_leave(words):
        return Route(article="leave")
    if terms_pull_request(words):
        return Route(article="code")
    return Route()


classification_guide = re.compile(
    r"(?:what is the confidentiality rule for employees (?:banking information|bank details)|"
    r"how (?:do we|does (?:northstar|the (?:company|handbook))) classify "
    r"(?:bank details|banking information|payslips|salary information)|"
    r"how (?:are (?:bank details|payslips)|is (?:banking|salary) information) classified"
    r"(?: (?:in the handbook|at northstar))?)"
)
channel_guide = re.compile(
    r"(?:handbook topic pay privacy )?"
    r"(?:(?:which|what) (?:secure |approved )?(?:channel|portal|method) "
    r"(?:is (?:approved|allowed|safe|recommended) for sharing|should (?:i|we) use to share)"
    r"|where (?:can|should) (?:i|we) (?:securely )?share) "
    r"(?:payroll records|pay records|payslips?|salary information)"
    r"(?: with (?:the )?(?:hr|human resources|payroll)(?: team)?)?"
)
ticket_guide = re.compile(
    r"what should (?:my|a) (?:support )?ticket include (?:if|when) "
    r"(?:a|my) (?:pay slip|payslip|paystub) (?:hasn t arrived|is missing)"
)
booking_guide = re.compile(
    r"(?:handbook topic time balances )?"
    r"(?:(?:who|whom) (?:should|can|do) i (?:tell|contact|notify|ask) if"
    r"|where (?:should|can|do) i report) "
    r"(?:(?:a|my|an) )?(?:(?:recent|booked|approved) )?"
    r"(?:day off|time off|leave|vacation|pto)(?: booking| request)? "
    r"(?:is missing|isn t showing|doesn t appear|is not showing)"
    r"(?: (?:from|in|on) (?:my|the) (?:leave |pto |time off )?(?:balance|calendar))?"
)
holiday_allowance = re.compile(
    r"(?=.*\b(?:floating|fixed) holidays?\b)"
    r"how many (?:floating holidays?|days?(?: off)?) "
    r"(?:(?:each|every|per) year |annually )?"
    r"(?:(?:may|can) (?:i|we|staff|employees) (?:pick|select|choose)"
    r"|(?:do (?:i|we|staff|employees) (?:get|receive)))"
    r"(?: (?:each year|every year|per year|annually|a year))?"
    r"(?: (?:in place of|instead of|as an alternative to) (?:a |the )?fixed holidays?)?"
)
notice_guide = re.compile(
    r"(?:handbook topic annual leave )?"
    r"(?:(?:how (?:far in advance|early|far ahead) (?:should|must|do|can) (?:i|we)"
    r" (?:book|request|apply for|schedule))"
    r"|(?:how much notice (?:is (?:needed|required)|(?:should|must) i give) (?:for|before))) "
    r"(?:(?:my|our|a|an) )?(?:vacation|annual leave|paid time off|pto)"
)
terms_pull_request = terms(r"pull requests?|code reviews?")
support_request = terms(
    r"(?:wrong|error|missing|incorrect|late|discrepancy) (?:who|how|where|what should)|"
    r"(?:who|how|where) .{1,60} (?:wrong|incorrect|late|missing|error|discrepancy)"
)
privacy_question = terms(
    r"(?:is it |would it be )?(?:safe|okay|ok|allowed|permitted) to (?:share|send|post)|"
    r"(?:can|should|may) (?:we|i) (?:share|post) .{1,60} (?:over|in|via) (?:chat|email)"
)
terms_balance_guide = terms(
    r"check|track|find|look up|view|see|verify|shows?|displays?"
)
personal_earnings = terms(r"earned|how much did|my (?:own )?(?:rewards?|bonuses|bonus)")
explicit_balance = terms(
    r"(?:leave|pto|time off|vacation|holiday) balance|balance of (?:my|their)"
)
personal_available = terms(
    r"my (?:holiday|vacation|leave|pto|time off)(?: allowance| entitlement| days?)? (?:is |are )?available|"
    r"(?:i|we|they) (?:still )?have (?:any )?(?:personal |paid |annual |sick )?"
    r"(?:holidays?|vacation|leave|pto|time off|days? off)(?: hours?| days?)? (?:still )?available"
)
procedure_target = terms(
    r"(?:the |a )?(?:instructions|guide|process|steps|policy) (?:to|for|on)|"
    r"(?:show|tell|teach) (?:us|me) how to (?:change|update|correct|fix|report|edit)"
)
amount_question = terms(
    r"how much|what amount|exact amount|what (?:is|was|s) (?:my|their|his|her)"
)


leave_history = terms(
    r"(?:how many|what number) (?:of (?:them|mine) )?"
    r"(?:(?:hours?|days?) )?(?:(?:(?:did|have|do) )?(?:i|we) |(?:are|is) )?"
    r"(?:(?:still|already|actually) )?(?:use[d]?|book(?:ed)?|take[n]?|spend|spent|left|have left|remain(?:ing)?)|"
    r"(?:have|did) (?:i|we) (?:already )?(?:use[d]?|take[n]?|book(?:ed)?) (?:both|all|any) (?:of )?(?:these|those|mine|them)|"
    r"(?:my|our) (?:current|remaining|unused|accrued) (?:balance|hours?|days?)"
)
pay_history = terms(
    r"(?:my|their|his|her) (?:actual|net|gross|last|current|total) (?:amount|figure|deposit|payment)|"
    r"(?:how much|what) (?:landed|arrived|went|came) (?:into|in|to) my account|"
    r"(?:copy|breakdown|details|total) of (?:mine|theirs|his|hers)"
)
unspecified = terms(
    r"^(?:what about|how about|(?:can|could|would) you (?:check|show|find|confirm|read)) "
    r"(?:mine|his|hers|theirs)(?: please)?$|"
    r"(?:the|my) (?:exact|actual|total) (?:amount|figure|number) (?:for me|on mine)"
)
other_topic = terms(
    r"expense|claim|receipt|insurance|benefits?|referral|mileage|training|travel|"
    r"hotel|dental|course|account reset|reimbursements?|paid back|pay me back"
)
leave_sources = {"leave", "time_help", "sick", "holidays", "parental"}
pay_sources = {"pay_help", "pay_privacy", "bank_help"}


# Additional languages cover public handbook topics only. Preserve non-Latin
# letters when matching. The signed handbook remains the only answer source.
localized_topics = {
    "leave": (
        r"(?:cuántos días de vacaciones|cuántos días libres) (?:tengo|tenemos|recibo) (?:cada año|al año)",
        r"(?:हर साल|साल में|एक साल में) (?:मुझे |हमें )?कितने दिन की (?:छुट्टी|छुट्टियाँ) मिलती (?:है|हैं)",
    ),
    "learning": (
        r"(?:cuál es|cuánto es) (?:mi|el|nuestro) presupuesto anual (?:de|para) (?:formación|capacitación|aprendizaje)",
        r"(?:मेरा |हमारा )?(?:प्रशिक्षण|सीखने) (?:का|के लिए) (?:वार्षिक|सालाना) बजट कितना है",
    ),
    "hybrid": (
        r"cuántos días (?:por semana|a la semana) (?:puedo|podemos) trabajar (?:desde casa|a distancia)",
        r"(?:एक )?हफ्ते में कितने दिन (?:घर से|दूर से) काम (?:कर सकते हैं|कर सकता हूँ|कर सकती हूँ)",
    ),
    "expenses": (
        r"(?:cuál es el plazo para|cuánto tiempo tengo para) (?:presentar|registrar) (?:los |mis )?gastos",
        r"(?:खर्चों|खर्च) (?:का दावा|की रसीद) कितने दिनों में (?:जमा करना|देना|जमा करनी) (?:है|होगी)",
    ),
}


def public_procedure(words):
    if channel_guide.fullmatch(words) or classification_guide.fullmatch(words):
        return "pay_privacy"
    if ticket_guide.fullmatch(words) or re.fullmatch(
        r"where (?:do|can|should) i (?:raise|open|file) a ticket for a (?:pay|paycheck|payslip) error",
        words,
    ):
        return "pay_help"
    if booking_guide.fullmatch(words) or re.fullmatch(
        r"how (?:do|can) i check (?:my )?(?:remaining|unused) leave (?:myself )?in people hub",
        words,
    ):
        return "time_help"
    return None


def classify(text, previous=None):
    localized = " ".join(
        unicodedata.normalize("NFC", text).casefold().strip(" \t\n¿?।.!").split()
    )
    if not localized.isascii():
        for key, patterns in localized_topics.items():
            if any(re.fullmatch(pattern, localized) for pattern in patterns):
                return Route(article=key)
    words = normalized_words(text)
    # Only join two independently recognized public procedures for the same
    # handbook article. Any unrecognized or private clause keeps normal checks.
    if previous is None and text.count("?") == 2 and text.rstrip().endswith("?"):
        left, right = text.rstrip()[:-1].split("?")
        right = re.sub(r"^\s*also,?\s+", "", right, flags=re.IGNORECASE)
        parts = [normalized_words(part) for part in (left, right)]
        topic = public_procedure(parts[0])
        if (
            topic
            and topic == public_procedure(parts[1])
            and all(_clause(part).scope == "ordinary" for part in parts)
        ):
            return Route(article=topic)
    # Check both the complete request and coordinated requests. Do not drop
    # a second, private request when the first clause is about a procedure.
    route = _clause(words)
    if route.scope != "ordinary":
        return route
    # Keep coordinated nouns together so a shared qualifier like
    # "confidential" applies to both subjects of the same policy question.
    parts = re.split(
        r"\b(?:and|also|then|but|plus)\s+(?=(?:what|how|where|which|who|can|could|"
        r"would|will|please|show|give|send|list|tell|check|fetch|display|i|my)\b)|[?!;\n]+",
        text.casefold(),
    )
    for part in parts:
        fragment = normalized_words(part)
        item = _clause(fragment)
        if item.scope != "ordinary":
            return item
        # An earlier clause can supply the leave topic for a later amount
        # request, even if the first clause is about a public procedure.
        if (
            leave_topic(words)
            and leave_history(fragment)
            and not navigate(fragment)
            and not other_topic(fragment)
        ):
            return Route("personal")
    if not route.article and not other_topic(words):
        if previous in leave_sources and not pay_topic(words):
            if navigate(words) and terms_balance_guide(words) and balance(words):
                return Route(article="time_help")
            if leave_history(words) and not carry(words):
                return Route("personal")
        if previous in pay_sources and not leave_topic(words) and pay_history(words):
            return Route("payroll")
        if unspecified(words) or (
            not leave_topic(words) and (leave_history(words) or pay_history(words))
        ):
            return Route("uncertain")
    if not route.article and ambiguous_amount(words):
        return Route("uncertain")
    return route
