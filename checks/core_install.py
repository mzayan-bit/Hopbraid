"""Verify the library from a fresh, non-editable environment without optional dependencies."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

PROBE = """
from importlib.util import find_spec
from hopbraid.contracts.capability import Capability

for package in ("mcp", "fastapi", "starlette", "pytest", "httpx", "research"):
    if find_spec(package) is not None:
        raise RuntimeError("unexpected package: " + package)

tool = Capability(schema_version="1", workspace="local", source="python",
                  provider="demo", operation="inspect", description="Read only",
                  contract_digest="5"*64, inputs=())
if Capability.model_validate_json(tool.canonical()) != tool:
    raise RuntimeError("wire round trip failed")
try:
    Capability.model_validate_json(tool.canonical().replace('"schema_version":"1"', '"schema_version":"2"'))
except ValueError:
    print("Clean core install passed version, validation and isolation checks")
else:
    raise RuntimeError("unknown wire version was accepted")
"""


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as temp:
        env = Path(temp) / "isolated"
        subprocess.run(
            ["uv", "sync", "--locked", "--no-dev", "--no-editable"],
            cwd=root,
            env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(env)},
            check=True,
        )
        interpreter = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run([str(interpreter), "-I", "-c", PROBE], cwd=temp, check=True)


if __name__ == "__main__":
    main()
