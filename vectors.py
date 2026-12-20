"""Local latent semantic indexing over the scoped handbook. No model service."""

import re
from collections import Counter

import numpy as np

# Curated alternate phrasings for synthetic handbook concepts.
ALIASES = {
    "leave": "vacation holiday pto break relax unwind",
    "benefits": "dentist optician coverage healthcare",
    "expenses": "refund repayment purchases spending",
    "equipment": "notebook computer peripherals malfunction",
    "learning": "tuition workshops classes upskill skills",
    "hybrid": "telecommuting telework offsite",
    "wellbeing": "workout exercise sports",
    "travel": "airfare lodging",
    "sick": "flu fever illness",
    "backup": "deleted restore",
    "commute": "subway public transit fares",
    "onboarding": "newcomer induction orientation",
    "cafeteria": "eat dining hungry",
    "referral": "recommend colleague friend",
    "parental": "newborn childbirth adoption",
    "rooms": "boardroom conference reservation",
    "security": "scam fraud phishing",
    "printer": "print copier photocopy",
    "mailroom": "packages parcels courier",
    "deploy": "rollout deployment",
    "internal": "switch teams transfer vacancy",
    "mfa": "2fa verification authenticator",
}


class SemanticIndex:
    def __init__(self, rows, stop):
        self.stop = stop
        self.ids = list(rows)
        corpus = [
            self.words(text + " " + ALIASES.get(key, "")) for key, text in rows.items()
        ]
        counts = Counter(w for doc in corpus for w in set(doc))
        self.vocab = {w: i for i, w in enumerate(counts)}
        self.idf = np.log((len(rows) + 1) / (1 + np.array(list(counts.values())))) + 1
        x = np.stack([self.vector(words) for words in corpus])
        # SVD via the small document Gram matrix, dropping low-energy components.
        vals, u = np.linalg.eigh(x @ x.T)
        k = min(36, len(rows))
        self.axes = (u[:, -k:].T @ x) / np.sqrt(np.maximum(vals[-k:, None], 1e-9))
        embedded = x @ self.axes.T
        self.embedded = embedded / np.maximum(
            np.linalg.norm(embedded, axis=1, keepdims=True), 1e-9
        )

    def words(self, s):
        return [w for w in re.findall("[a-z0-9]{2,}", s.lower()) if w not in self.stop]

    def vector(self, words):
        v = np.zeros(len(self.vocab))
        for w in words:
            if w in self.vocab:
                v[self.vocab[w]] += 1
        v = np.log1p(v) * self.idf
        return v / max(np.linalg.norm(v), 1e-9)

    def scores(self, question):
        q = self.vector(self.words(question)) @ self.axes.T
        norm = np.linalg.norm(q)
        if norm < 1e-9:
            return {}
        return dict(zip(self.ids, (self.embedded @ (q / norm)).tolist(), strict=True))
