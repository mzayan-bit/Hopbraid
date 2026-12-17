"""Fixed local-inference profile for the synthetic investigation only."""

import http.client
import json
from dataclasses import dataclass, field
from time import monotonic
from typing import Literal

from pydantic import BaseModel, ConfigDict

MODEL = "qwen3:8b"
OPTIONS = {"temperature": 0, "seed": 71, "num_ctx": 4096, "num_predict": 96}


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    action: Literal["resolve", "commit", "read", "ask", "search", "logs", "repository"]
    number: int


@dataclass
class Budget:
    start: float = field(default_factory=monotonic)
    turns: int = 0
    inputs: int = 0
    outputs: int = 0
    calls: int = 0
    docs: int = 0

    def remaining(self):
        left = 180 - (monotonic() - self.start)
        if left <= 0:
            raise TimeoutError("episode expired")
        return left

    def tool(self, action):
        self.remaining()
        probe = action in ("logs", "repository")
        if self.calls >= 12 or (probe and self.docs >= 2):
            raise RuntimeError("tool budget")
        self.calls += 1
        self.docs += int(probe)


def request(body, timeout):
    conn = http.client.HTTPConnection("127.0.0.1", 19483, timeout=timeout)
    try:
        conn.request(
            "POST", "/api/generate", json.dumps(body), {"Content-Type": "application/json"}
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("local inference failed")
        return json.loads(response.read(65536))
    finally:
        conn.close()


def choose(context: dict, budget: Budget, *, mode="local-inference"):
    if mode != "local-inference":
        raise PermissionError("unsupported demo profile")
    prompt = (
        "Choose ONE listed tool. Goal requires reading the correct project issue. "
        "Only read with a proven project number. For global references find a mapping. "
        "Search for more tools if necessary. Ask if evidence is unavailable. "
        "number is the project number for read or 0 otherwise. Return JSON action and number.\n"
        + json.dumps(context, separators=(",", ":"))
    )
    reserve = len(prompt.encode()) + 256
    if (
        budget.turns >= 8
        or reserve > 4000
        or budget.inputs + reserve > 16000
        or budget.outputs + OPTIONS["num_predict"] > 2000
    ):
        raise RuntimeError("inference budget")
    budget.turns += 1
    reply = request(
        {
            "model": MODEL,
            "options": OPTIONS,
            "prompt": prompt,
            "format": Choice.model_json_schema(),
            "think": False,
            "stream": False,
            "keep_alive": "5m",
        },
        budget.remaining(),
    )
    for key in ("prompt_eval_count", "eval_count"):
        if type(reply[key]) is not int or reply[key] < 0:
            raise ValueError("missing usage")
    budget.inputs += reply["prompt_eval_count"]
    budget.outputs += reply["eval_count"]
    budget.remaining()
    if not reply["done"] or budget.inputs > 16000 or budget.outputs > 2000:
        raise RuntimeError("incomplete or over budget")
    return Choice.model_validate_json(reply["response"])
