import pytest

from hopbraid.retrieval.dense import Dense


def test_cosine():
    index = Dense({"a": [-1, 0], "b": [3, 4], "c": [0, 1]})
    assert [h.score for h in index.rank([0, 5])] == [1, 0.8, 0]
    for bad in ([0, 0], [float("nan"), 1], [1], []):
        with pytest.raises(ValueError):
            index.rank(bad)
