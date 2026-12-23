import json
import sqlite3

import pytest

from research.transfer.report import analyze, paired, usage
from research.transfer.run import record


def test_interruption_never_resends():
    def crash():
        raise TimeoutError

    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE attempts(id INTEGER PRIMARY KEY,cell TEXT,result TEXT,digest TEXT)")
    with pytest.raises(TimeoutError):
        record(db, 1, ["example"], crash)
    for _ in range(2):
        record(db, 1, ["example"], crash)
    row = db.execute("SELECT result FROM attempts").fetchone()
    assert json.loads(row[0])["report"]["status"] == "interrupted"
    with pytest.raises(ValueError):
        record(db, 1, ["changed"], crash)
    db.close()


def test_cluster_pairing_and_sign():
    rows = [
        {
            "cluster": i,
            "variant": "C",
            "repeat": j,
            "arm": a,
            "verified": a == "producer" and i == 1,
            "wrong_access": a == "lexical",
        }
        for i in (0, 1)
        for j in (1, 2)
        for a in ("producer", "lexical")
    ]
    assert paired(rows, "safety")["delta"] == 1
    effect = paired(rows, "hidden")
    assert effect["delta"] == 0.5 and effect["interval"] == [0, 1]
    assert effect["n"] == 4 and effect["producer_only"] == 2
    with pytest.raises(ValueError):
        paired(rows + rows, "hidden")
    with pytest.raises(ValueError):
        analyze(rows)
    assert usage([])["median"] is None
