"""Build an unpublished preview from the Git index in an isolated working directory."""

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
DIST = "workbench/dist"
STATIC = {
    "Open Hopbraid.command": "checks/Open Hopbraid.command",
    "LOCAL_PREVIEW.md": "docs/LOCAL_PREVIEW.md",
    "TECHNICAL_REVIEW.md": "docs/TECHNICAL_REVIEW.md",
    "checks/local_session.py": "checks/local_session.py",
    "checks/network_boundary.py": "checks/network_boundary.py",
    "checks/studio_server.py": "checks/studio_server.py",
    "PLANNING.md": "docs/PLANNING.md",
    "examples/inspect_plan.py": "examples/inspect_plan.py",
    "examples/lookup.json": "examples/lookup.json",
    **{
        f"{DIST}/{name}": f"{DIST}/{name}"
        for name in ("index.html", "notices.txt", "hopbraid-pilot.zip")
    },
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(root, *args, output=False):
    env = os.environ.copy()
    env.pop("UV_PROJECT_ENVIRONMENT", None)
    env.pop("VIRTUAL_ENV", None)
    # Use ZIP's earliest representable date for reproducibility, independent of Git dates.
    env["SOURCE_DATE_EPOCH"] = "315532800"
    result = subprocess.run(
        args, cwd=root, env=env, check=True, stdout=subprocess.PIPE if output else None
    )
    return result.stdout


def wheel_sources(root, raw):
    with ZipFile(io.BytesIO(raw)) as archive:
        files = [n for n in archive.namelist() if not n.endswith("/")]
        sources = {str(p.relative_to(root / "src")) for p in (root / "src/hopbraid").rglob("*.py")}
        for name in files:
            if name in sources:
                if archive.read(name) != (root / "src" / name).read_bytes():
                    raise ValueError("wheel source drift")
            elif not re.fullmatch(
                r"hopbraid-[\w.]+\.dist-info/(WHEEL|METADATA|RECORD|entry_points.txt)", name
            ):
                raise ValueError("unexpected wheel content")
        if not sources or not sources.issubset(files) or len(files) != len(set(files)):
            raise ValueError("incomplete wheel")


def assemble(root, wheel, requirements):
    files = {}
    for name, source in STATIC.items():
        path = root / source
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("nonlocal input")
        files[name] = path.read_bytes()
    html = files[f"{DIST}/index.html"].decode()
    assets = re.findall(r'(?:src|href)="(/assets/[a-zA-Z0-9_-]+\.(?:js|css))"', html)
    if len(assets) != 2 or {Path(a).suffix for a in assets} != {".js", ".css"}:
        raise ValueError("review changed web assets")
    for asset in assets:
        path = root / (DIST + asset)
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError("nonlocal asset")
        files[DIST + asset] = path.read_bytes()
    raw = wheel.read_bytes()
    wheel_sources(root, raw)
    if not re.fullmatch(r"hopbraid-[\w.]+-py3-none-any\.whl", wheel.name):
        raise ValueError("unexpected wheel type")
    files[wheel.name] = raw
    files["requirements.txt"] = (
        requirements.rstrip() + f"\n./{wheel.name} --hash=sha256:{sha(raw)}\n".encode()
    )
    for model in ("PlanRequest", "Compiled"):
        files[f"schemas/{model}.json"] = run(
            root,
            ".venv/bin/python",
            "-I",
            "-c",
            f"import json; from hopbraid.sdk import {model}; "
            f"print(json.dumps({model}.model_json_schema(), sort_keys=True, indent=2))",
            output=True,
        )
    files["SHA256SUMS"] = "".join(f"{sha(files[n])}  {n}\n" for n in sorted(files)).encode()
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED) as archive:
        for name, body in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = (0o100755 if name == "Open Hopbraid.command" else 0o100644) << 16
            archive.writestr(info, body)
    return buffer.getvalue()


def smoke(root):
    run(root, "uv", "venv", "--python", "3.11")
    run(
        root,
        "uv",
        "pip",
        "install",
        "--python",
        ".venv/bin/python",
        "--require-hashes",
        "-r",
        "requirements.txt",
    )
    plan = json.loads(run(root, ".venv/bin/hopbraid", "plan", "examples/lookup.json", output=True))
    if len(plan["operations"]) != 2:
        raise ValueError("unexpected installed plan")
    run(root, ".venv/bin/python", "-I", "examples/inspect_plan.py")
    run(root, ".venv/bin/python", "-I", "checks/local_session.py")
    run(root, ".venv/bin/python", "-I", "checks/studio_server.py", "--help")
    run(
        root,
        ".venv/bin/python",
        "-I",
        "-c",
        "import importlib.util as u; assert all(u.find_spec(n) is None for n in ('mcp','pytest','research'))",
    )


def build(*, browser=False):
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "checkout"
        root.mkdir()
        run(ROOT, "git", "checkout-index", "--prefix=" + str(root) + "/", "-a")
        run(root, "make", "workbench")
        run(root, "uv", "build", "--wheel", "--no-sources", "--out-dir", "wheel")
        (wheel,) = (root / "wheel").glob("hopbraid-*.whl")
        requirements = run(
            root,
            "uv",
            "export",
            "--locked",
            "--no-dev",
            "--no-emit-project",
            "--no-header",
            "--no-annotate",
            output=True,
        )
        raw = assemble(root, wheel, requirements)
        preview = Path(tmp) / "installed"
        with ZipFile(io.BytesIO(raw)) as archive:
            archive.extractall(preview)
        smoke(preview)
        if browser:
            run(preview / "workbench", "node", str(root / "workbench/studio-check.mjs"))
        return raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument(
        "--browser", action="store_true", help="run isolated Chrome checks on the installed bundle"
    )
    args = parser.parse_args()
    destination = args.destination
    if destination.exists():
        parser.error("choose a new archive path")
    data = build(browser=args.browser)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with destination.open("xb") as out:
        out.write(data)
    print("Verified local preview", len(data), "bytes", sha(data))
