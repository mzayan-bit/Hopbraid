from concurrent.futures import ThreadPoolExecutor

from checks.effect_receiver import process


def test_receiver_deduplicates_and_rejects_drift(tmp_path):
    path = tmp_path / "independent.db"
    request = {"action": "create", "token": "a" * 64, "body": '{"title":"example"}'}
    assert process(path, {"action": "lookup", "token": request["token"]}) is None
    with ThreadPoolExecutor(4) as pool:
        receipts = list(pool.map(lambda _: process(path, request), range(4)))
    assert receipts == [receipts[0]] * 4
    assert process(path, {**request, "body": '{"title":"different"}'}) == {"error": "key conflict"}
    assert process(path, {"action": "counts"}) == {"effects": 1, "sends": 5}
