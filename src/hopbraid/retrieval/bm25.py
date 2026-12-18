"""Sparse postings for capability text, including snake and camel case symbols."""

import math
import re
from collections import Counter, defaultdict

from .catalog import Hit, validate_query


def terms(text):
    return re.findall(r"[^\W_]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).casefold())


class BM25:
    def __init__(self, documents: dict[str, str]):
        counts = {key: Counter(terms(text)) for key, text in documents.items()}
        n = len(counts)
        total = sum(c.total() for c in counts.values())
        if not total:
            raise ValueError("empty vocabulary")
        df = Counter(t for c in counts.values() for t in c)
        self.postings = defaultdict(list)
        for key, c in counts.items():
            norm = 1.2 * (0.25 + 0.75 * c.total() * n / total)
            for term, f in c.items():
                weight = math.log((n + 1) / (df[term] + 0.5)) * 2.2 * f / (f + norm)
                self.postings[term].append((key, weight))

    def rank(self, query: str) -> list[Hit]:
        validate_query(query)
        scores = Counter()
        for term in sorted(set(terms(query))):
            for key, weight in self.postings.get(term, ()):
                scores[key] += weight
        return [Hit(k, scores[k]) for k in sorted(scores, key=lambda k: (-scores[k], k))]
