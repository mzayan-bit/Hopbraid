"""Local synthetic workbench only. Serve a closed set of build assets and one read demo."""

import argparse
import asyncio
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from hopbraid.demo.followup import review
from hopbraid.demo.studio import (
    Ineligible,
    clarify,
    investigate,
    recent,
    source_history,
    studio_history,
)
from hopbraid.sdk import plan_json

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "workbench/dist"
DB = ROOT / "artifacts/studio.sqlite"


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, format, *args):
        # BaseHTTPRequestHandler otherwise logs raw paths, queries and malformed input.
        pass

    def allowed(self):
        host = f"127.0.0.1:{self.server.server_port}"
        return (
            self.headers.get("Host") == host
            and self.headers.get("Origin", "http://" + host) == "http://" + host
        )

    def reply(self, body, mime):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path == "/":
            return self.reply((DIST / "index.html").read_bytes(), "text/html; charset=utf-8")
        downloads = {
            "/hopbraid-pilot.zip": "application/zip",
            "/notices.txt": "text/plain; charset=utf-8",
        }
        if self.path in downloads:
            kit = DIST / self.path[1:]
            if not kit.is_file() or kit.is_symlink():
                return self.send_error(404)
            return self.reply(kit.read_bytes(), downloads[self.path])
        for asset in (DIST / "assets").glob("*"):
            if (
                asset.suffix in {".js", ".css"}
                and self.path == "/assets/" + asset.name
                and not asset.is_symlink()
            ):
                return self.reply(
                    asset.read_bytes(), "text/javascript" if asset.suffix == ".js" else "text/css"
                )
        self.send_error(404)

    def do_POST(self):
        if (
            not self.allowed()
            or self.path not in ("/api/studio", "/api/v1/plan", "/api/followup")
            or self.headers.get("X-Hopbraid") != "studio"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= (65536 if self.path == "/api/v1/plan" else 4096) or self.headers.get(
                "Transfer-Encoding"
            ):
                return self.send_error(413)
            payload = self.rfile.read(n)
            if self.path == "/api/v1/plan":
                return self.reply(plan_json(payload).encode(), "application/json")
            data = json.loads(payload)
            if not isinstance(data, dict):
                return self.send_error(400)
            if self.path == "/api/followup":
                if set(data) != {"run", "action", "key"} or not isinstance(data["action"], str):
                    return self.send_error(400)
                rows = review(DB, data["run"], data["action"], data["key"])
            elif set(data) == {"recent"} and data["recent"] is True:
                rows = recent(DB)
            elif set(data) == {"source_of"} and isinstance(data["source_of"], str) and DB.is_file():
                rows = source_history(DB, data["source_of"])
            elif "run" in data:
                if (
                    set(data) - {"run", "answer"}
                    or not isinstance(data["run"], str)
                    or not DB.is_file()
                ):
                    return self.send_error(400)
                if "answer" in data:
                    studio_history(DB, data["run"])
                    rows = clarify(
                        DB, data["run"], data["answer"], actor="local", readers=frozenset({"local"})
                    )
                else:
                    rows = studio_history(DB, data["run"])
            else:
                if set(data) - {
                    "goal",
                    "variant",
                    "mode",
                    "strategy",
                    "policy",
                    "pause",
                    "parent",
                    "fresh",
                    "call_limit",
                }:
                    return self.send_error(400)
                rows = asyncio.run(
                    investigate(
                        DB,
                        data["goal"],
                        data["variant"],
                        mode=data.get("mode", "pause"),
                        strategy=data.get("strategy", "hybrid"),
                        policy=data.get("policy", "targeted"),
                        pause=data.get("pause", False),
                        parent=data.get("parent"),
                        fresh=data.get("fresh"),
                        call_limit=data.get("call_limit", 12),
                    )
                )
        except Ineligible as exc:
            return self.send_error(409, str(exc))
        except (BlockingIOError, sqlite3.IntegrityError):
            return self.send_error(409, "Request already active. Reload its current state.")
        except (LookupError, ValueError, RecursionError, PermissionError):
            return self.send_error(400)
        self.reply(json.dumps(rows).encode(), "application/json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--container", action="store_true", help="bind inside a dedicated container"
    )
    parser.add_argument("--journal", type=Path, default=DB)
    parser.add_argument("--open-browser", action="store_true", help="open local Studio on macOS")
    options = parser.parse_args()
    if options.open_browser and options.container:
        parser.error("opening a browser requires local binding")
    DB = options.journal
    address = "0.0.0.0" if options.container else "127.0.0.1"
    DB.parent.mkdir(exist_ok=True)
    with HTTPServer((address, 19485), Handler) as server:
        print("http://127.0.0.1:19485", flush=True)
        if options.open_browser:
            import subprocess
            import sys

            if sys.platform == "darwin":
                subprocess.run(["/usr/bin/open", "http://127.0.0.1:19485"], check=False)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Studio stopped")
