"""README input tables must match the blueprints."""

from __future__ import annotations

import subprocess
import sys

from .conftest import REPO


def test_readme_tables_up_to_date():
    generated = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "input_tables.py")],
        check=True, capture_output=True, text=True,
    ).stdout
    readme = (REPO / "README.md").read_text()
    start, end = "<!-- BEGIN inputs -->", "<!-- END inputs -->"
    assert readme[readme.index(start) + len(start) : readme.index(end)].strip() == generated.strip()


def test_deploy_script_syntax():
    subprocess.run(["bash", "-n", str(REPO / "scripts" / "deploy.sh")], check=True)


def test_readme_is_for_users_and_links_contributing():
    readme = (REPO / "README.md").read_text()
    assert "## Development" not in readme and "Releasing" not in readme
    assert "(CONTRIBUTING.md)" in readme
    assert (REPO / "CONTRIBUTING.md").is_file()
