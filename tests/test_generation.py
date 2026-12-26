import json

import pytest

from hopbraid.adapters.generation import Endpoint, Provider, decode, generate
from hopbraid.runtime.egress import Level, Mode, Policy


@pytest.mark.parametrize("provider", list(Provider))
def test_bound_text_contracts(provider):
    if provider is Provider.OLLAMA:
        response = {
            "done": True,
            "done_reason": "stop",
            "response": "ok",
            "prompt_eval_count": 3,
            "eval_count": 1,
        }
        refused = {"done_reason": "length"}
        usage = "eval_count"
    elif provider is Provider.GEMINI:
        response = {
            "candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "ok"}]}}],
            "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 1},
        }
        refused = {"promptFeedback": {"blockReason": "SAFETY"}}
        usage = "usageMetadata"
    elif provider is Provider.ANTHROPIC:
        response = {
            "content": [{"type": "text", "text": "ok"}],
            "stop_reason": "end_turn",
            "usage": {"input_tokens": 3, "output_tokens": 1},
        }
        refused = {"stop_reason": "refusal"}
        usage = "usage"
    else:
        response = {
            "choices": [{"finish_reason": "stop", "message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 1},
        }
        refused = {
            "choices": [
                {"finish_reason": "stop", "message": {"refusal": "private", "content": "ok"}}
            ]
        }
        usage = "usage"
    sent = []

    def exchange(raw):
        sent.append(json.loads(raw))
        return response

    endpoint = Endpoint(provider, "fixed", exchange, True)
    result = generate(
        Policy(Mode.HYBRID),
        {"chosen": endpoint},
        "chosen",
        "query",
        Level.PUBLIC,
        secret_free=True,
        limit=17,
    )
    assert (result.text, result.inputs, result.outputs) == ("ok", 3, 1)
    assert result.cost_usd == (0 if provider is Provider.OLLAMA else None)
    (request,) = sent
    if provider is Provider.GEMINI:
        assert request["generationConfig"]["maxOutputTokens"] == 17
        assert request["contents"][0]["parts"] == [{"text": "query"}]
    else:
        assert request["model"] == "fixed" and request["stream"] is False
        if provider is Provider.OLLAMA:
            assert request["prompt"] == "query" and request["options"]["num_predict"] == 17
        else:
            assert request["messages"] == [{"role": "user", "content": "query"}]
            assert request.get("max_tokens", request.get("max_completion_tokens")) == 17
    for bad in (response | refused, {}, None, {"error": "private"}):
        with pytest.raises(ValueError) as err:
            decode(provider, bad)
        assert "private" not in str(err.value)
    response.pop(usage)
    assert not decode(provider, response).metered


def test_no_implicit_retry_or_hosted_fallback():
    calls = []

    def outage(raw):
        calls.append("local")
        raise TimeoutError

    endpoints = {
        "local": Endpoint(Provider.OLLAMA, "local", outage),
        "remote": Endpoint(Provider.OPENAI, "remote", calls.append, True),
        "paid": Endpoint(Provider.OPENAI, "paid", calls.append),
    }
    for mode in Mode:
        with pytest.raises(TimeoutError):
            generate(Policy(mode), endpoints, "local", "private", Level.RESTRICTED)
        for name in ("remote", "unknown", "paid"):
            for classification in [*Level, None]:
                for reviewed in (False, True):
                    if (
                        mode == Mode.HYBRID
                        and name == "remote"
                        and classification == Level.PUBLIC
                        and reviewed
                    ):
                        continue
                    with pytest.raises(PermissionError):
                        generate(
                            Policy(mode),
                            endpoints,
                            name,
                            "private",
                            classification,
                            secret_free=reviewed,
                        )
    assert calls == ["local"] * 3


def test_hosted_text_redacts_known_literals_without_widening_permission():
    calls = []
    audit = []
    token = 'synthetic-é-"quoted"'
    policy = Policy(Mode.HYBRID, audit.append, credentials=lambda: (token[:9], token))

    def exchange(raw):
        calls.append(json.loads(raw))
        return {"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]}

    endpoints = {"test": Endpoint(Provider.COMPATIBLE, "fixed", exchange, True)}
    for level in (None, Level.INTERNAL, Level.CONFIDENTIAL, Level.RESTRICTED):
        with pytest.raises(PermissionError):
            generate(policy, endpoints, "test", token, level, secret_free=True)
    with pytest.raises(PermissionError):
        generate(policy, endpoints, "test", token, Level.PUBLIC)
    assert not calls
    generate(policy, endpoints, "test", f"public {token} {token}", Level.PUBLIC, secret_free=True)
    assert calls[0]["messages"][0]["content"] == "public [REDACTED] [REDACTED]"
    assert token not in repr((policy, audit, calls))
