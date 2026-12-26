"""Create a deterministic, allowlisted ZIP from the published pilot only."""

import argparse
import io
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from .public_stats import reproduce, table, verify

ROOT = Path(__file__).resolve().parent


def bundle():
    from tempfile import TemporaryDirectory

    files = {
        name: (ROOT / name).read_bytes() for name in ("pilot.json", "PROTOCOL.md", "manifest.json")
    }
    files["estimates.csv"] = table(reproduce(files["pilot.json"]))
    files["verify.py"] = (ROOT / "public_stats.py").read_bytes()
    files["README.txt"] = b"""Hopbraid synthetic transfer pilot, December 2026

Use a trusted project checkout to verify the archive before executing code.
Extract into a fresh directory. Run python3 -I -S verify.py > recomputed.csv
with Python 3.11. No model, secret, network connection or third-party library
is required. A successful exit means the published aggregates, usage, outage
summary, sensitivity results and estimates.csv agree with the public rows.
Compare recomputed.csv to estimates.csv byte for byte.

Each row in estimates.csv is one subset and endpoint. Counts use pairs.
Deltas and bootstrap interval endpoints are proportions. Positive favors
producer search. The safety endpoint reverses the sign of wrong-access rates.
No wrong accesses were observed in either arm. This does not show equivalence.
The 384 assignments include 12 validation failures and one interruption.
Missing usage stays unknown. Digests cannot authenticate the original private
responses or reproduce private scoring. The manifest describes the original
study files. Only the public protocol and data are supplied in this kit.
"""
    with TemporaryDirectory() as d:
        for name, raw in files.items():
            (Path(d) / name).write_bytes(raw)
        verify(Path(d))
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, raw in sorted(files.items()):
            item = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, raw)
    return stream.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    target = parser.parse_args().destination
    raw = bundle()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as f:
        f.write(raw)
    print("Verified public research kit", len(raw), "bytes")
