"""Exact cosine search over caller-provided local embeddings."""

from collections.abc import Sequence
from math import fsum, hypot, isfinite

from .catalog import Hit


def unit(vector: Sequence[float]):
    if not 1 <= len(vector) <= 4096:
        raise ValueError("invalid dimension")
    norm = hypot(*vector)
    if not norm or not isfinite(norm):
        raise ValueError("invalid norm")
    return tuple(v / norm for v in vector)


class Dense:
    def __init__(self, vectors: dict[str, Sequence[float]]):
        self.index = {key: unit(vec) for key, vec in vectors.items()}
        if len({len(v) for v in self.index.values()}) != 1:
            raise ValueError("expected uniform vectors")

    def rank(self, query: Sequence[float]) -> list[Hit]:
        q = unit(query)
        hits = [
            Hit(key, fsum(x * y for x, y in zip(q, vec, strict=True)))
            for key, vec in self.index.items()
        ]
        return sorted(hits, key=lambda h: (-h.score, h.key))
