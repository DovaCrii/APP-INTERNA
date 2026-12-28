// Archivos 3D (encargo 42, T7): ingresar → carpeta → abrir → volver a la misma fila, a 1280 y 360 px, con el visor
// compilado (`pixi run build-visor` y `sync-estaticos`) y los datos entregados por Django. El paquete es FIXTURE,
// se fabrica aquí y se publica con `manage.py visor`. No prueba la CSP del despliegue (T9).
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { armarPaquete } from "../e2e/util-paquete";
import { desborde } from "./medidas";

const RAIZ = resolve(import.meta.dirname, "../..");
const RUTA = "/proyectos/FX-P1/visor/";
const CARPETA = "02 Nubes FX";
const NOMBRE = "Patio FX sintético";
const CAPTURAS = "capturas/gestion";

const sha = (d: Buffer) => createHash("sha256").update(d).digest("hex");

function visor(...args: string[]): void {
  execFileSync("python", ["manage.py", "visor", ...args], {
    cwd: join(RAIZ, "server"),
    stdio: "pipe",
    env: {
      ...process.env,
      DJANGO_SETTINGS_MODULE: "config.settings.e2e",
      JEJ_E2E_LOGIN: "1",
      PYTHONPATH: [join(RAIZ, "server"), join(RAIZ, "worker")].join(delimiter),
    },
  });
}

/** El paquete de las pruebas del visor, completado hasta cumplir `viewer-package-1`. */
function escribirPaquete(): string {
  const { m, archivos } = armarPaquete("NUBE");
  const carpeta = mkdtempSync(join(tmpdir(), "jej-e2e-paquete-"));
  const puntos = archivos["octree.bin"].length / 20;
  Object.assign(m.origen, {
    sha256: sha(archivos["octree.bin"]),
    tamano_bytes: archivos["octree.bin"].length,
    unidad_lineal: { nombre: "metre", factor_a_m: 1, fuente: "FIXTURE" },
  });
  Object.assign(m.nube, {
    formato: "POTREE2",
    codificacion: "DEFAULT",
    puntos_validos_adim: puntos,
    escaneos_adim: null,
    imagenes_no_mostradas_adim: 0,
  });
  Object.assign(m.nube.resolucion, { original: { paso_m: [0.001, 0.001, 0.001], desplazamiento_m: [0, 0, 0] }, fuente: "FIXTURE" });
  const meta = JSON.parse(archivos["metadata.json"].toString());
  archivos["metadata.json"] = Buffer.from(JSON.stringify({ ...meta, points: puntos }));
  m.herramientas = [{ nombre: "FIXTURE-convertidor", version: "FIXTURE-0" }];
  m.archivos = Object.entries(archivos).map(([ruta, d]) => ({ ruta, tamano_bytes: d.length, sha256: sha(d) }));
  for (const [ruta, d] of Object.entries(archivos)) {
    mkdirSync(dirname(join(carpeta, ruta)), { recursive: true });
    writeFileSync(join(carpeta, ruta), d);
  }
  writeFileSync(join(carpeta, "paquete.json"), JSON.stringify(m));
  return carpeta;
}

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  const quien = ["--proyecto", "FX-P1", "--usuario", "fx-topografo"];
  visor("carpeta", "--ruta", CARPETA, ...quien);
  visor("publicar", escribirPaquete(), "--carpeta", CARPETA, "--nombre", NOMBRE, ...quien);
});

for (const [ancho, alto] of [[1280, 800], [360, 800]] as const) {
  test(`${ancho}×${alto}: ingresar, carpeta, abrir y volver a la misma fila`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    const errores: string[] = [];
    page.on("pageerror", (e) => errores.push(e.message));
    await page.goto(`/_e2e/login/fx-topografo/?next=${encodeURIComponent(RUTA)}`);
    await expect(page.getByRole("heading", { level: 1, name: "Archivos 3D" })).toBeVisible();
    await page.getByRole("navigation", { name: "Carpetas" }).getByRole("link", { name: CARPETA }).click();
    const fila = page.getByRole("row").filter({ hasText: NOMBRE });
    await expect(fila).toContainText("Sin declarar");
    const d = await desborde(page);
    expect(d.scrollWidth, "desborde horizontal").toBeLessThanOrEqual(d.innerWidth);
    const axe = await new AxeBuilder({ page }).analyze();
    expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
    await page.screenshot({ path: `${CAPTURAS}/archivos3d-lista-${ancho}.png`, fullPage: true });

    await fila.getByRole("link", { name: "Abrir" }).click();
    await expect(page.locator("#nombre")).toHaveText(NOMBRE);
    // los datos llegan desde Django (manifiesto completo y rangos) y la escena termina de cargar
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
    await expect(page.locator("#estado")).toBeHidden();
    await page.screenshot({ path: `${CAPTURAS}/archivos3d-visor-${ancho}.png` });

    await page.locator("#volver").click();
    await expect(page).toHaveURL(/\/visor\/\?carpeta=\d+#archivo-\d+$/);
    await expect(page.locator("tr:target")).toContainText(NOMBRE);
    expect(errores).toEqual([]);
  });
}

test("sin sesión los datos responden 401 y el Mandante no ve la sección", async ({ page, request }) => {
  expect((await request.get(`${RUTA}datos/00000000-0000-0000-0000-000000000000/paquete.json`, { maxRedirects: 0 })).status()).toBe(401);
  await page.goto(`/_e2e/login/fx-mandante/?next=${encodeURIComponent(RUTA)}`);
  await expect(page.getByText("Página no encontrada.")).toBeVisible();
});
