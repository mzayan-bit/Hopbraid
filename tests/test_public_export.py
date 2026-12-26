import io
import subprocess
import sys
from zipfile import ZipFile

import pytest

from research.transfer.export import bundle
from research.transfer.protocol import BOOTSTRAP_SEED
from research.transfer.public_stats import BOOTSTRAP_SEED as PUBLIC_SEED
from research.transfer.public_stats import verify


def test_reproduce_from_public_files_only(tmp_path):
    assert BOOTSTRAP_SEED == PUBLIC_SEED
    raw = bundle()
    assert raw == bundle()
    with ZipFile(io.BytesIO(raw)) as archive:
        assert sorted(archive.namelist()) == [
            "PROTOCOL.md",
            "README.txt",
            "estimates.csv",
            "manifest.json",
            "pilot.json",
            "verify.py",
        ]
        archive.extractall(tmp_path)
    table = subprocess.check_output([sys.executable, "-I", "-S", "verify.py"], cwd=tmp_path)
    assert table == (tmp_path / "estimates.csv").read_bytes()
    assert b"all,solvable,144,24,140,140," in table
    for name in ("estimates.csv", "PROTOCOL.md", "manifest.json", "pilot.json"):
        target = tmp_path / name
        original = target.read_bytes()
        target.write_bytes(original + b" ")
        with pytest.raises(ValueError):
            verify(tmp_path)
        target.write_bytes(original)


def test_exception_review_matches_frozen_rows():
    import json

    from research.transfer.report import DEST

    report = json.loads(DEST.read_bytes())
    trials = report["trials"]
    failed = [r for r in trials if r["terminal"] == "failed"]
    assert [r["id"] for r in failed] == list(range(179, 191))
    assert all(
        (r["cluster"], r["family"], r["shape"], r["error"])
        == (10, "calendar", "chain", "ValidationError")
        for r in failed
    )
    assert [r for r in trials if r["outputs"] == 96] == failed
    assert all(
        r["outputs"] == 29 and r["terminal"] == "reported"
        for r in trials
        if r["cluster"] == 10 and r["variant"] == "A"
    )
    differences = [
        (a["id"], b["id"])
        for a, b in zip(trials[::2], trials[1::2], strict=True)
        if a["variant"] == "D" and a["clarified"] != b["clarified"]
    ]
    assert differences == [(119, 120)]
    assert trials[118]["terminal"] == "interrupted" and trials[119]["clarified"]
