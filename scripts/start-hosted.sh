#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${PORT:?Set the internal HTTP port}"
: "${DATABASE_URL:?Set the direct PostgreSQL URL}"
: "${FLOORCAST_ORIGIN:?Set the exact public HTTPS origin}"
: "${FLOORCAST_ADMIN_PASSWORD:?Set the administrator secret}"
test -s dist/index.html || { echo "Build the dashboard first" >&2; exit 1; }
if [[ "${FORWARDED_ALLOW_IPS:-}" == *"*"* ]]; then
  echo "Specify only trusted reverse proxy addresses" >&2
  exit 1
fi
.venv/bin/python - <<'PYTHON'
import os
from psycopg import Error
from psycopg.conninfo import conninfo_to_dict

try:
    config = conninfo_to_dict(os.environ["DATABASE_URL"])
except Error:
    raise SystemExit("Invalid PostgreSQL URL") from None
host = config.get("host", "")
if not host.startswith("/") and config.get("sslmode") != "verify-full":
    raise SystemExit("Use sslmode=verify-full for network PostgreSQL connections")
PYTHON
export FLOORCAST_ENV=production
exec .venv/bin/python -m uvicorn floorcast.api:app --workers 1 \
  --host "${FLOORCAST_BIND:-0.0.0.0}" --port "$PORT" \
  --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"
