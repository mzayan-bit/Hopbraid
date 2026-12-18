from hopbraid.retrieval.facts import Fact, Rule
from hopbraid.retrieval.producers import expand, missing


def test_bounded_alternatives():
    a, b, c, d = [Fact("ticket", x, "repo") for x in "abcd"]

    def edge(x, y):
        return Rule(frozenset([x]), frozenset([y]))

    rules = {"read": edge(c, d), "loop": edge(c, c), "map": edge(b, c), "lookup": edge(a, b)}
    keys = ["read", "noise", "loop", "map", "lookup"]
    known = frozenset([a])
    assert expand(keys, rules, known, depth=1) == keys
    order = expand(keys, rules, known)
    assert order[:3] == ["read", "map", "lookup"]
    assert missing(order, rules, known, 2)["read"] == [c]
    assert not missing(order, rules, known, 3)["read"]
