"""Create once and verify the pilot without calling an agent or inspecting results."""

import argparse
import hashlib
import json
import secrets
from pathlib import Path

from .protocol import DIGEST, assignment, prompt
from .worlds import generate, validate

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "research/transfer"
PRIVATE = ROOT / "artifacts/transfer-v1"
FILES = (
    "research/transfer/PROTOCOL.md",
    "research/transfer/protocol.py",
    "research/transfer/scorer.py",
    "research/transfer/methods.py",
    "research/transfer/receiver.py",
    "research/transfer/worlds.py",
    "research/transfer/freeze.py",
    "src/hopbraid/demo/gateway.py",
    "src/hopbraid/retrieval/bm25.py",
    "src/hopbraid/retrieval/facts.py",
    "src/hopbraid/retrieval/routes.py",
    "src/hopbraid/retrieval/catalog.py",
    "src/hopbraid/contracts/capability.py",
    "src/hopbraid/contracts/base.py",
    "uv.lock",
)


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def bundle(seed):
    worlds = list(generate(seed))
    validate(worlds)
    for world in worlds:
        prompt(world["public"])
    return canonical({"seed": seed, "worlds": worlds, "order": list(assignment())})


def manifest(private):
    return {
        "version": 1,
        "population": 96,
        "episodes": 384,
        "model_digest": DIGEST,
        "bundle": checksum(private),
        "files": {p: checksum((ROOT / p).read_bytes()) for p in FILES},
    }


def create():
    lock = PUBLIC / "manifest.json"
    if lock.exists() or (PUBLIC / "manifest.sha256").exists():
        raise FileExistsError("split already frozen")
    PRIVATE.mkdir(parents=True, mode=0o700, exist_ok=False)
    raw = bundle(secrets.randbits(128))
    with (PRIVATE / "bundle.json").open("xb") as f:
        f.write(raw)
    with lock.open("x") as f:
        f.write(json.dumps(manifest(raw), indent=2, sort_keys=True) + "\n")
    with (PUBLIC / "manifest.sha256").open("x") as f:
        f.write(checksum(lock.read_bytes()) + "  manifest.json\n")


def verify(private=PRIVATE, public=PUBLIC):
    raw = (public / "manifest.json").read_bytes()
    if (public / "manifest.sha256").read_text() != checksum(raw) + "  manifest.json\n":
        raise ValueError("manifest checksum mismatch")
    data = (private / "bundle.json").read_bytes()
    if manifest(data) != json.loads(raw):
        raise ValueError("frozen code or bundle changed")
    if bundle(json.loads(data)["seed"]) != data:
        raise ValueError("regeneration mismatch")
    return checksum(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--create", action="store_true")
    if parser.parse_args().create:
        create()
    print("Verified", verify())
