from research.replay_controls import verify


def test_public_controls_offline(monkeypatch):
    import pytest

    from hopbraid.demo import gateway

    monkeypatch.setattr(gateway, "request", lambda *_: pytest.fail("unexpected model call"))
    assert verify() == 480
