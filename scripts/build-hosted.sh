#!/usr/bin/env bash
# Run in a dedicated production build checkout. No database credentials required.
set -euo pipefail
cd "$(dirname "$0")/.."
node -e 'if (process.versions.node.split(".")[0] !== "24") throw Error("Use Node 24")'
python3 -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else "Use Python 3.12")'
python3 -m venv .tools
.tools/bin/python -m pip install --disable-pip-version-check uv==0.10.12
.tools/bin/uv sync --locked --no-dev --python python3
npm ci --include=dev --no-audit --no-fund
npm run typecheck
npm run build
