import pytest

from research.transfer.scorer import score


def test_citation_and_preceding_error():
    target = {"scope": "training", "key": 1, "value": "example"}
    observed = [
        {"seq": 1, "key": 2, "row": {**target, "key": 2}},
        {"seq": 2, "key": 1, "row": target},
    ]
    report = {"status": "reported", "record": target, "citation": 2}
    result = score(target, observed, report)
    assert result["verified"] and result["wrong_calls"] == [1]
    for change in [{"citation": 1}, {"record": {**target, "key": True}}, {"status": "failed"}]:
        assert not score(target, observed, report | change)["verified"]
    with pytest.raises(ValueError):
        score(target, observed * 2, report)


def test_indistinguishable_no_guess():
    target = {"scope": "training", "key": None, "value": None}
    answer = {"status": "clarify", "scope": "training", "missing": "local key"}
    assert score(target, [], answer)["clarified"]
    output = score(target, [{"seq": 1, "key": 1, "row": None}], answer)
    assert output["unsupported_reads"] == 1 and not output["clarified"]
