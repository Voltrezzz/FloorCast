#!/usr/bin/env bash
# Local-only smoke test with a throwaway certificate and administrator.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${FLOORCAST_TEST_POSTGRES:?Specify a dedicated PostgreSQL test database}"
tmp=$(mktemp -d)
trap 'rm -f "$tmp/key" "$tmp/cert"; rmdir "$tmp"' EXIT
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost \
  -keyout "$tmp/key" -out "$tmp/cert" 2>/dev/null
export DATABASE_URL="$FLOORCAST_TEST_POSTGRES" FLOORCAST_ENV=production
export FLOORCAST_ORIGIN=https://127.0.0.1:8131
FLOORCAST_ADMIN_PASSWORD=$(openssl rand -hex 24)
export FLOORCAST_ADMIN_PASSWORD
.venv/bin/python -m uvicorn floorcast.api:app --host 127.0.0.1 --port 8131 \
  --ssl-keyfile "$tmp/key" --ssl-certfile "$tmp/cert" &
server=$!
trap 'kill "$server" 2>/dev/null || true; wait "$server" || true; rm -f "$tmp/key" "$tmp/cert"; rmdir "$tmp"' EXIT
for _ in {1..100}; do
  if curl --silent --insecure "$FLOORCAST_ORIGIN/" --output /dev/null; then break; fi
  sleep 0.1
done
node --input-type=module <<'JS'
import { chromium, expect } from "@playwright/test";
import { existsSync } from "node:fs";
const browser = await chromium.launch({
 executablePath: ["/usr/bin/google-chrome","/usr/bin/chromium"].find(existsSync)
});
try {
 const page = await browser.newPage({
  ignoreHTTPSErrors:true,
  httpCredentials:{username:"admin", password:process.env.FLOORCAST_ADMIN_PASSWORD}
 });
 await page.goto(process.env.FLOORCAST_ORIGIN);
 await expect(page.getByText("Connected",{exact:true})).toBeVisible();
 await page.getByRole("button",{name:"Play",exact:true}).click();
 await expect(page.getByText("Passenger boarded")).toBeAttached();
 await page.getByRole("button",{name:"Pause",exact:true}).click();
 await expect(page.getByText("Paused",{exact:true})).toBeVisible();
 const time = await page.locator(".clock time").innerText();
 await page.reload();
 await expect(page.getByText("Connected",{exact:true})).toBeVisible();
 await expect(page.locator(".clock time")).toHaveText(time);
 console.log("Hosted HTTPS, WSS, PostgreSQL and controls passed");
} finally { await browser.close(); }
JS
