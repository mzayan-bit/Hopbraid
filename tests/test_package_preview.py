import io
from zipfile import ZipFile

import pytest

from checks.package_preview import wheel_sources


def fixture(root, files):
    source = root / "src/hopbraid"
    source.mkdir(parents=True)
    (source / "sdk.py").write_bytes(b"original")
    output = io.BytesIO()
    with ZipFile(output, "w") as wheel:
        for name, raw in files.items():
            wheel.writestr(name, raw)
    return output.getvalue()


def test_source_manifest(tmp_path):
    wheel_sources(tmp_path, fixture(tmp_path, {"hopbraid/sdk.py": b"original"}))


@pytest.mark.parametrize(
    "files",
    [
        {},
        {"hopbraid/sdk.py": b"replaced"},
        {"hopbraid/sdk.py": b"original", "hopbraid/artifacts/run.sqlite": b"private"},
        {"hopbraid/sdk.py": b"original", "../outside": b"private"},
    ],
)
def test_unexpected_or_changed_wheel_files(tmp_path, files):
    with pytest.raises(ValueError):
        wheel_sources(tmp_path, fixture(tmp_path, files))
