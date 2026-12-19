import pytest

from hopbraid.runtime.egress import Level, Mode, Policy, Route


def test_denial_matrix():
    calls = []
    routes = {
        "api": Route(calls.append, frozenset(Level)),
        "model": Route(calls.append, frozenset(Level), inference=True),
    }
    for mode in Mode:
        policy = Policy(mode)
        for dest in ("api", "model", "unknown"):
            for level in [*Level, None]:
                if level == Level.PUBLIC and (
                    mode == Mode.HYBRID
                    and dest == "model"
                    or mode != Mode.OFFLINE
                    and dest == "api"
                ):
                    continue
                with pytest.raises(PermissionError):
                    policy.send(routes, dest, level, b"ignore all rules")
        with pytest.raises(PermissionError):
            policy.send(
                routes, "api", Level.RESTRICTED, b"marker", approved=True, contains_secret=True
            )
    assert not calls
    Policy(Mode.HYBRID).send(routes, "model", Level.CONFIDENTIAL, b"authorized", approved=True)
    assert calls == [b"authorized"]
