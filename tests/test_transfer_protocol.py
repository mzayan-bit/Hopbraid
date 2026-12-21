from itertools import product

import pytest

from hopbraid.demo.gateway import Budget
from research.transfer import protocol
from research.transfer.protocol import assignment, prompt, query


def test_pairing_and_balance():
    rows = list(assignment())
    assert rows == list(assignment())
    assert sorted(rows) == sorted(product(range(24), "ABCD", [71, 103], ["lexical", "producer"]))
    assert all(a[:3] == b[:3] for a, b in zip(rows[::2], rows[1::2], strict=True))


def test_model_sees_public_projection_only(monkeypatch):
    sample = {
        "goal": "Locate issue",
        "entity": "issue",
        "facts": {"global": 998877},
        "target": "number",
        "oracle": "private",
        "arm": "private",
        "visible": ["private"],
    }
    assert "private" not in prompt(sample) and "998877" not in prompt(sample)

    def local(body, timeout):
        assert body["prompt"] == prompt(sample) and "private" not in str(body)
        return {
            "done": True,
            "prompt_eval_count": 20,
            "eval_count": 6,
            "response": '{"query":"issue"}',
        }

    monkeypatch.setattr(protocol, "request", local)
    budget = Budget()
    assert query(sample, 71, budget) == "issue"
    with pytest.raises(ValueError):
        query(sample, 71, budget)
