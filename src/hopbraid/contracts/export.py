"""Export a self-contained schema per record type, suitable for offline inspection."""

import json

from .binding import Binding, Evidence
from .capability import Capability
from .events import RunEvent
from .workflow import Definition, Plan

TYPES = (Capability, Evidence, Binding, Definition, Plan, RunEvent)


def schema_catalog() -> dict:
    return {cls.__name__: cls.model_json_schema() for cls in TYPES}


if __name__ == "__main__":
    print(json.dumps(schema_catalog(), sort_keys=True, indent=2))
