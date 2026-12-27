import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 150000,
  use: {
    baseURL: process.env.DEMO_URL || "http://127.0.0.1:3000",
    channel: "chrome",
    viewport: { width: 1440, height: 1000 },
  },
  expect: { timeout: 30000 },
});
