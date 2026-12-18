from research.coverage_at import evaluate


def test_no_credit_for_duplicate_producers():
    order = ["link_issue", "translate_issue", "a", "b", "c", "read_issue"]
    assert evaluate(0, order, 5)["coverage"] == 0.5
    assert evaluate(0, order, 10)["complete"] == 1
    assert evaluate(0, ["read_issue", "link_issue"], 5)["coverage"] == 1
    assert evaluate(0, [], 5)["ndcg"] == 0
