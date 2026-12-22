"""Local synthetic workbench only. Serve a closed set of build assets and one read demo."""

import asyncio
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from hopbraid.demo.studio import clarify, investigate
from hopbraid.runtime.journal import playback

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "workbench/dist"
DB = ROOT / "artifacts/studio.sqlite"


class Handler(BaseHTTPRequestHandler):
    timeout = 5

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
            or self.path != "/api/studio"
            or self.headers.get("X-Hopbraid") != "studio"
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 4096 or self.headers.get("Transfer-Encoding"):
                return self.send_error(413)
            data = json.loads(self.rfile.read(n))
            if not isinstance(data, dict):
                return self.send_error(400)
            if "run" in data:
                if not isinstance(data["run"], str) or not DB.is_file():
                    return self.send_error(400)
                if "answer" in data:
                    rows = clarify(
                        DB, data["run"], data["answer"], actor="local", readers=frozenset({"local"})
                    )
                else:
                    rows = playback(DB, data["run"])
            else:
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
                    )
                )
        except (KeyError, ValueError, RecursionError, PermissionError):
            return self.send_error(400)
        self.reply(json.dumps(rows).encode(), "application/json")


if __name__ == "__main__":
    DB.parent.mkdir(exist_ok=True)
    with HTTPServer(("127.0.0.1", 19485), Handler) as server:
        print("http://127.0.0.1:19485", flush=True)
        server.serve_forever()
