import { defineConfig } from "@playwright/test";
import path from "node:path";
import { exportDir, projectRoot } from "./e2e/helpers";

const inheritedEnv = Object.fromEntries(
  Object.entries(process.env).filter((entry): entry is [string, string] => entry[1] !== undefined),
);

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  fullyParallel: false,
  workers: 1,
  timeout: 45_000,
  expect: { timeout: 6_000 },
  reporter: [["list"]],
  use: {
    baseURL: "http://localhost:5173",
    headless: true,
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: "uv run uvicorn server.main:app --host 127.0.0.1 --port 8080",
      cwd: path.join(projectRoot, "server"),
      env: {
        ...inheritedEnv,
        EXPORT_DIR: exportDir,
        ENV: "development",
        ALLOWED_ORIGIN: "http://localhost:5173",
        PORT: "8080",
      },
      url: "http://127.0.0.1:8080/healthz",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "npm run dev",
      cwd: projectRoot,
      env: inheritedEnv,
      url: "http://localhost:5173",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
