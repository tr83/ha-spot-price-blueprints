#!/usr/bin/env python3
"""Print Markdown tables of every blueprint input (used to build README.md)."""

from __future__ import annotations

import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = sorted((ROOT / "blueprints" / "automation" / "spot_price").glob("*.yaml"))


class Loader(yaml.SafeLoader):
    pass


Loader.add_constructor("!input", lambda loader, node: loader.construct_scalar(node))


def _default(spec: dict) -> str:
    if "default" not in spec:
        return "**required**"
    value = spec["default"]
    if value in ("", [], None):
        return "–"
    if isinstance(value, bool):
        return "on" if value else "off"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    if isinstance(value, str) and len(value) == 8 and value[2] == ":":
        return value[:5]
    unit = ((spec.get("selector") or {}).get("number") or {}).get("unit_of_measurement", "")
    return f"{value} {unit}".strip()


def _rows(inputs: dict):
    for key, spec in inputs.items():
        if "input" in spec:  # a section
            yield from _rows(spec["input"])
        else:
            yield key, spec


def main() -> None:
    out = []
    for path in FILES:
        bp = yaml.load(path.read_text(), Loader=Loader)["blueprint"]
        out.append(f"### {bp['name']}\n")
        out.append("| Input | Default | Notes |")
        out.append("|---|---|---|")
        for _, spec in _rows(bp["input"]):
            notes = " ".join(str(spec.get("description", "")).split())
            out.append(f"| {spec['name']} | {_default(spec)} | {notes} |")
        out.append("")
    print("\n".join(out).rstrip())


if __name__ == "__main__":
    main()
