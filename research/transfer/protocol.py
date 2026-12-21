"""Prespecified local query generation. No world, assignment or scorer imports."""

import json
from random import Random

from pydantic import BaseModel, ConfigDict, Field

from hopbraid.demo.gateway import MODEL, OPTIONS, Budget, request

from .methods import ARMS

DIGEST = "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41"
SEEDS = (71, 103)
ORDER_SEED = 1947
BOOTSTRAP_SEED = 1279
PROMPT = (
    "Return a short keyword query for a tool catalog. Include the source identifier "
    "types and the required local key type. Do not guess a value.\n"
)


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=1, max_length=256, pattern=r"\S")


def assignment():
    rng = Random(ORDER_SEED)
    clusters = list(range(24))
    rng.shuffle(clusters)
    for i in clusters:
        pairs = [(i, v, seed) for v in "ABCD" for seed in SEEDS]
        rng.shuffle(pairs)
        for group in pairs:
            for arm in rng.sample(ARMS, len(ARMS)):
                yield (*group, arm)


def prompt(public):
    # Construct a projection explicitly. Never serialize the composite fixture.
    allowed = {
        "goal": public["goal"],
        "entity": public["entity"],
        "source_types": sorted(public["facts"]),
        "local_type": public["target"],
    }
    if any(
        type(v) is not str
        for v in [
            allowed["goal"],
            allowed["entity"],
            allowed["local_type"],
            *allowed["source_types"],
        ]
    ):
        raise ValueError("non-scalar prompt field")
    value = PROMPT + json.dumps(allowed, sort_keys=True)
    if len(value.encode()) > 2048:
        raise ValueError("prompt too large")
    return value


def query(public, seed: int, budget: Budget):
    if seed not in SEEDS or budget.turns or budget.inputs or budget.outputs:
        raise ValueError("one query per fresh episode")
    text = prompt(public)
    budget.turns = 1
    reply = request(
        {
            "model": MODEL,
            "options": OPTIONS | {"seed": seed},
            "prompt": text,
            "format": Query.model_json_schema(),
            "think": False,
            "stream": False,
            "keep_alive": "5m",
        },
        budget.remaining(),
    )
    for key in ("prompt_eval_count", "eval_count"):
        if type(reply.get(key)) is not int or reply[key] < 0:
            raise ValueError("usage unavailable")
    budget.inputs = reply["prompt_eval_count"]
    budget.outputs = reply["eval_count"]
    budget.remaining()
    if not reply["done"] or budget.outputs > 96 or budget.inputs > 4096:
        raise RuntimeError("invalid generation")
    return Query.model_validate_json(reply["response"]).query
