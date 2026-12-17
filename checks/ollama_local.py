"""Local protocol smoke test. No model downloads or hosted fallbacks."""

import argparse
import http.client
import json
import math
import os
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    project: int


def request(endpoint: str, body: dict | None = None) -> dict:
    conn = http.client.HTTPConnection("127.0.0.1", 19483, timeout=120)
    try:
        conn.request(
            "GET" if body is None else "POST",
            "/api/" + endpoint,
            None if body is None else json.dumps(body),
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        result = json.load(response)
        if response.status != 200:
            raise RuntimeError(result.get("error", response.status))
        return result
    finally:
        conn.close()


def check() -> None:
    model = "qwen3:8b"
    installed = {m["name"]: m["digest"] for m in request("tags")["models"]}
    if model not in installed:
        raise RuntimeError("Install qwen3:8b locally before running this optional check")
    settings = {"model": model, "keep_alive": 0, "options": {"num_ctx": 2048, "temperature": 0}}
    result = request(
        "generate",
        {
            **settings,
            "stream": False,
            "think": False,
            "prompt": "Return the project number 42 in the project field.",
            "format": Answer.model_json_schema(),
        },
    )
    if not result["done"] or Answer.model_validate_json(result["response"]).project != 42:
        raise ValueError("unexpected structured answer")
    print("Structured generation verified", installed[model])


def check_embedding() -> None:
    model = "all-minilm:latest"
    installed = {m["name"]: m["digest"] for m in request("tags")["models"]}
    if model not in installed:
        raise RuntimeError("Install all-minilm:latest locally before running this optional check")
    print("Embedding model", installed[model])
    vector = request("embed", {"model": model, "keep_alive": 0, "input": "Get the project record"})[
        "embeddings"
    ][0]
    if not vector or not all(math.isfinite(v) for v in vector) or not any(vector):
        raise ValueError("invalid embedding")
    print("Finite embedding dimensions", len(vector))


@contextmanager
def server():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 19483))
    models = os.getenv("OLLAMA_MODELS", str(Path.home() / ".ollama/models"))
    with tempfile.TemporaryDirectory() as home:
        env = {
            "PATH": os.environ["PATH"],
            "HOME": home,
            "OLLAMA_MODELS": models,
            "OLLAMA_HOST": "127.0.0.1:19483",
            "OLLAMA_NOPRUNE": "1",
            "OLLAMA_NO_CLOUD": "1",
        }
        with subprocess.Popen(
            ["ollama", "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        ) as process:
            try:
                for _ in range(60):
                    if process.poll() is not None:
                        raise RuntimeError("local server failed to start")
                    try:
                        print("Ollama", request("version")["version"])
                        break
                    except ConnectionRefusedError:
                        time.sleep(0.25)
                else:
                    raise TimeoutError("local server did not become ready")
                yield process
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["generate", "embed"])
    args = parser.parse_args()
    with server():
        (check_embedding if args.mode == "embed" else check)()
