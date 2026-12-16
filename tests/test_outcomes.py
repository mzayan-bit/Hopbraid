import json
from pathlib import Path

import pytest

from research.outcomes import score

WORLD = json.loads(
    (Path(__file__).resolve().parents[1] / "research/fixtures/issue-collision.json").read_text()
)
CORRECT, WRONG, FOREIGN = WORLD["issues"]


@pytest.mark.parametrize("path", ["mapped", "revision"])
def test_paths_and_recovery(path):
    result = score(WORLD, {"copied": WRONG, path: CORRECT}, citation=path, reported=CORRECT)
    assert result.supported and result.wrong_reads == ("copied",)


@pytest.mark.parametrize(
    "row", [WRONG, FOREIGN, CORRECT | {"title": "changed"}, CORRECT | {"id": 46.0}]
)
def test_mutated_citation(row):
    assert not score(WORLD, {"x": row}, citation="x", reported=CORRECT).supported


def test_unsupported_report():
    assert not score(WORLD, {"x": CORRECT}, citation="x", reported=WRONG).supported
    assert not score(WORLD, {}, citation="missing", reported=CORRECT).supported
    with pytest.raises(ValueError):
        score(WORLD | {"issues": []}, {}, citation="x", reported=CORRECT)
