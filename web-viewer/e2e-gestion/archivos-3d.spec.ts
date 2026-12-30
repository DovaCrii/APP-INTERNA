// Archivos 3D (encargo 42, T7): ingresar → carpeta → abrir → volver a la misma fila, a 1280 y 360 px, con el visor
// compilado (`pixi run build-visor` y `sync-estaticos`) y los datos entregados por Django. El paquete es FIXTURE,
// se fabrica aquí y se publica con `manage.py visor`. No prueba la CSP del despliegue (T9).
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { armarPaquete } from "../e2e/util-paquete";
import { desborde } from "./medidas";

const RAIZ = resolve(import.meta.dirname, "../..");
const RUTA = "/proyectos/FX-P1/visor/";
const CARPETA = "02 Nubes FX";
const NOMBRE = "Patio FX sintético";
const CAPTURAS = "capturas/gestion";
const NIVEL3 = "01 Modelos FX/Obra gruesa FX/Sector norte FX";
const VACIA = "03 Vacía FX";
const LARGO = "Patio FX sintético con un nombre muy largo ".padEnd(100, "x");
const DANADO = "Patio FX dañado";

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
function escribirPaquete(id?: string): string {
  const { m, archivos } = armarPaquete("NUBE");
  if (id) m.id = id;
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
  visor("carpeta", "--ruta", NIVEL3, ...quien);
  visor("carpeta", "--ruta", VACIA, ...quien);
  visor("publicar", escribirPaquete(), "--carpeta", NIVEL3, "--nombre", LARGO, ...quien);
  visor("publicar", escribirPaquete("FX-PAQ-DANADO"), "--carpeta", NIVEL3, "--nombre", DANADO, ...quien);
  danar("FX-PAQ-DANADO");
});

/** Altera un byte de la copia publicada y pasa la verificación, que la marca DAÑADA y termina en 1. */
function danar(id: string): void {
  const raiz = process.env.JEJ_PAQUETES_DIR ?? join(RAIZ, "server/.local/paquetes");
  const carpetas = readdirSync(raiz).filter((n) => {
    try {
      return JSON.parse(readFileSync(join(raiz, n, "paquete.json"), "utf8")).id === id;
    } catch {
      return false;
    }
  });
  // con la base recién creada solo se marca la copia registrada; las de corridas anteriores no tienen registro
  for (const n of carpetas) writeFileSync(join(raiz, n, "octree.bin"), "x");
  expect(() => visor("verificar", "--proyecto", "FX-P1")).toThrow();
}

async function revisar(page: Page, captura: string): Promise<void> {
  const d = await desborde(page);
  expect(d.scrollWidth, `${captura}: desborde horizontal`).toBeLessThanOrEqual(d.innerWidth);
  const axe = await new AxeBuilder({ page }).analyze();
  expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
  await page.screenshot({ path: `${CAPTURAS}/archivos3d-${captura}.png`, fullPage: true });
}

const entrar = (page: Page, usuario: string, ruta: string) => page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
const carpeta = (page: Page, nombre: string) => page.getByRole("navigation", { name: "Carpetas" }).getByRole("link", { name: nombre });

for (const [ancho, esquema] of [[1280, "light"], [1024, "light"], [360, "light"], [1280, "dark"], [360, "dark"]] as const) {
  const sufijo = `${ancho}${esquema === "dark" ? "-oscuro" : ""}`;
  test(`C6 ${sufijo}: dañado, tres niveles, nombre largo, carpeta y proyecto vacíos`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await page.emulateMedia({ colorScheme: esquema });
    await entrar(page, "fx-topografo", RUTA);
    await carpeta(page, "Sector norte FX").click();
    const danada = page.getByRole("row").filter({ hasText: DANADO });
    await expect(danada).toContainText("No disponible: falló la verificación.");
    await expect(danada.getByRole("link")).toHaveCount(0);
    const fila = page.getByRole("row").filter({ hasText: LARGO });
    await expect(fila).toContainText("Nube LAZ");
    const abrir = fila.getByRole("link", { name: "Abrir" });
    if (ancho === 1024) {
      const region = (await page.locator(".tabla-region").boundingBox())!;
      const caja = (await abrir.boundingBox())!;
      expect(caja.x + caja.width, "«Abrir» queda a la vista").toBeLessThanOrEqual(region.x + region.width);
    }
    if (ancho === 360) {
      expect((await abrir.boundingBox())!.height).toBeGreaterThanOrEqual(44);
      expect((await carpeta(page, VACIA).boundingBox())!.height).toBeGreaterThanOrEqual(44);
      expect((await page.locator(".archivos__carpetas ul").boundingBox())!.height).toBeLessThanOrEqual(176);
    }
    await revisar(page, `lista-estados-${sufijo}`);
    await carpeta(page, VACIA).click();
    await expect(page.getByText("Esta carpeta no tiene archivos.")).toBeVisible();
    await revisar(page, `carpeta-vacia-${sufijo}`);
    await entrar(page, "fx-dos-proyectos", "/proyectos/FX-P2/visor/");
    await expect(page.getByText("Todavía no hay archivos publicados.")).toBeVisible();
    await revisar(page, `proyecto-vacio-${sufijo}`);
  });
}

for (const [ancho] of [[1280], [360]] as const) {
  test(`C6 ${ancho}: retorno a la fila, carga parcial y falla de verificación`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, "fx-topografo", RUTA);
    await carpeta(page, "Sector norte FX").click();
    const fila = page.getByRole("row").filter({ hasText: LARGO });
    const id = (await page.getByRole("row").filter({ hasText: DANADO }).getAttribute("id"))!.replace("archivo-", "");
    let pedidos = 0;
    await page.route("**/octree.bin", async (route) => (++pedidos === 1 ? route.continue() : new Promise(() => {})));
    await fila.getByRole("link", { name: "Abrir" }).click();
    await expect(page.locator(".detalle")).toHaveText("Cargando detalle…", { timeout: 30_000 });
    await expect(page.locator("#estado")).toBeHidden();
    await revisar(page, `visor-parcial-${ancho}`);
    await page.locator("#volver").click();
    await expect(page.locator("tr:target")).toContainText(LARGO);
    if (ancho === 360) {
      const marca = await page.locator("tr:target").evaluate((tr) => [getComputedStyle(tr).outlineStyle, getComputedStyle(tr.querySelector("td")!).boxShadow]);
      expect(marca).toEqual(["solid", "none"]);
      // cada dato queda debajo del anterior y «Abrir» dentro de su bloque
      const bordes = await page.locator("tr:target").evaluate((tr) => [tr, ...tr.children, tr.querySelector("a")!].map((x) => x.getBoundingClientRect()).map((r) => [r.top, r.bottom]));
      const [bloque, ...celdas] = bordes;
      const boton = celdas.pop()!;
      for (let i = 1; i < celdas.length; i++) expect(celdas[i][0]).toBeGreaterThanOrEqual(celdas[i - 1][1] - 0.5);
      expect(boton[1]).toBeLessThanOrEqual(bloque[1]);
      expect(await page.locator("tr:target th").evaluate((x) => x.scrollHeight - x.clientHeight)).toBeLessThanOrEqual(0);
    }
    await revisar(page, `retorno-${ancho}`);
    await page.unroute("**/octree.bin");
    await page.goto(`${RUTA}${id}/`);
    await expect(page.getByRole("alert")).toContainText("no pasó la verificación", { timeout: 30_000 });
    await revisar(page, `visor-verificacion-${ancho}`);
  });
}

for (const [nombre, tactil, minimo] of [["mouse", false, 24], ["táctil", true, 44]] as const) {
  test(`Resumen: los enlaces de sección miden al menos ${minimo} px (${nombre})`, async ({ browser, baseURL }) => {
    const contexto = await browser.newContext({ baseURL, hasTouch: tactil, isMobile: tactil, viewport: { width: 360, height: 800 } });
    const page = await contexto.newPage();
    await entrar(page, "fx-topografo", "/proyectos/FX-P1/");
    const altos = await page.locator(".secciones-resumen a").evaluateAll((a) => a.map((x) => x.getBoundingClientRect().height));
    expect(altos.length).toBeGreaterThan(0);
    expect(Math.min(...altos)).toBeGreaterThanOrEqual(minimo);
    await contexto.close();
  });
}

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

for (const ancho of [1280, 360] as const) {
  test(`E42b menú de usuario en el visor a ${ancho}: ${ancho === 360 ? "dentro de «Más»" : "en la cabecera"} y cierra la sesión`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, "fx-topografo", RUTA);
    await carpeta(page, CARPETA).click();
    await page.getByRole("row").filter({ hasText: NOMBRE }).getByRole("link", { name: "Abrir" }).click();
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
    const menu = page.locator("details.menu-usuario");
    await expect(menu).toHaveCount(1);
    if (ancho === 360) {
      await expect(page.locator("header details.menu-usuario")).toHaveCount(0);
      await expect(menu).toBeHidden(); // control negativo: cerrado «Más», no se ve
      await page.getByRole("button", { name: "Más" }).click();
      await expect(page.locator("#mas")).toBeVisible();
    } else {
      await expect(page.locator("#btn-mas")).toBeHidden(); // control negativo: ancho no usa «Más»
      await expect(page.locator("header details.menu-usuario")).toHaveCount(1);
      await menu.locator("summary").click();
    }
    await expect(menu.locator("summary")).toHaveText("Usuario: fx-topografo");
    for (const nombre of ["Cambiar contraseña", "Segundo factor"]) {
      const enlace = menu.getByRole("link", { name: nombre });
      await expect(enlace).toBeVisible();
      expect((await enlace.boundingBox())!.height).toBeGreaterThanOrEqual(ancho === 360 ? 44 : 24);
    }
    const axe = await new AxeBuilder({ page }).analyze();
    expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
    await page.screenshot({ path: `capturas/e42b/visor-menu-${ancho}.png` });
    await page.emulateMedia({ colorScheme: "dark" });
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState === "finished"));
    await page.screenshot({ path: `capturas/e42b/visor-menu-${ancho}-oscuro.png` });
    await page.emulateMedia({ colorScheme: "light" });
    // el visor de datos es siempre oscuro (ADR 0050): el cambio de tema no se ofrece en su menú
    await expect(menu.getByRole("button", { name: /^Tema/ })).toBeHidden();
    await menu.getByRole("button", { name: "Cerrar sesión" }).click();
    await expect(page.getByText("Sesión cerrada.")).toBeVisible();
  });
}

for (const [elegido, sistema] of [["oscuro", "light"], ["claro", "dark"], [null, "light"]] as const) {
  test(`E42b tema del portal en el visor antes de dibujar: ${elegido ?? "automático (control negativo)"}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: sistema });
    await entrar(page, "fx-topografo", RUTA);
    if (elegido) await page.evaluate((t) => localStorage.setItem("jej.tema", t), elegido);
    await carpeta(page, CARPETA).click();
    const enlace = page.getByRole("row").filter({ hasText: NOMBRE }).getByRole("link", { name: "Abrir" });
    // sin el código del visor solo actúa el script de <head>: el tema ya está puesto antes de dibujar nada
    await page.route("**/static/visor/**/*.js", (route) => route.abort());
    await enlace.click();
    await expect(page.locator("#visor")).toBeAttached();
    expect(await page.locator("html").getAttribute("data-tema")).toBe(elegido);
    await page.unroute("**/static/visor/**/*.js");
    await page.reload();
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
    expect(await page.locator("html").getAttribute("data-tema")).toBe(elegido);
    await page.screenshot({ path: `capturas/e42b/visor-tema-${elegido ?? "auto"}.png` });
  });
}

for (const ancho of [1280, 360] as const) {
  test(`E42b Inicio a ${ancho}: Archivos 3D publicados recientemente, con «Abrir»`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, "fx-topografo", "/inicio/");
    const seccion = page.locator("section").filter({ has: page.getByRole("heading", { name: "Archivos 3D publicados recientemente" }) });
    await expect(seccion.getByRole("link", { name: `Abrir en SOFOS Viewer ${NOMBRE}`, exact: true })).toHaveCount(1);
    await expect(page.getByText("procese el MDT")).toHaveCount(0);
    await seccion.scrollIntoViewIfNeeded();
    await revisar(page, `inicio-${ancho}`);
    const abrir = seccion.getByRole("link", { name: `Abrir en SOFOS Viewer ${NOMBRE}`, exact: true });
    const alto = (await abrir.boundingBox())!.height;
    if (ancho === 360) expect(alto).toBeGreaterThanOrEqual(44);
    else {
      // control: con mouse y ancho, la regla no cambia el alto compacto
      expect(alto).toBeLessThan(44);
      await seccion.locator("table").evaluate((t) => t.classList.remove("archivos-recientes"));
      expect((await abrir.boundingBox())!.height).toBe(alto);
    }
    await seccion.getByRole("link", { name: `Abrir en SOFOS Viewer ${NOMBRE}`, exact: true }).click();
    await expect(page.locator("#nombre")).toHaveText(NOMBRE);
  });
}
