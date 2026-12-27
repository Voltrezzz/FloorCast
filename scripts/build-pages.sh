#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

npm run build -- --mode pages --base ./ --outDir dist-pages
.venv/bin/python - <<'PY' > dist-pages/replay.json
import json
from floorcast.viewer import Viewer

# Export the standard synthetic L0–L2 trip from a new in-memory viewer.
run = Viewer(0)
frames = []
for virtual_ms in range(0, 10_001, 100):
    run.advance_to(virtual_ms)
    frames.append(json.dumps(run.snapshot(), separators=(",", ":")))
    run.uncommitted.clear()

assert frames and run.served == 1 and run.sim.now == 10_000
print("[" + ",".join(frames) + "]")
PY
touch dist-pages/.nojekyll
