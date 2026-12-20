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
}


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

    def search(self, question):
        if (
            question.strip().casefold().strip(" ?.!").removeprefix("tell me about ")
            in self.excluded_titles
        ):
            return []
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
