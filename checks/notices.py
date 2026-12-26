"""Collect installed runtime license texts for the local preview. No registry traffic."""

import json
import tomllib
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def closure(roots, edges):
    seen = set()
    queue = list(roots)
    while queue:
        name = queue.pop()
        if name in seen:
            continue
        seen.add(name)
        queue.extend(edges(name))
    return sorted(seen)


def python_notices():
    packages = tomllib.loads((ROOT / "uv.lock").read_text())["package"]
    index = {p["name"]: p for p in packages}

    def required(name):
        return [v["name"] for v in index[name].get("dependencies", [])]

    for name in closure(required("hopbraid"), required):
        package = distribution(name)
        if package.version != index[name]["version"]:
            raise ValueError(f"version drift for {name}")
        licenses = [
            f
            for f in package.files or []
            if f.name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
        ]
        if not licenses:
            raise ValueError(f"no license for {name}")
        yield (
            name,
            package.version,
            "\n".join(package.locate_file(f).read_text() for f in sorted(licenses)),
        )


def web_notices():
    web = ROOT / "workbench"
    packages = json.loads((web / "package-lock.json").read_text())["packages"]

    def required(name):
        return packages["node_modules/" + name].get("dependencies", {})

    for name in closure(packages[""]["dependencies"], required):
        path = web / "node_modules" / name
        manifest = json.loads((path / "package.json").read_text())
        version = packages["node_modules/" + name]["version"]
        if manifest["name"] != name or manifest["version"] != version:
            raise ValueError(f"version drift for {name}")
        yield name, version, (path / "LICENSE").read_text()


def render():
    parts = [
        "Hopbraid local preview · Python core and browser runtime dependencies",
        "Excludes optional integrations, development tools, base images and model weights.",
    ]
    for group, items in [("Python", python_notices()), ("Browser", web_notices())]:
        for name, version, license_text in items:
            if not license_text.strip():
                raise ValueError(f"empty notice for {name}")
            parts.append(f"{group} / {name} {version}\n{'-' * 60}\n{license_text}")
    return "\n\n".join(parts)


if __name__ == "__main__":
    print(render())
