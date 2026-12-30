import { randomBytes } from "node:crypto";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { defineConfig } from "@playwright/test";

// E2E de CSP con ajustes de PRODUCCIÓN (encargo 36, T9 del E42). Servidor FIXTURE `scripts/prod_local.py`.
// Antes: `npm run build` y `python scripts/sync_estaticos.py`. Todo lo de abajo son valores FIXTURE de prueba.
const azar = () => randomBytes(48).toString("base64url"); // 64 caracteres; la clave de Django exige 50
const trabajo = join(tmpdir(), "jej-e2e-prod");
const raiz = resolve(import.meta.dirname, "..");

Object.assign(process.env, {
  JEJ_PROD_LOCAL: "1",
  DJANGO_SETTINGS_MODULE: "prod_local_ajustes",
  JEJ_SECRET_KEY: process.env.JEJ_SECRET_KEY ?? azar(),
  JEJ_CLAVE_SEUDONIMO: process.env.JEJ_CLAVE_SEUDONIMO ?? azar(),
  JEJ_FX_CLAVE: process.env.JEJ_FX_CLAVE ?? azar(),
  JEJ_ENTORNO: "PRUEBA",
  JEJ_ALLOWED_HOSTS: "127.0.0.1",
  JEJ_CSRF_TRUSTED_ORIGINS: "http://127.0.0.1:8792",
  JEJ_HSTS_SECONDS: "3600",
  JEJ_HSTS_INCLUDE_SUBDOMAINS: "0",
  JEJ_HSTS_PRELOAD: "0",
  JEJ_STATIC_ROOT: join(trabajo, "estaticos"),
  JEJ_ALMACEN_DIR: join(trabajo, "almacen"),
  JEJ_PAQUETES_DIR: join(trabajo, "paquetes"),
  JEJ_PAQUETES_ACCEL: "/_paquetes/",
  JEJ_REGISTRO_PRUEBA: join(trabajo, "aplicacion.log"),
  // los exige `db.py`; `prod_local_ajustes` cambia la base a la SQLite FIXTURE
  JEJ_DB_ENGINE: "postgresql",
  JEJ_DB_NAME: "fx",
  JEJ_DB_USER: "fx",
  JEJ_DB_HOST: "db.fixture.invalid",
  JEJ_DB_PASSWORD: "x-de-prueba",
  JEJ_DB_SSLMODE: "require",
  JEJ_DB_POOL_MIN: "1",
  JEJ_DB_POOL_MAX: "2",
  PYTHONPATH: [join(raiz, "scripts"), join(raiz, "server"), join(raiz, "worker")].join(process.platform === "win32" ? ";" : ":"),
});

export default defineConfig({
  testDir: "e2e-prod",
  timeout: 90_000,
  expect: { timeout: 20_000 },
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:8792", channel: "chrome", headless: true },
  webServer: {
    command: "python ../scripts/prod_local.py",
    url: "http://127.0.0.1:8792/health/",
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
