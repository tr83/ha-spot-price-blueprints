#!/usr/bin/env python3
"""Rewrite the generated input tables in README.md."""

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
START, END = "<!-- BEGIN inputs -->", "<!-- END inputs -->"
tables = subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "input_tables.py")],
    check=True, capture_output=True, text=True,
).stdout.strip()
readme = ROOT / "README.md"
text = readme.read_text()
head, rest = text.split(START, 1)
_, tail = rest.split(END, 1)
readme.write_text(f"{head}{START}\n{tables}\n{END}{tail}")
