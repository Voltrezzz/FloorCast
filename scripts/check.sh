#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="$PWD/.tools/uv-cache"
export npm_config_cache="$PWD/.tools/npm-cache"
.tools/bin/uv lock --check
.venv/bin/ruff check .
.venv/bin/ruff format --check floorcast tests
.venv/bin/python -m pytest -q
npm run typecheck
npm test
npm run build
npm run e2e
