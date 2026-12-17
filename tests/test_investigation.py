from hopbraid.demo import engine
from hopbraid.runtime.journal import playback
from research.judge import judge


def test_controls(tmp_path):
    path = tmp_path / "test.db"
    for i in range(1, 9):
        for variant in "ABCD":
            case = f"{i}{variant}"
            run = engine.investigate(path, case, scripted=True)
            data = [r["data"] for r in playback(path, run)]
            assert judge(case, data).result == ("clarification" if variant == "D" else "supported")
            assert data[-1]["usage"]["turns"] == 0


def test_guard(monkeypatch, tmp_path):
    path = tmp_path / "test.db"
    monkeypatch.setattr(engine, "choose", lambda *_: engine.Choice(action="read", number=46))
    rows = playback(path, engine.investigate(path, "1B"))
    assert rows[-1]["event"]["kind"] == "failed"
    assert rows[-1]["data"]["usage"]["calls"] == 0
