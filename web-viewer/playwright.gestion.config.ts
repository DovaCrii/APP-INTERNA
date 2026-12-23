import { randomBytes } from "node:crypto";
import { defineConfig } from "@playwright/test";

// Clave al azar por corrida para las cuentas FIXTURE con ingreso real (encargo 31): la heredan el servidor y los workers.
process.env.JEJ_FX_CLAVE ??= randomBytes(18).toString("base64url");

// E2E de las pantallas de gestión (Django, ADR 0035). Servidor FIXTURE propio (tarea pixi `dev-fx`: base nueva, migrar, sembrar y servir con
// config.settings.e2e). Se usa el Chrome ya instalado. Una sola corrida a la vez (workers 1); las capturas van a capturas/gestion/ (no se versionan).
export default defineConfig({
  testDir: "e2e-gestion",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:8791",
    channel: "chrome",
    headless: true,
    viewport: { width: 1280, height: 800 },
    // Trazas solo si falla (ficha E-H2 T1): el job e2e-gestion de CI las sube como artefacto.
    trace: "retain-on-failure",
  },
  webServer: {
    command: "pixi run dev-fx",
    url: "http://127.0.0.1:8791/health/",
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
