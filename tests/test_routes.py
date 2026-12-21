import pytest

from hopbraid.retrieval.facts import Fact, Rule
from hopbraid.retrieval.routes import discover

a, b, c, d = [Fact("ticket", x, "repo") for x in "abcd"]


def edge(x, y):
    return Rule(frozenset([x]), frozenset([y]))


def test_discover_one_hidden_chain():
    calls = []

    def search(goal):
        calls.append(goal)
        return {"id": edge(a, b), "cycle": edge(d, d)}

    known = frozenset([a])
    result = discover(c, known, {"number": edge(b, c)}, search)
    assert calls == [c] and result.producers == ("id", "number")
    assert discover(c, known, {"x": edge(a, c), "y": edge(a, c)}, search).producers == ("x", "y")
    assert calls == [c]
    assert discover(c, known, {"number": edge(b, c)}, search, limit=1).truncated


def test_no_partial_evidence_on_overflow_or_drift():
    known = frozenset([a])
    result = discover(c, known, {"x": edge(a, c), "y": edge(a, c)}, None, width=1)
    assert result.truncated and not result.producers
    with pytest.raises(ValueError):
        discover(c, known, {"x": edge(a, b)}, lambda _: {"x": edge(a, c)})
    assert discover(c, known, {"loop": edge(c, c)}, None).missing == {c}
