#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

npm run build -- --mode pages --base ./ --outDir dist-pages
.venv/bin/python -m scripts.pages_replay > dist-pages/replay.json
.venv/bin/python -m scripts.pages_comparison dist-pages/comparison.json
touch dist-pages/.nojekyll
