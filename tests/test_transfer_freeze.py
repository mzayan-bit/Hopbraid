import json

import pytest

from research.transfer.freeze import bundle, checksum, manifest, verify


def test_integrity_controls(tmp_path):
    raw = bundle(0)
    path = tmp_path / "bundle.json"
    path.write_bytes(raw)
    lock = tmp_path / "manifest.json"
    lock.write_text(json.dumps(manifest(raw)))
    expected = checksum(lock.read_bytes())
    (tmp_path / "manifest.sha256").write_text(expected + "  manifest.json\n")
    assert verify(tmp_path, tmp_path) == expected
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="bundle changed"):
        verify(tmp_path, tmp_path)
    lock.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify(tmp_path, tmp_path)
