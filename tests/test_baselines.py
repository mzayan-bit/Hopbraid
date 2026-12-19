from hopbraid.demo.gateway import Choice
from hopbraid.runtime.journal import playback
from research.baselines import run
from research.judge import judge


def test_real_decoy_and_filtered_schema(tmp_path):
    db = tmp_path / "pilot.sqlite"
    for arm in ("simple", "schema", "docs"):

        def propose(context, budget, arm=arm):
            assert ("schemas" in context) == (arm != "simple")
            assert ("guide" in context) == (arm == "docs")
            assert "resolve" not in context["available"]
            return Choice(action="read", number=46)

        rows = playback(db, run(db, "1C", arm, propose))
        assert judge("1C", [r["data"] for r in rows]).wrong == (3,)
        assert rows[2]["data"]["result"]["number"] == 46
