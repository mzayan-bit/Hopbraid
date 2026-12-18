import pytest

from research.retrieval_bench import rank
from research.search_world import QUESTIONS, catalog


def test_snapshot_replay():
    s = catalog()
    data = {
        "snapshot": s.digest,
        "questions": QUESTIONS,
        "vectors": {t.capability_id: [1, 1] for t in s.tools},
        "queries": [[1, 1]] * 8,
    }
    first = rank(data, {})
    assert rank(data, {}) == first
    data["snapshot"] = "stale"
    with pytest.raises(ValueError):
        rank(data, {})
