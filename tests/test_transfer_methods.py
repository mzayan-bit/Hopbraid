import pytest

from hopbraid.demo.gateway import Budget
from research.transfer.methods import ARMS, investigate
from research.transfer.receiver import Receiver


def test_development_controls_only():
    public = {
        "entity": "issue",
        "scope": "repo",
        "target": "number",
        "facts": {"global": 46},
        "visible": [],
    }
    tool = {
        "name": "translate",
        "needs": ["global"],
        "gives": "number",
        "text": "translate issue number",
    }
    service = {"translate": {"args": [46], "output": 5}}
    for arm in ARMS:
        for catalog in ([], [tool]):
            receiver = Receiver([], catalog, service, [{"key": 5}], Budget())
            with pytest.raises(PermissionError):
                receiver.probe("translate", [46])
            out = investigate(
                public, "issue number", arm, receiver.search, receiver.probe, receiver.read
            )
            if catalog:
                assert out["record"] == {"key": 5} and out["citation"] == 3
            else:
                assert not receiver.reads and out["status"] == "clarify"
            with pytest.raises(PermissionError):
                receiver.search()
