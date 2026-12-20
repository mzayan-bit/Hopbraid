"""Independent synthetic provider. Own database, commit boundary and receipt lookup."""

import json
import sqlite3
import sys
from contextlib import closing
from hashlib import sha256
from pathlib import Path


def process(path: Path, request: dict):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS issues(
                id INTEGER PRIMARY KEY,token TEXT UNIQUE NOT NULL,
                body_hash TEXT NOT NULL,title TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sends(token TEXT NOT NULL);
        """)
        if request["action"] == "counts":
            return {
                "sends": db.execute("SELECT count(*) FROM sends").fetchone()[0],
                "effects": db.execute("SELECT count(*) FROM issues").fetchone()[0],
            }
        token = request["token"]
        if request["action"] == "create":
            raw = request["body"]
            body = json.loads(raw)
            if set(body) != {"title"} or not isinstance(body["title"], str):
                raise ValueError("invalid synthetic issue")
            fingerprint = sha256(raw.encode()).hexdigest()
            db.execute("BEGIN IMMEDIATE")
            db.execute("INSERT INTO sends VALUES(?)", (token,))
            db.execute(
                "INSERT INTO issues(token,body_hash,title) VALUES(?,?,?) ON CONFLICT(token) DO NOTHING",
                (token, fingerprint, body["title"]),
            )
        elif request["action"] != "lookup":
            raise ValueError("unknown action")
        row = db.execute("SELECT id,body_hash FROM issues WHERE token=?", (token,)).fetchone()
        if not row:
            return None
        if request["action"] == "create" and row[1] != fingerprint:
            return {"error": "key conflict"}
        return {
            "operation_key": token,
            "arguments_digest": row[1],
            "provider_id": f"issue-{row[0]}",
        }


if __name__ == "__main__":
    print(json.dumps(process(Path(sys.argv[1]), json.load(sys.stdin))), flush=True)
