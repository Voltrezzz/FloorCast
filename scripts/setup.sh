#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="$PWD/.tools/uv-cache"
export npm_config_cache="$PWD/.tools/npm-cache"
node -e 'if (process.versions.node.split(".")[0] !== "24") throw Error("Use Node 24")'
python3 -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else "Use Python 3.12")'
python3 -m venv .tools
.tools/bin/python -m pip install --no-cache-dir --disable-pip-version-check uv==0.10.12
.tools/bin/uv sync --locked --python python3
npm ci --no-audit --no-fund
