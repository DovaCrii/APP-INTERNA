// CSP y flujo del visor bajo ajustes de producción (encargo 36, T9 del E42): 0 violaciones, 1280 y 360 px, axe.
// Paquetes FIXTURE. No prueba nginx: el intermediario es `scripts/prod_local.py`.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { armarPaquete } from "../e2e/util-paquete";

const RAIZ = resolve(import.meta.dirname, "../..");
const RUTA = "/proyectos/FX-P1/visor/";
const CARPETA = "CSP FX";
const NOMBRES = { NUBE: "Nube FX", IFC: "Modelo FX" } as const;

const sha = (d: Buffer) => createHash("sha256").update(d).digest("hex");

function visor(...args: string[]): void {
  execFileSync("python", ["manage.py", "visor", ...args, "--proyecto", "FX-P1", "--usuario", "fx-topografo"], {
    cwd: join(RAIZ, "server"),
    stdio: "pipe",
  });
}

/** El paquete de las pruebas del visor, completado hasta cumplir `viewer-package-1`. */
function escribirPaquete(tipo: "NUBE" | "IFC"): string {
  const { m, archivos } = armarPaquete(tipo);
  const carpeta = mkdtempSync(join(tmpdir(), "jej-e2e-csp-"));
  Object.assign(m.origen, {
    sha256: sha(Buffer.from(tipo)),
    tamano_bytes: 1,
    unidad_lineal: { nombre: "metre", factor_a_m: 1, fuente: "FIXTURE" },
  });
  if (tipo === "NUBE") {
    const puntos = archivos["octree.bin"].length / 20;
    Object.assign(m.nube, { formato: "POTREE2", codificacion: "DEFAULT", puntos_validos_adim: puntos, escaneos_adim: null, imagenes_no_mostradas_adim: 0 });
    Object.assign(m.nube.resolucion, { original: { paso_m: [0.001, 0.001, 0.001], desplazamiento_m: [0, 0, 0] }, fuente: "FIXTURE" });
    const meta = JSON.parse(archivos["metadata.json"].toString());
    archivos["metadata.json"] = Buffer.from(JSON.stringify({ ...meta, points: puntos }));
  }
  if (tipo === "IFC") Object.assign(m.ifc, { formato: "3DTILES_1_1_GLB", esquema: "IFC4", distancia_max_al_origen_m: 10, elementos_con_geometria_adim: m.ifc.elementos_publicados_adim + m.ifc.omitidos.length });
  m.herramientas = [{ nombre: "FIXTURE-convertidor", version: "FIXTURE-0" }];
  m.archivos = Object.entries(archivos).map(([ruta, d]) => ({ ruta, tamano_bytes: d.length, sha256: sha(d) }));
  for (const [ruta, d] of Object.entries(archivos)) {
    mkdirSync(dirname(join(carpeta, ruta)), { recursive: true });
    writeFileSync(join(carpeta, ruta), d);
  }
  writeFileSync(join(carpeta, "paquete.json"), JSON.stringify(m));
  return carpeta;
}

/** Junta las violaciones de CSP de todas las páginas, y los errores de JavaScript. */
async function vigilar(page: Page): Promise<string[]> {
  const fallas: string[] = [];
  await page.exposeFunction("violacionCsp", (v: string) => fallas.push(v));
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (e) => (window as any).violacionCsp(`${e.effectiveDirective} ${e.blockedURI}`));
  });
  page.on("pageerror", (e) => fallas.push(e.message));
  page.on("console", (m) => m.text().includes("Content Security Policy") && fallas.push(m.text()));
  return fallas;
}

async function revisar(page: Page, captura: string): Promise<void> {
  const axe = await new AxeBuilder({ page }).analyze();
  expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id), captura).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), `${captura}: desborde`).toBeLessThanOrEqual(0);
  await page.screenshot({ path: `capturas/prod/${captura}.png` });
}

async function ingresar(page: Page, next: string): Promise<void> {
  await page.goto(`/ingresar/?next=${encodeURIComponent(next)}`);
  await page.locator("#us").fill("fx-dos-proyectos");
  await page.locator("#cl").fill(process.env.JEJ_FX_CLAVE!);
  await page.getByRole("button", { name: "Ingresar" }).click();
}

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  visor("carpeta", "--ruta", CARPETA);
  for (const tipo of ["NUBE", "IFC"] as const) visor("publicar", escribirPaquete(tipo), "--carpeta", CARPETA, "--nombre", NOMBRES[tipo]);
});

test("el detector sí ve una violación (control negativo)", async ({ page }) => {
  const fallas = await vigilar(page);
  await page.goto("/ingresar/");
  await page.evaluate(() => {
    const s = document.createElement("script");
    s.textContent = "window.__enLinea = 1";
    document.head.append(s);
  });
  await expect.poll(() => fallas.join("\n")).toContain("script-src");
  expect(await page.evaluate(() => (window as any).__enLinea)).toBeUndefined();
});

test("cabeceras, cookies seguras y rutas cerradas", async ({ page, request }) => {
  const r = await request.get("/ingresar/");
  expect(r.headers()["content-security-policy"]).toContain("default-src 'self'");
  expect(r.headers()["strict-transport-security"]).toBeTruthy();
  await ingresar(page, RUTA);
  await expect(page.getByRole("heading", { level: 1, name: "Archivos 3D" })).toBeVisible();
  const cookies = await page.context().cookies();
  expect(cookies.length).toBeGreaterThan(0);
  expect(cookies.filter((c) => !c.secure).map((c) => c.name)).toEqual([]);
  for (const ruta of ["/admin/", "/api/docs", "/_e2e/login/fx-topografo/"]) expect((await request.get(ruta)).status(), ruta).toBe(404);
});

for (const [ancho, alto] of [[1280, 800], [360, 800]] as const) {
  test(`${ancho} px: ingresar, abrir nube e IFC, usar el visor y volver sin violaciones`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    const fallas = await vigilar(page);
    await ingresar(page, RUTA);
    await page.getByRole("navigation", { name: "Carpetas" }).getByRole("link", { name: CARPETA }).click();
    await revisar(page, `lista-${ancho}`);
    for (const [tipo, nombre] of Object.entries(NOMBRES)) {
      const datos = page.waitForResponse((x) => x.url().includes("/visor/datos/") && /\.(bin|glb)$/.test(x.url()));
      await page.getByRole("row").filter({ hasText: nombre }).getByRole("link", { name: "Abrir" }).click();
      expect((await datos).headers()["x-content-type-options"]).toBe("nosniff");
      await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
      await expect(page.locator("#estado")).toBeHidden();
      await page.getByRole("button", { name: /^Medir/ }).first().click();
      await revisar(page, `visor-${tipo}-${ancho}`);
      await page.getByRole("button", { name: /^Cortar/ }).first().click();
      await page.locator("#volver").click();
    }
    expect(fallas).toEqual([]);
  });
}

test("pantallas de gestión sin violaciones", async ({ page }) => {
  const fallas = await vigilar(page);
  await ingresar(page, "/inicio/");
  for (const ruta of ["/inicio/", "/proyectos/FX-P1/", "/proyectos/FX-P1/seguimiento/incidencias/", "/proyectos/FX-P1/seguimiento/avance/", "/proyectos/FX-P1/seguimiento/actividad/", RUTA]) {
    const r = await page.goto(ruta);
    expect(r!.status(), ruta).toBe(200);
    await page.waitForLoadState("networkidle");
  }
  expect(fallas).toEqual([]);
});
