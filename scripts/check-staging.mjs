import assert from "node:assert/strict";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { chromium, expect } from "@playwright/test";

const [, , dir, database] = process.argv;
const restoring = database === "recovered";
const session = dir + "/session.json";
const checkpoint = dir + "/checkpoint.json";
const origin = process.env.FLOORCAST_ORIGIN;
const browser = await chromium.launch({
  executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(existsSync),
});
try {
  const page = await browser.newPage({
    ignoreHTTPSErrors: true, // Disposable loopback cert checked by curl.
    httpCredentials: { username: "admin", password: process.env.FLOORCAST_ADMIN_PASSWORD },
    storageState: restoring ? session : undefined,
  });
  const stream = page.waitForEvent("websocket");
  await page.goto(origin);
  assert.equal((await stream).url(), origin.replace("https:", "wss:") + "/api/live");
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();
  if (!restoring) {
    await page.getByRole("button", { name: "Play", exact: true }).click();
    await expect(page.getByText("Passenger boarded")).toBeAttached();
    await page.getByRole("button", { name: "Pause", exact: true }).click();
    await expect(page.getByText("Paused", { exact: true })).toBeVisible();
    await page.context().storageState({ path: session });
  }
  const get = async (path) => {
    const response = await page.request.get(origin + path);
    assert.equal(response.status(), 200);
    return response.json();
  };
  const archive = await get("/api/archive");
  const run = "/api/archive/runs/" + archive.runs[0].id;
  await expect(page.getByText("Paused", { exact: true })).toBeVisible();
  const snapshot = {
    clock: await page.locator(".clock time").innerText(),
    archive,
    view: await get("/api/view"),
    events: await get(run),
    forecast: await get(run + "/forecast"),
  };
  assert.equal(archive.runs[0].state, "paused");
  assert.ok(archive.runs[0].time_ms > 0);
  assert.equal(snapshot.events.length, archive.runs[0].event_count);
  if (restoring) {
    assert.deepEqual(snapshot, JSON.parse(readFileSync(checkpoint, "utf8")));
    await page.getByLabel("Simulation speed").selectOption("10");
    await page.getByRole("button", { name: "Play", exact: true }).click();
    await expect(page.getByText("Complete", { exact: true })).toBeVisible();
    await expect(page.locator(".clock time")).toHaveText("00:00:10");
    const updated = (await get("/api/archive")).runs[0];
    assert.equal(updated.id, archive.runs[0].id);
    assert.equal(updated.state, "complete");
    assert.ok(updated.event_count > snapshot.events.length);
  } else {
    writeFileSync(checkpoint, JSON.stringify(snapshot));
  }
} finally {
  await browser.close();
}
