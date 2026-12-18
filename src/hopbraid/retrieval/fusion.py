from collections import Counter
from collections.abc import Sequence

from .catalog import Hit


def fuse(*rankings: Sequence[Hit]) -> list[Hit]:
    """Reciprocal rank fusion. An absent candidate contributes zero."""
    scores = Counter()
    for ranking in rankings:
        seen = set()
        for i, hit in enumerate(ranking, 1):
            if hit.key in seen:
                raise ValueError("duplicate rank")
            seen.add(hit.key)
            scores[hit.key] += 1 / (60 + i)
    return [Hit(k, scores[k]) for k in sorted(scores, key=lambda k: (-scores[k], k))]
