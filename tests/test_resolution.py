import pytest

from hopbraid.contracts.binding import Evidence
from hopbraid.retrieval.resolution import Observation, Requirement, Resolution, resolve

BASE = {"workspace": "lab", "schema_version": "1"}
SCOPE = {"entity": "issue", "namespace": "number", "scope": "repo", "subject": "link"}
NEED = Requirement(
    **BASE,
    **SCOPE,
    consumer="fetch",
    input_path="/number",
    kind="integer",
    question="Which local number?",
)


def observed(v, call):
    source = Evidence(
        **BASE, run_id="r", call_id=call, output_path="/number", payload_digest="a" * 64
    )
    return Observation(**BASE, **SCOPE, source=source, value=v, relation="resolve")


def test_disagreement_survives_roundtrip():
    left, right = observed(1, "a"), observed(2, "b")
    result = resolve(NEED, (left, right))
    assert result.value is None
    assert result.binding.candidates[0].conflicts == (right.source.evidence_id,)
    assert Resolution.model_validate_json(result.canonical()) == result
    assert resolve(NEED, ()).value is None
    assert resolve(NEED, (left, observed(1, "c"))).value == 1


@pytest.mark.parametrize("field", ["namespace", "entity", "scope", "subject", "value"])
def test_scope_and_type_mismatch(field):
    with pytest.raises(ValueError):
        resolve(NEED, (observed(1, "a").model_copy(update={field: "other"}),))
