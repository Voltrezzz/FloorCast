import { test, expect } from "@playwright/test";

test("Pages subdirectory plays an authentic replay without API calls", async ({
  page,
}) => {
  const api: string[] = [];
  page.on("websocket", (socket) => api.push(socket.url()));
  page.on("request", (request) => {
    if (new URL(request.url()).pathname.includes("/api/"))
      api.push(request.url());
  });
  await page.goto(
    (process.env.FLOORCAST_PAGES_URL ?? "/dist-pages/") + "?classic",
  );
  await expect(page.getByText("Recorded replay")).toBeVisible();
  await expect(page.locator("canvas")).toBeVisible();
  await expect(page.locator(".annotation.cab")).toHaveText(["E1", "E2"]);
  await expect(page.getByRole("button", { name: "Data archive" })).toHaveCount(
    0,
  );
  await page.getByRole("button", { name: "2D", exact: true }).click();
  await page.getByLabel("Simulation speed").selectOption("10");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByText("Passenger exited")).toBeAttached();
  await expect(page.getByText("Complete")).toBeVisible();
  await expect(page.locator(".pair strong")).toHaveText(["0", "5"]);
  await expect(page.locator(".clock time")).toHaveText("00:00:22");
  await page.getByRole("button", { name: "Reset simulation" }).click();
  await expect(page.locator(".clock time")).toHaveText("00:00:00");
  expect(api).toEqual([]);
});

for (const width of [390, 1280]) {
  test(`Matched office replay works without backend at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 850 });
    const unexpected: string[] = [];
    page.on("websocket", (ws) => unexpected.push(ws.url()));
    page.on("request", (r) => {
      if (/\/api\/|\/replay.json|\/Model-/.test(r.url()))
        unexpected.push(r.url());
    });
    page.on("pageerror", (err) => unexpected.push(err.message));
    await page.goto(process.env.FLOORCAST_PAGES_URL ?? "/dist-pages/");
    await expect(
      page.getByRole("region", { name: "Demand forecast" }),
    ).toBeVisible();
    await expect(page.locator(".rc-bar")).toHaveCount(10);
    await expect(page.locator(".rc-drawing")).toHaveCount(2);
    await expect(page.locator(".rc-controls time")).toHaveText("17:50:00");
    await page.getByRole("button", { name: "Play", exact: true }).click();
    await expect(page.locator(".rc-controls time")).not.toHaveText("17:50:00");
    await page.getByRole("button", { name: "Pause" }).click();
    await page.getByRole("button", { name: "18:10" }).click();
    await expect(page.locator(".rc-bar").nth(4)).toContainText("69.8%");
    await page.getByRole("button", { name: /Results/ }).click();
    await expect(page.locator(".rc-kpis strong")).toHaveText([
      "9.87 s",
      "209",
      "7.10 s",
      "229",
    ]);
    await expect(page.locator(".rc-totals span")).toHaveText([
      "70 served",
      "70 served",
    ]);
    await expect(page.locator(".rc-log button")).toHaveCount(22);
    await expect(page.locator(".rc-log button").first()).toContainText(
      "Cover L5",
    );
    await page.locator(".rc-log button").first().click();
    await expect(page.locator(".rc-controls time")).toHaveText("18:18:15");
    await page.getByLabel("Reset comparison").click();
    await expect(page.locator(".rc-controls time")).toHaveText("17:50:00");
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    expect(unexpected).toEqual([]);
  });
}
