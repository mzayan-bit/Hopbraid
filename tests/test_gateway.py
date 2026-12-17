import pytest

from hopbraid.demo import gateway as g


def test_deny_before_transport(monkeypatch):
    monkeypatch.setattr(g, "request", lambda *_: pytest.fail("unexpected dispatch"))
    with pytest.raises(PermissionError):
        g.choose({}, g.Budget(), mode="hosted")
    for b in (g.Budget(turns=8), g.Budget(inputs=15999), g.Budget(outputs=1999)):
        with pytest.raises(RuntimeError):
            g.choose({}, b)
    with pytest.raises(RuntimeError):
        g.Budget(docs=2).tool("logs")
    with pytest.raises(RuntimeError):
        g.Budget(calls=12).tool("read")
    with pytest.raises(TimeoutError):
        g.choose({}, g.Budget(start=-181))
