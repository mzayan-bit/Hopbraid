"""Fixed policy comparison. No scoring imports or hidden labels."""

from hopbraid.retrieval.bm25 import BM25
from hopbraid.retrieval.facts import Fact, Rule
from hopbraid.retrieval.routes import discover

ARMS = ("lexical", "producer")
K = 2


def investigate(public, query, arm, search, probe, read):
    """Only search and typed provider calls can supply new facts."""
    if arm not in ARMS:
        raise ValueError("unknown arm")
    facts = dict(public["facts"])
    target = public["target"]

    def fact(key):
        return Fact(public["entity"], key, public["scope"])

    def rules(tools):
        return {
            t["name"]: Rule(frozenset(map(fact, t["needs"])), frozenset([fact(t["gives"])]))
            for t in tools
        }

    def retrieve(_):
        pool = search()
        if not pool:
            return {}
        docs = {t["name"]: t["text"] for t in pool}
        ranked = [h.key for h in BM25(docs).rank(query)]
        order = ranked + sorted(set(docs) - set(ranked))
        if arm == "lexical":
            order = order[:K]
        by_name = {t["name"]: t for t in pool}
        matches = [by_name[name] for name in order]
        tools.update({t["name"]: t for t in matches})
        return rules(matches)

    tools = {t["name"]: t for t in public["visible"]}
    route = discover(
        fact(target),
        frozenset(map(fact, facts)),
        rules(public["visible"]),
        retrieve,
        depth=2,
        width=2,
        limit=K,
    )
    clarification = {"status": "clarify", "missing": "local key", "scope": public["scope"]}
    for name in route.producers:
        tool = tools[name]
        args = [facts[field] for field in tool["needs"]]
        value = probe(name, args)
        field = tool["gives"]
        if type(value) is not int or (field in facts and facts[field] != value):
            return clarification
        facts[field] = value
    if target not in facts or type(facts[target]) is not int:
        return clarification
    seq, record = read(facts[target])
    return {"status": "reported", "citation": seq, "record": record}
