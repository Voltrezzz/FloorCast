import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { chromium, expect } from "@playwright/test";

const [, , dir, database] = process.argv;
const restoring = database === "recovered";
const session = dir + "/session.json";
const checkpoint = dir + "/checkpoint.json";
const origin = process.env.FLOORCAST_ORIGIN;
const browser = await chromium.launch({
  executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(
    existsSync,
  ),
});
try {
  const page = await browser.newPage({
    ignoreHTTPSErrors: true, // Disposable loopback cert checked by curl.
    httpCredentials: {
      username: "admin",
      password: process.env.FLOORCAST_ADMIN_PASSWORD,
    },
    storageState: restoring ? session : undefined,
  });
  const stream = page.waitForEvent("websocket");
  await page.goto(origin);
  assert.equal(
    (await stream).url(),
    origin.replace("https:", "wss:") + "/api/live",
  );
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
  // A small real benchmark must survive the same logical backup as the run.
  const headers = () => ({ Origin: origin, "Idempotency-Key": randomUUID() });
  if (!restoring) {
    const study = await page.request.post(origin + "/api/experiments", {
      headers: headers(),
      data: {
        version: 5,
        scenario: await get("/api/presets/office"),
        seeds: [17],
        policies: ["collective", "look"],
      },
    });
    assert.equal(study.status(), 201);
  }
  const studies = await get("/api/experiments");
  assert.equal(studies.length, 1);
  const studyPath = "/api/experiments/" + studies[0].id;
  const archive = await get("/api/archive");
  const run = "/api/archive/runs/" + archive.runs[0].id;
  await expect(page.getByText("Paused", { exact: true })).toBeVisible();
  const snapshot = {
    clock: await page.locator(".clock time").innerText(),
    archive,
    study: await get(studyPath),
    view: await get("/api/view"),
    events: await get(run),
    forecast: await get(run + "/forecast"),
  };
  assert.equal(snapshot.study.runs.length, 2);
  // Independent cookie jar, same authenticated role. Leave this clock running
  // at worker shutdown and require paused recovery from the new database.
  const otherSession = dir + "/other.json";
  const otherClock = dir + "/other-clock.json";
  const other = await browser.newPage({
    ignoreHTTPSErrors: true,
    httpCredentials: {
      username: "admin",
      password: process.env.FLOORCAST_ADMIN_PASSWORD,
    },
    storageState: restoring ? otherSession : undefined,
    viewport: { width: 390, height: 844 },
  });
  await other.goto(origin);
  await expect(other.getByText("Connected", { exact: true })).toBeVisible();
  for (const path of [studyPath, run]) {
    assert.equal((await other.request.get(origin + path)).status(), 404);
  }
  const otherView = async () =>
    (await other.request.get(origin + "/api/view")).json();
  if (!restoring) {
    const initial = await otherView();
    const scenario = initial.scenario;
    Object.assign(scenario.demand, {
      mode: "automatic",
      minutes: 60,
      trips_per_person_hour: 0,
    });
    const configured = await other.request.put(origin + "/api/config", {
      headers: headers(),
      data: { scenario, revision: initial.revision },
    });
    assert.equal(configured.status(), 200);
    const play = await other.request.post(origin + "/api/control", {
      headers: headers(),
      data: { action: "play" },
    });
    assert.equal(play.status(), 200);
    await expect
      .poll(async () => (await otherView()).time_ms)
      .toBeGreaterThan(100);
    const active = await otherView();
    assert.ok(active.running);
    writeFileSync(otherClock, JSON.stringify(active.time_ms));
    await other.context().storageState({ path: otherSession });
  } else {
    const recovered = await otherView();
    assert.equal(recovered.running, false);
    assert.equal(recovered.scenario.demand.minutes, 60);
    assert.ok(
      recovered.time_ms >= JSON.parse(readFileSync(otherClock, "utf8")),
    );
    console.log(
      "Verified isolated browser sessions, active clock recovery and saved study",
    );
  }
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
