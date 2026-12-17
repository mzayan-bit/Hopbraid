import pytest

from hopbraid import cli
from hopbraid.demo import engine


def test_cli_zero_call_replay(tmp_path, monkeypatch, capsys):
    options = ["--db", str(tmp_path / "demo.db")]
    assert cli.main([*options, "demo", "1C", "--control"]) == 0
    out = capsys.readouterr().out
    assert "->" in out and "team-2" in out
    run = out.splitlines()[0].split()[-1]
    for target, key in [
        (cli, "investigate"),
        (engine, "fixture"),
        (engine, "choose"),
        (engine, "control"),
    ]:
        monkeypatch.setattr(target, key, lambda *a, **k: pytest.fail("dispatch during playback"))
    assert cli.main([*options, "replay", run]) == 0
    assert capsys.readouterr().out == out
