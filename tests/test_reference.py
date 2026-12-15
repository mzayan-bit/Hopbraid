import json
from pathlib import Path

WORLD = json.loads(
    (Path(__file__).resolve().parents[1] / "research/fixtures/issue-collision.json").read_text()
)


def lookup(project, local):
    return next(row for row in WORLD["issues"] if (row["project"], row["iid"]) == (project, local))


def test_wrong_lookup_succeeds_but_selects_different_record():
    assert WORLD["synthetic"] is True
    target = WORLD["deployment"]
    correct = lookup(target["project"], 5)
    decoy = lookup(target["project"], target["issue_global_id"])
    assert correct["title"] == decoy["title"]
    assert correct["id"] == target["issue_global_id"] != decoy["id"]
    assert lookup(19, 5)["id"] != correct["id"]


def test_revision_is_an_independent_route():
    matches = [r for r in WORLD["issues"] if r["revision"] == WORLD["deployment"]["revision"]]
    assert matches == [lookup(42, 5)]
