"""Non-streaming text contracts. The trusted host supplies a bound, single-attempt transport."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from hopbraid.runtime.egress import Level, Policy, Route


class Provider(StrEnum):
    OLLAMA = "ollama"
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    COMPATIBLE = "compatible"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"


@dataclass(frozen=True)
class Completion:
    text: str
    inputs: int | None
    outputs: int | None
    cost_usd: float | None = None

    @property
    def metered(self):
        return self.inputs is not None and self.outputs is not None


def body(provider: Provider, model: str, text: str, limit: int):
    common = {"model": model, "stream": False}
    if provider is Provider.OLLAMA:
        return common | {"prompt": text, "options": {"num_predict": limit}}
    if provider is Provider.GEMINI:
        # Gemini binds the model in the host's endpoint, outside the request body.
        return {
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {"maxOutputTokens": limit},
        }
    key = "max_completion_tokens" if provider is Provider.OPENAI else "max_tokens"
    return common | {"messages": [{"role": "user", "content": text}], key: limit}


def count(value):
    return value if type(value) is int and value >= 0 else None


def decode(provider: Provider, reply: dict) -> Completion:
    """Reject partial answers, safety blocks and tool turns without echoing raw payloads."""
    try:
        if "error" in reply:
            raise ValueError
        if provider is Provider.OLLAMA:
            if reply["done"] is not True or reply.get("done_reason") != "stop":
                raise ValueError
            text = reply["response"]
            tokens = reply.get("prompt_eval_count"), reply.get("eval_count")
        elif provider is Provider.ANTHROPIC:
            (block,) = reply["content"]
            if reply["stop_reason"] != "end_turn" or block["type"] != "text":
                raise ValueError
            text = block["text"]
            usage = reply.get("usage") or {}
            tokens = usage.get("input_tokens"), usage.get("output_tokens")
        elif provider is Provider.GEMINI:
            if reply.get("promptFeedback", {}).get("blockReason"):
                raise ValueError
            (candidate,) = reply["candidates"]
            (part,) = candidate["content"]["parts"]
            if candidate["finishReason"] != "STOP" or part.get("thought") or "functionCall" in part:
                raise ValueError
            text = part["text"]
            usage = reply.get("usageMetadata") or {}
            tokens = usage.get("promptTokenCount"), usage.get("candidatesTokenCount")
        else:
            (choice,) = reply["choices"]
            msg = choice["message"]
            if choice["finish_reason"] != "stop" or any(
                msg.get(k) for k in ("refusal", "tool_calls", "function_call")
            ):
                raise ValueError
            text = msg["content"]
            usage = reply.get("usage") or {}
            tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
        if not isinstance(text, str) or not text.strip():
            raise ValueError
        return Completion(text, *map(count, tokens), 0.0 if provider is Provider.OLLAMA else None)
    except (AttributeError, ValueError, KeyError, IndexError, TypeError):
        raise ValueError("refused, incomplete or malformed generation") from None


@dataclass(frozen=True)
class Endpoint:
    provider: Provider
    model: str
    exchange: Callable[[bytes], dict]
    # Hosted endpoints are disabled unless the host has verified zero billing.
    verified_free: bool = False


def generate(
    policy: Policy,
    endpoints: dict[str, Endpoint],
    name: str,
    text: str,
    level: Level | None,
    *,
    limit: int = 128,
    secret_free: bool = False,
):
    endpoint = endpoints.get(name)
    if not endpoint or not isinstance(endpoint.provider, Provider) or not endpoint.model:
        raise PermissionError("unconfigured model")
    if not isinstance(text, str) or type(limit) is not int or not 1 <= limit <= 4096:
        raise ValueError("invalid generation request")
    provider = endpoint.provider
    if len(text) > 65536:
        raise ValueError("generation request too large")
    if provider is not Provider.OLLAMA:
        text = policy.redact(text)
    raw = json.dumps(body(provider, endpoint.model, text, limit), allow_nan=False).encode()
    if len(raw) > 65536:
        raise ValueError("generation request too large")
    if provider is Provider.OLLAMA:
        # Only a trusted in-process or loopback transport may be registered here.
        return decode(provider, endpoint.exchange(raw))
    if endpoint.verified_free is not True:
        raise PermissionError("unverified billing")
    replies = []
    route = Route(
        lambda payload: replies.append(endpoint.exchange(payload)),
        frozenset({Level.PUBLIC}),
        inference=True,
    )
    policy.send({name: route}, name, level, raw, contains_secret=secret_free is not True)
    return decode(provider, replies[0])
