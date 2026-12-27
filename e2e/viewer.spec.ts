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
  await expect(page.getByText("Complete")).toBeVisible();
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
  await expect(page.getByText("Complete")).toBeVisible();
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
  await expect(page.getByText("Complete")).toBeVisible();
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
