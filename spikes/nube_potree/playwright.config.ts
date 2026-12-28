import { defineConfig } from "@playwright/test";

// Chrome instalado (no se descargan navegadores); WebGL por software como el visor. Puerto propio 5197.
export default defineConfig({
  testDir: ".",
  testMatch: "spike.spec.ts",
  timeout: 300_000,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:5197",
    channel: "chrome",
    headless: true,
    viewport: { width: 1280, height: 800 },
    launchOptions: {
      args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--enable-precise-memory-info"],
    },
  },
  webServer: { command: "npx vite", url: "http://127.0.0.1:5197", reuseExistingServer: false, timeout: 60_000 },
});
