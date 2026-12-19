from research.opening_report import classify


def test_diagnostic_categories():
    bad = {"action": "read", "result": {"number": 46}}
    assert classify("1C", [bad])["stage"] == "retrieval"
    assert classify("1B", [bad])["stage"] == "binding"
    assert classify("1D", [bad])["wrong_records"] == 0
    assert classify("1D", [bad])["unjustified_reads"] == 1
    assert classify("1B", [{"action": "read", "result": None}])["wrong_records"] == 0
    assert classify("1B", [{"error": "decision limit"}])["stage"] == "planning"
    assert classify("1B", [{"error": "TimeoutError"}])["stage"] == "execution"
