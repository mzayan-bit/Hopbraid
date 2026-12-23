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
