from hopbraid.retrieval.facts import Fact, Rule, closure


def test_conjunction_and_cycle():
    a, b, c = [Fact("issue", name, "one") for name in "abc"]
    rules = [Rule(frozenset([a, b]), frozenset([c])), Rule(frozenset([c]), frozenset([a]))]
    known = frozenset([b, Fact("issue", "a", "two")])
    assert closure(rules, known) == known
    assert c in closure(rules, known | {a})
