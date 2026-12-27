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
