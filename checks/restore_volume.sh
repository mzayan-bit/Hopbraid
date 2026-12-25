#!/bin/sh
# Dedicated synthetic projects. Keep both volumes for subsequent inspection.
set -eu
umask 077
work=$(mktemp -d "${TMPDIR:-/tmp}/hopbraid-restore-XXXXXXXX")
id=$(basename "$work" | tr '[:upper:]' '[:lower:]')
source_project="$id-source"
target_project="$id-target"
source_stack() { docker compose -p "$source_project" "$@"; }
target_stack() { docker compose -p "$target_project" "$@"; }
printf 'Private receipts in %s\nSource %s\nTarget %s\n' "$work" "$source_project" "$target_project"
trap 'source_stack down; target_stack down' EXIT
source_stack up --build --wait --wait-timeout 90
.venv/bin/python -m checks.review_recovery approve "$work/receipt.json"
source_stack exec -T studio .venv/bin/hopbraid --db artifacts/studio.sqlite backup artifacts/snapshot.sqlite
source_stack cp studio:/app/artifacts/snapshot.sqlite "$work/snapshot.sqlite"
source_stack down
target_stack build
target_stack run --rm -T --no-deps studio .venv/bin/python -c '
import sys
from pathlib import Path
from shutil import copyfileobj
from hopbraid.runtime.snapshot import snapshot

import os
os.umask(0o077)
with Path("artifacts/import.sqlite").open("xb") as f:
    copyfileobj(sys.stdin.buffer,f)
print("Restored journal runs",snapshot(Path("artifacts/import.sqlite"),Path("artifacts/studio.sqlite")))
' < "$work/snapshot.sqlite"
target_stack up --no-build --wait --wait-timeout 90
.venv/bin/python -m checks.review_recovery verify "$work/receipt.json"
target_stack exec -T studio .venv/bin/python -c '
import sqlite3
db=sqlite3.connect("file:artifacts/studio.sqlite?mode=ro",uri=True)
count=db.execute("SELECT count(*) FROM local_followups").fetchone()[0]
if count != 1:
    raise RuntimeError("expected exactly one local record")
print("Verified exactly one local record in the restored volume")
'
