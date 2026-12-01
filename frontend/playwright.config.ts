import fs from "node:fs";
import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

// Load local bootstrap credentials for Playwright without hardcoding secrets
const backendEnvPath = path.resolve(__dirname, "../backend/.env");
if (!process.env.E2E_ADMIN_PASSWORD && fs.existsSync(backendEnvPath)) {
  const envContent = fs.readFileSync(backendEnvPath, "utf8");
  for (const line of envContent.split(/\r?\n/)) {
    const [key, ...rest] = line.split("=");
    const val = rest.join("=").trim().replace(/^['"]|['"]$/g, "");
    if (key === "BOOTSTRAP_ADMIN_EMAIL" && !process.env.E2E_ADMIN_EMAIL) {
      process.env.E2E_ADMIN_EMAIL = val;
    } else if (key === "BOOTSTRAP_ADMIN_PASSWORD" && !process.env.E2E_ADMIN_PASSWORD) {
      process.env.E2E_ADMIN_PASSWORD = val;
    }
  }
}

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 120_000,
  retries: 1,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
