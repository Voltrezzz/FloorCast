import { defineConfig } from "@playwright/test";
import config from "./playwright.config";

export default defineConfig({
  ...config,
  testMatch: "**/pages.spec.ts",
  testIgnore: [],
  use: { ...config.use, baseURL: "http://127.0.0.1:8126" },
  webServer: process.env.FLOORCAST_PAGES_URL
    ? undefined
    : {
        command: ".venv/bin/python -m http.server --bind 127.0.0.1 8126",
        url: "http://127.0.0.1:8126/dist-pages/",
      },
});
