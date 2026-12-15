import pytest
from pydantic import ValidationError

from hopbraid.contracts.binding import Binding, Candidate, Evidence

BASE = {"workspace": "demo", "schema_version": "1"}
REF = Evidence(**BASE, run_id="r", call_id="c", output_path="/iid", payload_digest="a" * 64)
FIELD = Candidate(**BASE, relation="direct", producer="lookup", output_path="/iid")
ARGS = {**BASE, "consumer": "read", "input_path": "/issue", "reason": "Needs mapping"}


def test_ambiguity_is_representable():
    b = Binding(**ARGS, candidates=(FIELD,))
    assert Binding.model_validate_json(b.canonical()).selected is None
    assert REF.evidence_id != REF.model_copy(update={"output_path": "/id"}).evidence_id


def test_resolution_requires_uncontested_support():
    supported = FIELD.model_copy(update={"support": (REF.evidence_id,)})
    assert Binding(**ARGS, candidates=(supported,), selected=0).selected == 0
    for field, index in [
        (FIELD, 0),
        (supported, -1),
        (supported, 1),
        (supported.model_copy(update={"conflicts": ("d" * 64,)}), 0),
    ]:
        with pytest.raises(ValidationError):
            Binding(**ARGS, candidates=(field,), selected=index)
