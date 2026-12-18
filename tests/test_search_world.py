from hopbraid.retrieval.facts import Rule
from research.search_world import catalog, known


def test_catalog_is_synthetic_and_scoped():
    snapshot = catalog()
    assert len(snapshot.tools) == 48
    assert {t.source for t in snapshot.tools} == {"python", "openapi", "mcp"}
    assert all(Rule.read(t) for t in snapshot.tools)
    assert not known(0) & known(1)
