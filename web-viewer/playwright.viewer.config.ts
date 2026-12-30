// Recorrido de SOFOS Viewer contra el servidor real con datos FIXTURE (`scripts/viewer_fx.py servir --vacio`).
// Exige `npm run build` y JEJ_VIEWER_PAQUETES (ver `viewer_fx.py paquetes`); sin paquetes la prueba se omite.
import { randomBytes } from "node:crypto";
import { defineConfig } from "@playwright/test";

const PUERTO = Number(process.env.JEJ_VIEWER_PUERTO ?? 8795);
// al azar en cada corrida: la heredan el servidor y la prueba; no se guarda ni se muestra
process.env.JEJ_FX_CLAVE ??= randomBytes(18).toString("base64url");

export default defineConfig({
  testDir: "e2e-viewer",
  timeout: 300_000,
  expect: { timeout: 30_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${PUERTO}`,
    channel: "chrome",
    headless: true,
    launchOptions: { args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] },
  },
  webServer: {
    command: `"${process.env.JEJ_PYTHON ?? "python"}" ../scripts/viewer_fx.py servir --vacio --puerto ${PUERTO}`,
    url: `http://127.0.0.1:${PUERTO}/health/`,
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
