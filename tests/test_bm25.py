import math

import pytest

from hopbraid.retrieval.bm25 import BM25


def test_postings():
    index = BM25({"b": "getIssue", "a": "get_issue", "c": "read repo"})
    hits = index.rank("issue issue")
    assert [h.key for h in hits] == ["a", "b"]
    assert hits[0].score == pytest.approx(math.log(4 / 2.5))
    assert not index.rank("unseen")
