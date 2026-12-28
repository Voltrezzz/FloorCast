import { expectElevation } from "./elevation";
import { execFileSync } from "node:child_process";
import { test, expect, type WebSocketRoute } from "@playwright/test";
import type { View } from "../web/session";

test("two paused cars retain their server positions across views and reconnect", async ({
  page,
}) => {
  const frames: View[] = JSON.parse(
    execFileSync(
      ".venv/bin/python",
      [
        "-c",
        "from scripts.pages_replay import frames, json; print(json.dumps([f for f in frames() if f['time_ms'] in (0,4000,5000)]))",
      ],
      { encoding: "utf8" },
    ),
  );
  let current = frames[0];
  let socket: WebSocketRoute | undefined;
  let connections = 0;
  await page.route("**/api/view", (route) => route.fulfill({ json: current }));
  await page.routeWebSocket("**/api/live", (ws) => {
    socket = ws;
    connections++;
    ws.send(JSON.stringify(current));
  });
  await page.goto("/");
  await expect(page.getByText("Connected")).toBeVisible();
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(page.locator(".annotation.cab")).toHaveCount(2);
  await expect
    .poll(() => button("E1").evaluate((el) => el.style.transform))
    .not.toBe("");
  await button("Front elevation").click();
  const y = (name: string) =>
    button(name).evaluate((el) => el.getBoundingClientRect().y);
  await expect
    .poll(async () => (await y("L0")) - (await y("L5")))
    .toBeGreaterThan(100);
  const pitch = ((await y("L0")) - (await y("L5"))) / 5;
  const origins = [await y("E1"), await y("E2")];
  const check3D = async (a: number, b: number) => {
    for (const [i, d] of [a, b].entries()) {
      await expect
        .poll(async () =>
          Math.abs(origins[i] - (await y("E" + (i + 1))) - d * pitch),
        )
        .toBeLessThan(2);
    }
  };
  const send = (index: number) => {
    current = { ...frames[index], cursor: current.cursor + 1 };
    socket!.send(JSON.stringify(current));
  };
  send(1);
  // E1 started at 3 s (2 s/floor), E2 at 3.5 s (1.5 s/floor).
  await check3D(0.5, -1 / 3);
  await socket!.close();
  await expect.poll(() => connections).toBe(2);
  await check3D(0.5, -1 / 3);
  send(2);
  await check3D(1, -1);
  await button("2D").click();
  await expectElevation(page, [1, 4]);
  // Replay the trace from the beginning on a narrow viewport.
  await page.setViewportSize({ width: 390, height: 844 });
  send(0);
  await expectElevation(page, [0, 5]);
  send(1);
  await expectElevation(page, [0.5, 5 - 1 / 3]);
});
