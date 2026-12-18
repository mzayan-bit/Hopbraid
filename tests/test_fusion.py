import pytest

from hopbraid.retrieval.catalog import Hit
from hopbraid.retrieval.fusion import fuse


def test_scale_independence():
    a, b = Hit("a", 10000), Hit("b", -10)
    assert fuse([a, b], [b]) == [Hit("b", 1 / 61 + 1 / 62), Hit("a", 1 / 61)]
    with pytest.raises(ValueError):
        fuse([a, a])
