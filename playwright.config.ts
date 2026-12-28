import { existsSync } from "node:fs";
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  testIgnore: "**/pages.spec.ts",
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  use: {
    actionTimeout: 8000,
    baseURL: "http://127.0.0.1:8123",
    launchOptions: {
      executablePath: ["/usr/bin/google-chrome", "/usr/bin/chromium"].find(
        (path) => existsSync(path),
      ),
      args: ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
    },
  },
  webServer: {
    env: { FLOORCAST_DATABASE: ":memory:" },
    command: ".venv/bin/python -m uvicorn floorcast.api:app --port 8123",
    url: "http://127.0.0.1:8123/",
  },
});
