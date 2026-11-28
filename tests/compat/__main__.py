"""Write the compatibility snapshot for the current major version."""

import json

from . import REPO, current, latest_version, snapshot_path

path = snapshot_path(latest_version().split(".")[0])
path.write_text(json.dumps(current(), indent=2, sort_keys=True) + "\n")
print(f"wrote {path.relative_to(REPO)}")
