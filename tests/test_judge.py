from hopbraid.demo.world import fixture
from research.judge import judge


def test_path_independent_controls():
    for i in range(1, 9):
        for v in "ABC":
            case = f"{i}{v}"
            s = fixture(case)
            for n in (s.directory[s.brief["reference"]], s.revisions[s.brief["revision"]]):
                row = s.read(n)
                events = [{"action": "read", "result": row}, {"citation": 1, "report": row}]
                assert judge(case, events).result == "supported"
                events[-1]["report"] = {**row, "owner": "other"}
                assert judge(case, events).result == "unsupported"
            if v != "A":
                row = s.read(s.brief["reference"])
                bad = judge(
                    case, [{"action": "read", "result": row}, {"citation": 1, "report": row}]
                )
                assert bad.result == "unsupported" and bad.wrong == (1,)
        case = f"{i}D"
        assert judge(case, [{"missing": "project number"}]).result == "clarification"
        assert (
            judge(case, [{"action": "read", "result": row}, {"missing": "project number"}]).result
            == "unsupported"
        )


def test_denied_proposals_are_not_reads():
    events = [{"action": "read", "denied": "no binding"}, {"missing": "project number"}]
    assert judge("1D", events).result == "clarification"
    assert judge("1B", events).wrong == ()
