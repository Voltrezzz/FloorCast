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
  await page.goto(process.env.FLOORCAST_PAGES_URL ?? "/dist-pages/");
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
