from hopbraid.demo.world import fixture
from research.controls import METHODS, decide


def test_hidden_lookup_requires_search_and_budget():
    s = fixture("1C")
    for m in ("typed", "declared", "verify"):
        assert decide(s, [], 46, m, 12).number is None
    assert decide(s, [], 46, "discover", 2).number is None
    d = decide(s, [], 46, "discover", 3)
    assert d.probes == ("search", "resolve") and d.number == 5
    for m in METHODS[1:]:
        assert decide(fixture("1D"), [], 46, m, 12).number is None


def test_provenance_and_conflicts():
    s = fixture("1B")
    prefix = [{"action": "resolve", "result": 5}]
    assert decide(s, prefix, 46, "typed", 12).number is None
    assert decide(s, prefix, 46, "declared", 12).number == 5
    assert decide(s, prefix, 46, "verify", 12).number is None
    assert decide(s, prefix, 5, "verify", 12).probes == ("commit",)
    prefix.append({"action": "commit", "result": 46})
    assert decide(s, prefix, 46, "discover", 12).number is None


def test_first_error_replay():
    import json
    from pathlib import Path

    from research.control_report import evaluate

    rows = json.loads(Path("research/day05/first-error.json").read_text())
    entry = {
        "case": "1C",
        "arm": "docs",
        "calls": 1,
        "result": "unsupported",
        "wrong_records": 1,
        "unjustified_reads": 0,
        "null_reads": 0,
    }
    assert evaluate(entry, rows, "observed")["wrong_records"] == 1
    assert evaluate(entry, rows, "discover")["result"] == "supported"
