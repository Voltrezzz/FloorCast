import { expectElevation } from "./elevation";
import { test, expect } from "@playwright/test";

test("3D geometry, camera and floor selection", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  const canvas = page.locator("canvas");
  await expect(canvas).toBeVisible();
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(page.locator(".annotation")).toHaveCount(4);
  await button("Front elevation").click();
  await expect(button("Auto orbit")).toHaveAttribute("aria-pressed", "false");
  const lower = button("L0");
  const y = () =>
    lower.evaluate((element) => element.getBoundingClientRect().y);
  await expect.poll(y).toBeGreaterThan(300);
  const before = await y();
  await button("Zoom in").click();
  await expect.poll(y).toBeGreaterThan(before + 10);
  await button("Reset camera").click();
  await button("L1").click();
  await expect(page.getByText("E1 · 0 boarded · 0 exited")).toBeVisible();
  await button("E1").click();
  await expect(page.getByText(/In service/)).toBeVisible();
  await button("Auto orbit").click();
  await expect(button("Auto orbit")).toHaveAttribute("aria-pressed", "true");
  await button("View settings").click();
  await page.getByLabel("Reduce motion").check();
  await button("Close").click();
  await expect(button("Auto orbit")).toBeDisabled();
  await button("2D").click();
  await expect(canvas).toHaveCount(0);
  await button("3D").click();
  await expect(canvas).toBeVisible();
  expect(errors).toEqual([]);
});

test("phone layout, no WebGL, pause, resync, manual call and reset", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", {
      value(this: HTMLCanvasElement, type: string, ...args: unknown[]) {
        return type === "webgl2"
          ? null
          : Reflect.apply(original, this, [type, ...args]);
      },
    });
  });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(button("3D")).toBeDisabled();
  await expect(button("Add request")).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await button("Play").click();
  await expect(page.getByText("Passenger boarded")).toBeAttached();
  await button("Pause").click();
  const time = await page.locator(".clock time").innerText();
  await page.reload();
  await expect(page.getByText("Connected")).toBeVisible();
  await expect(page.locator(".clock time")).toHaveText(time);
  await page.getByLabel("Simulation speed").selectOption("10");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await expect(page.locator(".clock time")).toHaveText("00:00:10");
  await button("Add request").click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("To", { exact: true }).selectOption("2");
  await expect(
    dialog.getByRole("button", { name: "Add request" }),
  ).toBeDisabled();
  await dialog.getByLabel("To", { exact: true }).selectOption("0");
  await dialog.getByRole("button", { name: "Add request" }).click();
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await expect(page.locator(".clock time")).toHaveText("00:00:20");
  await button("Reset simulation").click();
  await expect(page.locator(".clock time")).toHaveText("00:00:00");
  await expect(page.getByText("Paused")).toBeVisible();
});

test("a dropped socket recovers the same running session", async ({ page }) => {
  let drop: (() => void) | undefined;
  let connections = 0;
  await page.routeWebSocket("**/api/live", (socket) => {
    connections++;
    const server = socket.connectToServer();
    drop = () => {
      void server.close();
      void socket.close();
    };
  });
  await page.goto("/");
  await expect(page.getByText("Connected")).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByText("Running")).toBeVisible();
  drop!();
  await expect.poll(() => connections).toBeGreaterThan(1);
  await expect(page.getByText("Connected")).toBeVisible();
  await expect(page.getByText("Passenger boarded")).toBeAttached();
  await expect(page.locator(".clock time")).not.toHaveText("00:00:00");
});

test("edit a basement and serve a group in a configured run", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Building and demand" }).click();
  const editor = page.getByRole("dialog");
  await editor.getByLabel("Name", { exact: true }).fill("Courtyard residences");
  await editor.getByRole("button", { name: "Add basement" }).click();
  await editor.getByLabel("Cabin capacity").fill("3");
  await editor.getByLabel("Mode").selectOption("hybrid");
  await editor.getByLabel("Trips per person · hour").fill("0");
  await editor.getByLabel("Demand window (min)").fill("1");
  await editor.getByRole("button", { name: "Apply and start new run" }).click();
  await expect(editor).toHaveCount(0);
  await expect(page.getByText("Courtyard residences")).toBeVisible();
  await expect(page.locator(".annotation")).toHaveCount(5);
  await page.getByRole("button", { name: "2D", exact: true }).click();
  await page.getByRole("button", { name: "Add request", exact: true }).click();
  const request = page.getByRole("dialog");
  await request.getByLabel("From", { exact: true }).selectOption("-1");
  await request.getByLabel("To", { exact: true }).selectOption("2");
  await request.getByLabel("Passengers").fill("3");
  await request.getByRole("button", { name: "Add request" }).click();
  await page.getByLabel("Simulation speed").selectOption("360");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await expect(page.getByText("3 passengers exited")).toBeAttached();
  await expect(page.locator(".clock time").first()).toHaveText("00:01:00");

  await page.getByRole("button", { name: "Building and demand" }).click();
  const exported = page.waitForEvent("download");
  await editor.getByRole("button", { name: "Export JSON" }).click();
  const filename = await (await exported).path();
  expect(filename).toBeTruthy();
  await editor.getByLabel("Import JSON and restart").setInputFiles(filename!);
  await expect(editor).toHaveCount(0);
  await expect(page.locator(".clock time").first()).toHaveText("00:00:00");
  await expect(page.getByText("Courtyard residences")).toBeVisible();
});

test("orthographic camera includes a 20-level building at maximum height", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Building and demand" }).click();
  const floors = Array.from({ length: 20 }, (_, index) => ({
    number: index - 3,
    purpose: index < 3 ? "Parking" : "Residential",
  }));
  await page.getByLabel("Import JSON and restart").setInputFiles({
    name: "tall-building.json",
    mimeType: "application/json",
    buffer: Buffer.from(
      JSON.stringify({
        building: { name: "Tall building", floor_height_cm: 600, floors },
      }),
    ),
  });
  await expect(page.getByText("Tall building")).toBeVisible();
  await page.getByRole("button", { name: "Isometric view" }).click();
  await expect(
    page.getByRole("button", { name: "L16", exact: true }),
  ).toBeInViewport();
  await expect(
    page.getByRole("button", { name: "L-3", exact: true }),
  ).toBeInViewport();
});

test("archive shows run history and validates an imported dataset", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Data archive" }).click();
  const archive = page.getByRole("dialog", { name: "Data archive" });
  const log = archive.getByRole("region", { name: "Recorded run events" });
  await expect(
    log.getByRole("cell", { name: "arrival", exact: true }),
  ).toBeVisible();
  const snapshot = page.waitForEvent("download");
  await archive.getByRole("link", { name: "Export JSON" }).click();
  expect((await snapshot).suggestedFilename()).toContain("floorcast-run-");
  await archive.getByRole("button", { name: "Imported datasets" }).click();
  await archive.getByLabel("Source name").fill("Lobby notebook");
  const file = archive.getByLabel("CSV, JSON or Excel");
  await file.setInputFiles({
    name: "observations.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      "id,time,origin,direction\nbad,2026-01-05T08:30:00Z,3,up\n",
    ),
  });
  await archive.getByRole("button", { name: "Preview import" }).click();
  await expect(
    archive.getByText("Row 2 · Origin is outside the configured building"),
  ).toBeVisible();
  await expect(
    archive.getByRole("button", { name: "Import rows" }),
  ).toBeDisabled();
  await file.setInputFiles({
    name: "observations.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      "id,time,origin,direction\na1,2026-01-05T08:30:00Z,0,up\nb1,2026-01-05T09:00:00Z,2,down\n",
    ),
  });
  await archive.getByRole("button", { name: "Preview import" }).click();
  await expect(
    archive.getByText("2 new · 0 duplicates · 0 invalid"),
  ).toBeVisible();
  await archive.getByRole("button", { name: "Import rows" }).click();
  await expect(
    archive.getByText("Imported 2 · 0 duplicates skipped"),
  ).toBeVisible();
  await expect(
    archive.getByRole("combobox", { name: "Dataset" }),
  ).toContainText("Lobby notebook · v1 · 2 rows");
  await archive.getByLabel("Direction", { exact: true }).selectOption("down");
  const table = archive.getByRole("region", { name: "Dataset observations" });
  await expect(
    table.getByRole("cell", { name: "b1", exact: true }),
  ).toBeVisible();
  await expect(
    table.getByRole("cell", { name: "a1", exact: true }),
  ).toHaveCount(0);
  await file.setInputFiles({
    name: "append.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      "id,time,origin,direction\nc1,2026-01-05T09:05:00Z,1,down\n",
    ),
  });
  await archive.getByRole("button", { name: "Preview import" }).click();
  await archive.getByRole("button", { name: "Import rows" }).click();
  const version = archive.getByRole("combobox", { name: "Through version" });
  await expect(version).toHaveValue("2");
  await expect(archive.getByLabel("Direction", { exact: true })).toHaveValue(
    "down",
  );
  await expect(
    table.getByRole("cell", { name: "c1", exact: true }),
  ).toBeVisible();
  await version.selectOption("1");
  await expect(
    table.getByRole("cell", { name: "b1", exact: true }),
  ).toBeVisible();
  await expect(
    table.getByRole("cell", { name: "c1", exact: true }),
  ).toHaveCount(0);
  await expect(
    archive.getByRole("link", { name: "Export JSON" }),
  ).toHaveAttribute("href", /version=1&/);
  await file.setInputFiles({
    name: "third.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      "id,time,origin,direction\nd1,2026-01-05T09:06:00Z,1,down\n",
    ),
  });
  await archive.getByRole("button", { name: "Preview import" }).click();
  await archive.getByRole("button", { name: "Import rows" }).click();
  await expect(version).toContainText("Latest · v3");
  await expect(version).toHaveValue("1");
  await expect(archive.getByLabel("Direction", { exact: true })).toHaveValue(
    "down",
  );
  const study = page.waitForEvent("download");
  await archive.getByRole("link", { name: "Study ZIP · all rows" }).click();
  expect((await study).suggestedFilename()).toMatch(
    /^floorcast-study-\d+-v1\.zip$/,
  );
  await archive.getByRole("button", { name: "Archive dataset" }).click();
  await archive.getByRole("button", { name: "Confirm archive" }).click();
  await expect(
    archive.getByRole("combobox", { name: "Dataset" }),
  ).toContainText("Archived");
});

test("fleet controls, separate cabins, access denial and urgent service", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("Building and demand").click();
  const dialog = page.getByRole("dialog");
  await dialog
    .getByRole("combobox", { name: "Elevators", exact: true })
    .selectOption("2");
  await dialog.getByLabel("E2 capacity").fill("3");
  await dialog.getByLabel("Start floor").last().selectOption("2");
  await dialog.getByLabel("Service group").last().selectOption("staff");
  await dialog.getByLabel("Allowed riders").last().selectOption("staff");
  await dialog.getByLabel("Staff only L1").check();
  await button("Apply and start new run").click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".annotation.cab")).toHaveCount(2);
  await button("E2").click();
  await expect(page.getByText(/In service · 3 free/)).toBeVisible();
  await button("2D").click();
  await expect(page.locator(".shaft button")).toHaveCount(2);
  for (const role of ["passenger", "staff"]) {
    await button("Add request").click();
    await dialog.getByLabel("To", { exact: true }).selectOption("1");
    await dialog.getByLabel("Rider").selectOption(role);
    await dialog.getByRole("spinbutton", { name: "Passengers" }).fill("3");
    await dialog.getByLabel("Group").selectOption("staff");
    await dialog.getByLabel("Urgent pickup").check();
    await dialog.getByRole("button", { name: "Add request" }).click();
    await expect(dialog).toHaveCount(0);
  }
  await expect(page.getByText("No eligible elevator")).toBeAttached();
  await expect(page.getByText(/joint travel · urgent/)).toBeAttached();
  await expect(page.locator(".car-row").last()).toContainText("moving");
  await page.getByLabel("Simulation speed").selectOption("10");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await expect(page.locator(".pair strong").last()).toHaveText("4");
  await expect(page.getByText("Unserved calls").locator("..")).toContainText(
    "1",
  );
  await expectElevation(page, [2, 1]);
  await page.setViewportSize({ width: 390, height: 844 });
  await button("Building and demand").click();
  await expect(dialog.getByLabel("E2 capacity")).toHaveValue("3");
  expect(await dialog.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(
    0,
  );
  await dialog.getByRole("combobox", { name: "Elevators" }).selectOption("0");
  await button("Apply and start new run").click();
  await expect(page.locator(".car-row")).toHaveCount(1);
  await expect(page.locator(".policy")).toHaveText("FCFS");
  expect(errors).toEqual([]);
});

test("learn pickup origins and rates without leaking a future party", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const dialog = page.getByRole("dialog");
  const panel = page.getByRole("region", { name: "Demand forecast" });
  await button("Building and demand").click();
  await dialog.getByLabel("Mode").selectOption("hybrid");
  await dialog.getByLabel("Demand window (min)").fill("2");
  await dialog.getByLabel("Trips per person · hour").fill("0");
  await dialog.getByLabel("Cabin capacity").fill("3");
  await dialog.getByLabel("Cold start").selectOption("prior");
  await dialog.getByLabel("Prior calls per hour").fill("60");
  await dialog.getByLabel("Prior strength").fill("1");
  await button("Apply and start new run").click();
  await expect(panel.getByText("Prior only")).toBeVisible();
  await expect(panel.getByText("Calls / min").locator("..")).toContainText(
    "1.00",
  );
  await expect(
    panel.getByText("Est. riders / min").locator(".."),
  ).toContainText("—");
  await button("Add request").click();
  await dialog.getByLabel("Passengers").fill("3");
  await dialog.getByRole("button", { name: "Add request" }).click();
  await expect(panel.getByText("1 call", { exact: true })).toBeVisible();
  await expect(panel.locator(".probability").last()).toContainText("58.3%");
  await expect(
    panel.getByText("Est. riders / min").locator(".."),
  ).toContainText("—");
  await page.getByLabel("Simulation speed").selectOption("360");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await panel.getByText("Model evidence").click();
  await expect(panel.getByText("Observed minutes").locator("..")).toContainText(
    "2",
  );
  await expect(panel.getByText("Call MAE").locator("..")).toContainText("0.50");
  await expect(
    panel.getByText("Est. riders / min").locator(".."),
  ).toContainText("1.99");
  await page.reload();
  await expect(panel.getByText("1 call", { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await button("Data archive").click();
  const download = page.waitForEvent("download");
  await dialog.getByRole("link", { name: "Forecast JSON" }).click();
  expect((await download).suggestedFilename()).toMatch(/forecast-\d+\.json$/);
  await button("Close").click();
  await button("Reset simulation").click();
  await expect(panel.getByText("Prior only")).toBeVisible();
});

test("observe, park and reset without adding a second passenger", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("2D").click();
  await button("Building and demand").click();
  const dialog = page.getByRole("dialog");
  const policy = dialog.getByLabel("Parking policy");
  await policy.selectOption("adaptive");
  await expect(dialog.getByLabel("Minimum delay (s)")).toHaveValue("30");
  await expect(dialog.getByLabel("Maximum delay (s)")).toHaveValue("360");
  await policy.selectOption("lobby");
  await expect(dialog.getByLabel("Idle delay (s)")).toHaveValue("180");
  await button("Apply and start new run").click();
  await page.getByLabel("Simulation speed").selectOption("360");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await expect(page.locator(".clock time")).toHaveText("00:03:14");
  await expect(page.getByText("Parking travel").locator("..")).toContainText(
    "2 fl · 1 move",
  );
  await expect(page.getByText("Parked at L0")).toBeVisible();
  await expect(
    page.getByText("lobby · idle 180 s · Return to L0"),
  ).toBeAttached();
  await expect(page.getByText("1 call", { exact: true })).toBeVisible();
  await button("Reset simulation").click();
  await expect(page.getByText("Parking travel").locator("..")).toContainText(
    "0 fl · 0 moves",
  );
});

test("inspect, confirm and clear a simulated elevator fault", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("2D").click();
  await page.getByLabel("Simulation speed").selectOption("360");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await button("Maintenance").click();
  const panel = page.getByRole("dialog", { name: "Maintenance" });
  await expect(panel.locator(".maintenance-state strong")).toHaveText(
    "In service",
  );
  await panel.getByRole("button", { name: "Submit reading" }).click();
  await expect(
    panel.getByRole("list", { name: "Active diagnostic alerts" }),
  ).toContainText("heartbeat age over 5000 ms");
  await expect(panel.locator(".maintenance-state strong")).toHaveText(
    "In service",
  );
  await panel
    .getByRole("button", { name: "Confirm fault and withdraw" })
    .click();
  await expect(panel.locator(".maintenance-state strong")).toHaveText(
    "Offline",
  );
  const restore = panel.getByRole("button", { name: "Restore elevator" });
  await expect(restore).toBeDisabled();
  await panel.getByLabel("Age (ms)").fill("100");
  await panel.getByRole("button", { name: "Submit reading" }).click();
  await expect(restore).toBeEnabled();
  await restore.click();
  await expect(panel.locator(".maintenance-state strong")).toHaveText(
    "In service",
  );
  await expect(
    panel.getByRole("region", { name: "Maintenance history" }),
  ).toContainText("Returned to service");
  await panel.getByRole("button", { name: "Simulate feed outage" }).click();
  await expect(panel.getByText(/Feed unavailable/)).toBeVisible();
});

test("virtual sensors count transfers on the live dashboard", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("2D").click();
  await button("Building and demand").click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Enable virtual sensors").check();
  for (const name of [
    "Miss probability",
    "False detection",
    "Direction error",
    "Load noise SD (kg)",
  ])
    await dialog.getByLabel(name).fill("0");
  await button("Apply and start new run").click();
  const panel = page.getByRole("region", { name: "Virtual sensors" });
  await expect(panel).toContainText("Awaiting transfer");
  await page.getByLabel("Simulation speed").selectOption("10");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await expect(panel).toContainText("Empty confirmed");
  await expect(panel.getByText("Entered / exited").locator("..")).toContainText(
    "0 / 1",
  );
  await button("Reset simulation").click();
  await expect(panel).toContainText("Awaiting transfer");
});

test("hospital preset keeps draft edits, service roles and schedule", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await button("2D").click();
  await button("Building and demand").click();
  const panel = page.getByRole("dialog");
  await panel.getByLabel("Building preset").selectOption("hospital");
  await button("Load preset").click();
  await expect(panel.getByLabel("Name", { exact: true })).toHaveValue(
    "General hospital",
  );
  await expect(panel.getByLabel("Staff only L4")).toBeChecked();
  await expect(panel.getByLabel("Service group").last()).toHaveValue("medical");
  await panel.getByLabel("Urgent share of medical trips").fill("0.5");
  await panel.getByLabel("Demand window (min)").fill("2");
  await panel.getByLabel("Name", { exact: true }).fill("Teaching hospital");
  await button("Apply and start new run").click();
  await expect(panel).toHaveCount(0);
  await page.getByLabel("Simulation speed").selectOption("360");
  await button("Play").click();
  await expect(page.getByText("Complete", { exact: true })).toBeVisible();
  await button("Building and demand").click();
  await expect(panel.getByLabel("Urgent share of medical trips")).toHaveValue(
    "0.5",
  );
  await expect(panel.getByLabel("Name", { exact: true })).toHaveValue(
    "Teaching hospital",
  );
  await expect(panel.getByLabel("Trip rate multiplier").first()).toHaveValue(
    "1.6",
  );
});

test("paired reports survive reload and replay on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const open = () => page.getByRole("button", { name: "Benchmarks" }).click();
  await open();
  const panel = page.getByRole("dialog", { name: "Benchmarks" });
  await panel.getByLabel("Seeds").fill("17,42");
  await panel.getByRole("checkbox", { name: "nearest", exact: true }).uncheck();
  await panel
    .getByRole("combobox", { name: "Group and parking cabin service" })
    .selectOption("collective");
  await panel.getByRole("button", { name: "Run comparison" }).click();
  await expect(panel.getByText("95% interval")).toBeVisible();
  await panel.getByRole("button", { name: "adaptive · 42" }).click();
  await expect(
    panel.getByText("Changed · parking", { exact: true }),
  ).toBeVisible();
  await expect(
    panel.getByText(/Configured dispatch · group · Shared cabin · Parking · adaptive/),
  ).toBeVisible();
  await panel.getByLabel(/Paired change from/).selectOption("worst_origin_ms");
  await expect(panel.getByText(/At cutoff · .* waiting · .* on board/)).toBeVisible();
  await panel.getByLabel("Breakdown").selectOption("Route");
  await expect(panel.locator("caption")).toContainText("destination");
  await expect(panel.getByRole("link", { name: "Metrics CSV" })).toBeVisible();
  expect(
    await panel.evaluate((el) => el.scrollWidth - el.clientWidth),
  ).toBeLessThan(2);
  await page.reload();
  await open();
  await panel.getByLabel("Saved experiments").selectOption({ index: 1 });
  await panel.getByRole("button", { name: "Replay manifest" }).click();
  await expect(panel.getByText("Replay verified")).toBeVisible();
});

test("phone header fits while the live socket reconnects", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.routeWebSocket("**/api/live", () => {});
  await page.goto("/");
  await expect(page.getByText("Reconnecting")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  for (const width of [390, 375, 360, 320]) {
    await page.setViewportSize({ width, height: 844 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
  }
});

test("saved elevation preference defers the Three.js model", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "2D", exact: true }).click();
  const paths: string[] = [];
  page.on("request", (request) => paths.push(new URL(request.url()).pathname));
  await page.reload();
  await expect(
    page.getByRole("button", { name: "2D", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();
  expect(paths.some((path) => /\/Model-.*\.js$/.test(path))).toBe(false);
  await page.getByRole("button", { name: "3D", exact: true }).click();
  await expect(page.locator("canvas")).toBeVisible();
  expect(paths.some((path) => /\/Model-.*\.js$/.test(path))).toBe(true);
});

test("transfer a building to an isolated phone without sharing run history", async ({
  browser,
  page,
}) => {
  await page.goto("/");
  // Keep the phone on its default 3D view without two competing software renderers.
  await page.getByRole("button", { name: "2D", exact: true }).click();
  await expect(page.locator("canvas")).toHaveCount(0);
  await page.getByRole("button", { name: "Building and demand" }).click();
  const editor = page.getByRole("dialog");
  await editor.getByLabel("Name", { exact: true }).fill("Transfer tower");
  const pending = page.waitForEvent("download");
  await editor.getByRole("button", { name: "Export JSON" }).click();
  const file = await pending;
  const desktop = await (await page.request.get("/api/archive")).json();
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 } });
  try {
    await phone.goto(page.url());
    await phone.getByRole("button", { name: "Building and demand" }).click();
    await phone.getByLabel("Import JSON and restart").setInputFiles({
      name: file.suggestedFilename(),
      mimeType: "application/json",
      buffer: await (await import("node:fs/promises")).readFile(await file.path()),
    });
    await expect(phone.getByText("Transfer tower", { exact: true })).toBeVisible();
    const mobile = await (await phone.request.get(new URL("/api/archive", page.url()).href)).json();
    expect(mobile.runs).toHaveLength(2);
    expect(mobile.runs.map((run: { id: number }) => run.id)).not.toContain(desktop.runs[0].id);
    expect(await (await page.request.get("/api/archive")).json()).toEqual(desktop);
  } finally {
    await phone.close();
  }
});

test("recurring forecasts and horizon parking persist across reload", async ({ page }) => {
  await page.goto("/");
  const dialog = page.getByRole("dialog");
  const edit = page.getByRole("button", { name: "Building and demand" });
  await edit.click();
  await dialog.getByRole("combobox", { name: "Mode", exact: true }).selectOption("hybrid");
  await dialog.getByLabel("Forecast method").selectOption("demand-v2");
  await expect(dialog.getByLabel("Half-life (min)")).toHaveValue("40320");
  await dialog.getByLabel("Parking policy").selectOption("horizon");
  await dialog.getByLabel("Arrival probability").selectOption("horizon-v2");
  await dialog.getByRole("button", { name: "Apply and start new run" }).click();
  await expect(dialog).toHaveCount(0);
  await page.reload();
  await edit.click();
  await expect(dialog.getByLabel("Forecast method")).toHaveValue("demand-v2");
  await expect(dialog.getByLabel("Arrival probability")).toHaveValue("horizon-v2");
});
