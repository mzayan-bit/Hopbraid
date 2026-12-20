from checks.recover_effect import exercise


def test_fresh_process_recovers_without_second_delivery(tmp_path):
    evidence = exercise(tmp_path)
    assert evidence["sends"] == evidence["effects"] == 1
    assert evidence["receipt"] == "issue-1"
