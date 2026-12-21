"""Local full-text search. Only server-authorized passages enter the index."""

import hashlib
import json
import re
import sqlite3
from functools import lru_cache
from pathlib import Path

from embeddings import encoder
from vectors import SemanticIndex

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
    r"(?:how much|how many)(?: (?:days|is it|can i claim|do i get))?"
    r")"
)


def is_follow_up(question):
    return (
        FOLLOW_UP.fullmatch(" ".join(re.findall(r"[a-z0-9]+", question.lower())))
        is not None
    )


def handbook_hint(question):
    """Give scope guidance based on the question alone, never on hidden titles."""
    words = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
    if re.search(
        r"\b(?:pay ?rolls?|pay ?slips?|pay ?stubs?|salar(?:y|ies)|paychecks?|"
        r"bank account (?:numbers?|details)|(?:how much|when) (?:am i|get|do i get) paid$)\b",
        words,
    ):
        return (
            "I can’t show payroll or individual pay records in this chat. "
            "For a question about your own pay, contact your HR or payroll team."
        )
    if re.search(
        r"\b(?:my (?:current |remaining )?(?:leave|pto|vacation) balance|how (?:many|much) (?:leave |vacation |pto )?days? do i have left)\b",
        words,
    ):
        return "I can explain the leave policy, but I can’t see your personal balance. Ask HR for your remaining days."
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
        self.docs = {}
        self.excluded_titles = set()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute(
            "create virtual table library using fts5(id UNINDEXED,title,tags,body, tokenize='porter unicode61')"
        )
        for key, section, title, tags, text, *roles in json.loads(
            Path(__file__).with_name("handbook.json").read_text(encoding="utf8")
        ):
            required = roles or ["employee"]
            if not set(required).issubset(self.identity["roles"]):
                self.excluded_titles.add(title.casefold())
                continue
            descriptions[key] = title + " " + title + " " + tags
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
        self.semantic = SemanticIndex(descriptions, STOP)
        self.encoder = encoder()
        self.ids = list(self.docs)
        if self.encoder:
            self.matrix = self.encoder.encode(
                [d["source"] + ". " + d["text"] for d in self.docs.values()]
            )

    def search(self, question, previous_source=None):
        # A generic word such as "access" must not route a request for an
        # unavailable article to an unrelated account recovery procedure.
        normalized = " ".join(re.findall(r"[a-z0-9]+", question.casefold()))
        if handbook_hint(question) or any(
            f" {title} " in f" {normalized} " for title in self.excluded_titles
        ):
            return []
        if is_follow_up(question):
            # An ID is a hint, never a grant. Resolve it only in this user's index.
            return [self.docs[previous_source]] if previous_source in self.docs else []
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
        if not ranking:
            return []
        top = sorted(ranking, key=ranking.get, reverse=True)[:3]
        return [self.docs[key] for key in top if ranking[key] >= ranking[top[0]] * 0.48]


@lru_cache(maxsize=7)
def scoped(department):
    return Handbook(department)
