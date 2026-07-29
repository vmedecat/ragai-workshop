import { defineConfig, devices } from "@playwright/test";

// Cadence « Human » (E2E_HUMAN=1) : rythme plus lent et délibéré pour les démos.
const SLOW = !!process.env.E2E_HUMAN;

export default defineConfig({
  testDir: "./tests",
  outputDir: "./test-results",
  timeout: 180_000,
  expect: { timeout: 15_000 },
  reporter: [["list"]],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || "http://127.0.0.1:8000",
    viewport: { width: 1440, height: 900 },
    // Enregistrement vidéo natif Playwright → WebM (converti en mp4/gif ensuite).
    video: { mode: "on", size: { width: 1440, height: 900 } },
    actionTimeout: 20_000,
    launchOptions: { slowMo: SLOW ? 320 : 130 },
  },
  projects: [{ name: "user-stories", use: { ...devices["Desktop Chrome"] } }],
});
