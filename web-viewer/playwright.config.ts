import { defineConfig } from "@playwright/test";

// Se usa el Chrome ya instalado (channel "chrome"): no se descargan navegadores. WebGL por software (SwiftShader).
export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  // Las capturas de revisión (@capturas) no corren en el e2e normal; la tarea pixi `capturas-visor` fija CAPTURAS=1.
  grep: process.env.CAPTURAS ? /@capturas/ : undefined,
  grepInvert: process.env.CAPTURAS ? undefined : /@capturas/,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:5174",
    channel: "chrome",
    headless: true,
    trace: "retain-on-failure", // ficha flaky 2026-12-14 (T1): traza solo de las pruebas que fallan, para diagnosticar D6/T4 D7 en CI
    viewport: { width: 1280, height: 800 },
    launchOptions: { args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] },
  },
  webServer: {
    command: "npx vite --mode test --port 5174 --strictPort",
    url: "http://127.0.0.1:5174",
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
