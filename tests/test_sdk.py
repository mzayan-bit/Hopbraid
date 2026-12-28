import pytest

from hopbraid.cli import main
from hopbraid.sdk import LOCAL, PlanRequest, compile_plan, plan_json
from research.search_world import catalog


def example():
    tools = [t for t in catalog().tools if t.operation in {"read_issue", "translate_issue"}]
    tools = [
        t.model_copy(
            update={
                "workspace": "demo",
                "permissions": ("demo.read",),
                "inputs": tuple(f.model_copy(update={"workspace": "demo"}) for f in t.inputs),
                "outputs": tuple(f.model_copy(update={"workspace": "demo"}) for f in t.outputs),
            }
        )
        for t in tools
    ]
    by = {t.operation: t for t in tools}
    return PlanRequest(
        schema_version="1",
        workspace="demo",
        goal="find issue record",
        tools=tuple(tools),
        known=by["translate_issue"].inputs,
        target=by["read_issue"].outputs[0],
    )


def test_declared_chain(tmp_path, capsys):
    request = example()
    result = compile_plan(request, LOCAL)
    assert result.plan.steps[1].requires == ("step-1",)
    assert plan_json(request.canonical().encode()) == result.canonical()
    source = tmp_path / "plan.json"
    source.write_text(request.canonical())
    assert main(["plan", str(source)]) == 0
    assert capsys.readouterr().out.strip() == result.canonical()
    with pytest.raises(PermissionError):
        compile_plan(request.model_copy(update={"workspace": "other"}), LOCAL)
    without = request.model_copy(
        update={"tools": tuple(t for t in request.tools if t.operation == "read_issue")}
    )
    assert compile_plan(without, LOCAL).plan.steps[0].missing


def test_dead_end_read_stays_in_discovery_only():
    request = example()
    goal = request.target
    unused = goal.model_copy(update={"path": "unused", "namespace": "unused"})
    absent = goal.model_copy(update={"path": "absent", "namespace": "absent"})
    base = request.tools[0]
    orphan = base.model_copy(update={"operation": "orphan", "inputs": (), "outputs": (unused,)})
    blocked = base.model_copy(
        update={"operation": "blocked", "inputs": (unused, absent), "outputs": (goal,)}
    )
    expanded = request.model_copy(update={"tools": (*request.tools, orphan, blocked)})
    result = compile_plan(expanded, LOCAL)
    assert orphan.capability_id in result.ranked
    assert result.operations == compile_plan(request, LOCAL).operations
    assert result.plan.steps[1].requires == ("step-1",)


def test_competing_complete_routes_remain_visible():
    request = example()
    other = request.tools[0].model_copy(
        update={"operation": "other", "inputs": (), "outputs": (request.target,)}
    )
    result = compile_plan(request.model_copy(update={"tools": (*request.tools, other)}), LOCAL)
    assert set(result.operations.values()) == {t.capability_id for t in (*request.tools, other)}


@pytest.mark.parametrize("data", [None, b'{"goal":"private-fixture"}', b"x" * 65537])
def test_invalid_cli_request_does_not_echo_input_or_filename(tmp_path, capsys, data):
    path = tmp_path / "private-fixture"
    if data is not None:
        path.write_bytes(data)
    assert main(["plan", str(path)]) == 2
    captured = capsys.readouterr()
    assert not captured.out and "Cannot compile plan" in captured.err
    assert "private-fixture" not in captured.err
