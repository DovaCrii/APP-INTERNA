// CSP y flujo del visor bajo ajustes de producción (encargo 36, T9 del E42): 0 violaciones, 1280 y 360 px, axe.
// Datos FIXTURE. No prueba nginx: el intermediario es `scripts/prod_local.py`. Con ajustes de producción las cuentas
// internas deben activar el segundo factor: las pruebas lo hacen de verdad.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { totp } from "../e2e-gestion/cuentas";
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

/** Rutas (sin consulta) que el navegador pidió como documento y respondieron sin error. */
const visitadas = new Set<string>();

/** Rutas de Django que no son una pantalla, con el motivo. Se comparan por prefijo del patrón. */
const EXCLUIDAS: Record<string, string> = {
  "health/": "sonda JSON",
  "api/": "API JSON, no HTML",
  "proyectos/<codigo:codigo>/visor/datos/": "bytes del paquete, no HTML (se piden al abrir el visor)",
  "_fx/500/": "ruta de prueba de `prod_local_urls`, no existe en producción",
};

/** Junta las violaciones de CSP de todas las páginas, y los errores de JavaScript. */
async function vigilar(page: Page): Promise<string[]> {
  const fallas: string[] = [];
  await page.exposeFunction("violacionCsp", (v: string) => fallas.push(v));
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (e) => (window as any).violacionCsp(`${e.effectiveDirective} ${e.blockedURI}`));
  });
  page.on("pageerror", (e) => fallas.push(e.message));
  page.on("console", (m) => m.text().includes("Content Security Policy") && fallas.push(m.text()));
  page.on("response", (r) => {
    if (r.request().resourceType() === "document" && r.status() < 400) visitadas.add(new URL(r.url()).pathname);
  });
  return fallas;
}

async function revisar(page: Page, captura: string): Promise<void> {
  const axe = await new AxeBuilder({ page }).analyze();
  expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id), captura).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), `${captura}: desborde`).toBeLessThanOrEqual(0);
  await page.screenshot({ path: `capturas/prod/${captura}.png` });
}

/** Frase FIXTURE para las contraseñas que se crean durante la prueba. */
const FRASE = "frase nueva del recorrido de prod";
const secretos = new Map<string, string>();
const ultimoPaso = new Map<string, number>();
const sesiones = new Map<string, Awaited<ReturnType<ReturnType<Page["context"]>["cookies"]>>>();
/** Códigos de invitación usados, para buscarlos después en el registro de la aplicación. */
const tokens: string[] = [];

/** Código TOTP de la cuenta, en un paso posterior al último usado (cada código sirve una vez). */
async function codigo(page: Page, usuario: string): Promise<string> {
  const actual = () => Math.floor(Date.now() / 30_000);
  const paso = Math.max(actual(), (ultimoPaso.get(usuario) ?? 0) + 1);
  while (paso > actual() + 1) await page.waitForTimeout(1_000);
  ultimoPaso.set(usuario, paso);
  return totp(secretos.get(usuario)!, paso - actual());
}

/** En la pantalla de activación: lee la clave, escribe el código y confirma. */
async function activarFactor(page: Page, usuario: string): Promise<void> {
  await expect(page).toHaveURL(/\/cuenta\/segundo-factor\//);
  secretos.set(usuario, ((await page.locator(".cuenta__clave").textContent()) ?? "").replaceAll(" ", "").trim());
  await page.getByLabel("Código de 6 dígitos").fill(await codigo(page, usuario));
  await page.getByRole("button", { name: "Activar" }).click();
  await expect(page).not.toHaveURL(/\/cuenta\/segundo-factor\/\?/);
}

async function enviarIngreso(page: Page, usuario: string, clave: string, next?: string): Promise<void> {
  await page.goto(next ? `/ingresar/?next=${encodeURIComponent(next)}` : "/ingresar/");
  await page.locator("#us").fill(usuario);
  await page.locator("#cl").fill(clave);
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page).not.toHaveURL(/\/ingresar\/($|\?)/);
}

/** Deja la página en `next` con sesión: reutiliza la de la cuenta o ingresa como una persona. */
async function ingresar(page: Page, next: string, usuario = "fx-dos-proyectos"): Promise<void> {
  const previas = sesiones.get(usuario);
  if (previas) {
    await page.context().addCookies(previas);
    await page.goto(next);
    return;
  }
  await enviarIngreso(page, usuario, process.env.JEJ_FX_CLAVE!, next);
  if (/\/ingresar\/codigo\//.test(page.url())) {
    await page.getByLabel("Código de 6 dígitos").fill(await codigo(page, usuario));
    await page.getByRole("button", { name: "Ingresar" }).click();
  } else if (/\/cuenta\/segundo-factor\//.test(page.url())) await activarFactor(page, usuario);
  await expect(page).not.toHaveURL(/\/ingresar\/|\/cuenta\/segundo-factor\//);
  sesiones.set(usuario, await page.context().cookies());
}

async function cerrarSesion(page: Page): Promise<void> {
  await page.locator(".menu-usuario summary").click();
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page.getByText("Sesión cerrada.")).toBeVisible();
}

/** Abre una pantalla y exige que responda 200 con CSP. */
async function ver(page: Page, ruta: string, estado = 200): Promise<void> {
  const r = await page.goto(ruta);
  expect(r!.status(), ruta).toBe(estado);
  expect(r!.headers()["content-security-policy"], ruta).toContain("default-src 'self'");
  await page.waitForLoadState("networkidle");
}

/** Mide dos puntos de la nube: prueba posiciones cerca del centro, sin ganchos de prueba. Devuelve el valor de la guía. */
async function medirDistancia(page: Page): Promise<string> {
  const caja = (await page.locator("main canvas").boundingBox())!;
  const [x, y] = [caja.x + caja.width / 2, caja.y + caja.height / 2];
  const medida = page.locator("#guia .res-guia");
  for (const [dx, dy] of [[0, 0], [60, 0], [0, 60], [-60, 0], [0, -60], [40, 40], [-40, -40]]) {
    await page.mouse.click(x + dx, y + dy);
    if (await medida.isVisible()) break;
  }
  await expect(medida).toBeVisible();
  return (await medida.textContent())!;
}

/** Medir, «Copiar», color y cortar en la nube; elegir un elemento en el IFC. Solo a 1280 px. */
async function usarVisor(page: Page, tipo: string): Promise<void> {
  const riel = (nombre: string) => page.getByRole("button", { name: nombre, exact: true });
  if (tipo === "NUBE") {
    await page.getByRole("button", { name: "Planta" }).click();
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
    // las herramientas son excluyentes (ADR 0052): «Cortar» quedó en la mano y «Medir» lo releva
    await riel("Medir").click();
    await expect(riel("Medir")).toHaveAttribute("aria-pressed", "true");
    const valor = await medirDistancia(page);
    await expect(page.locator("#rotulos .rotulo")).toHaveText(`M1 · ${valor}`);

    await riel("Resultados").click();
    const resultados = page.locator("#sec-1");
    await expect(resultados.locator("li")).toContainText([`M1 · ${valor}`, "C1 · Caja de corte"]);
    await resultados.getByRole("button", { name: "Copiar", exact: true }).click();
    await expect(resultados.getByText("Copiado.")).toBeVisible();
    // resultado comprobado: lo copiado es lo que se ve y las componentes dan esa distancia
    const fila = (await page.evaluate(() => navigator.clipboard.readText())).split(/\r?\n/)[1].split("\t");
    const [distancia, , dx, dy, dz] = fila.slice(1).map(Number);
    expect(fila[0]).toBe("M1");
    expect(distancia).toBeGreaterThan(0);
    expect(distancia).toBeCloseTo(Number(valor.replace(" m", "").replaceAll(".", "").replace(",", ".")), 3);
    expect(Math.abs(Math.hypot(dx, dy, dz) - distancia)).toBeLessThan(0.002);
    // el corte se oculta para comprobar después que «Aplicar» lo vuelve a activar
    await resultados.getByRole("button", { name: "Ocultar C1" }).click();
    await expect(page.locator("#btn-cortar")).not.toHaveAttribute("data-activo");

    await riel("Nube").click();
    await page.locator("#sec-0").getByLabel("Altura", { exact: true }).check();
    await expect(page.getByText("Altura local:")).toBeVisible();

    await page.getByRole("button", { name: /^Cortar/ }).click();
    const corte = page.getByRole("dialog", { name: "Valores del corte" });
    await corte.getByLabel("Z máximo").fill("5,000");
    await expect(page.locator("#btn-cortar")).not.toHaveAttribute("data-activo");
    await corte.getByRole("button", { name: "Aplicar" }).click();
    await expect(page.locator("#btn-cortar")).toHaveAttribute("data-activo", "");
    await expect(corte.getByText("Corte activo")).toBeVisible();
    await expect(corte.getByRole("alert")).toHaveCount(0);
  } else {
    await riel("Elementos").click();
    await page.getByLabel("Buscar elemento").fill("C-01");
    await page.getByRole("button", { name: /Columna C-01/ }).click();
    await expect(page.locator("#ficha")).toContainText("FIXTURE000000000000001");
  }
}

test.describe.configure({ mode: "serial" });

test.beforeAll(() => {
  visor("carpeta", "--ruta", CARPETA);
  for (const tipo of ["NUBE", "IFC"] as const) visor("publicar", escribirPaquete(tipo), "--carpeta", CARPETA, "--nombre", NOMBRES[tipo]);
});

test("el detector sí ve un estilo en línea (control negativo)", async ({ page }) => {
  const fallas = await vigilar(page);
  await page.goto("/ingresar/");
  await page.evaluate(() => {
    const s = document.createElement("style");
    s.textContent = "body { outline: 3px solid red }";
    document.head.append(s);
  });
  await expect.poll(() => fallas.join("\n")).toContain("style-src");
  expect(await page.evaluate(() => getComputedStyle(document.body).outlineStyle)).toBe("none");
});

test("el detector sí ve un script en línea (control negativo)", async ({ page }) => {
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
  // todas propias: `__Host-`, seguras, de `/` y sin `Domain` (sin punto inicial: solo este host)
  const impropias = cookies.filter((c) => !c.name.startsWith("__Host-") || !c.secure || c.path !== "/" || c.domain.startsWith("."));
  expect(impropias.map((c) => c.name)).toEqual([]);
  expect(cookies.map((c) => c.name).sort()).toEqual(["__Host-plataforma_csrf", "__Host-plataforma_sesion"]);
  // una `sessionid` de otra aplicación del mismo host no saca a nadie
  await page.context().addCookies([{ name: "sessionid", value: "ajena", url: page.url() }]);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Archivos 3D" })).toBeVisible();
  for (const ruta of ["/admin/", "/api/docs", "/_e2e/login/fx-topografo/"]) expect((await request.get(ruta)).status(), ruta).toBe(404);
});

for (const [ancho, alto] of [[1280, 800], [360, 800]] as const) {
  test(`${ancho} px: ingresar, abrir nube e IFC, usar el visor y volver sin violaciones`, async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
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
      if (ancho === 1280) await usarVisor(page, tipo);
      await page.locator("#volver").click();
    }
    expect(fallas).toEqual([]);
  });
}

// En la plataforma no hay pantalla que la fije (`VISOR_EMISIONES` apagado): la manda quien publica con el mismo POST del visor.
test("miniatura de Archivos 3D: se guarda, se ve en la lista y su ruta responde", async ({ page }) => {
  const fallas = await vigilar(page);
  await ingresar(page, RUTA);
  await page.getByRole("navigation", { name: "Carpetas" }).getByRole("link", { name: CARPETA }).click();
  const fila = page.getByRole("row").filter({ hasText: NOMBRES.NUBE });
  await expect(fila.getByText("Sin miniatura")).toBeVisible();
  await fila.getByRole("link", { name: "Abrir" }).click();
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
  const uuid = (await page.locator("#visor").getAttribute("data-base"))!.match(/\/datos\/([0-9a-f-]{36})\//)![1];
  const ruta = `${RUTA}miniatura/${uuid}/`;
  const csrf = (await page.context().cookies()).find((c) => c.name === "__Host-plataforma_csrf")!.value;
  const estado = await page.evaluate(
    async ([destino, token]) => {
      const lienzo = Object.assign(document.createElement("canvas"), { width: 80, height: 60 });
      lienzo.getContext("2d")!.fillRect(0, 0, 40, 30);
      const png = await new Promise<Blob>((ok) => lienzo.toBlob((b) => ok(b!), "image/png"));
      return (await fetch(destino, { method: "POST", body: png, headers: { "Content-Type": "image/png", "X-CSRFToken": token } })).status;
    },
    [ruta, csrf],
  );
  expect(estado).toBe(200);

  // la ruta se cuenta por la imagen que pide la lista: abrir el PNG como documento metería los estilos del visor de Chrome
  const respuesta = page.waitForResponse((x) => new URL(x.url()).pathname === ruta && x.request().method() === "GET");
  await page.locator("#volver").click();
  const r = await respuesta;
  expect(r.status()).toBe(200);
  expect(r.headers()["content-type"]).toBe("image/png");
  visitadas.add(new URL(r.url()).pathname);
  const imagen = page.getByRole("img", { name: `Miniatura de ${NOMBRES.NUBE}` });
  await expect(imagen).toHaveAttribute("src", ruta);
  await expect.poll(() => imagen.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBe(80);
  await revisar(page, "lista-con-miniatura");
  expect(fallas).toEqual([]);
});

test("portada, inicio, resumen y Archivos 3D", async ({ page }) => {
  const fallas = await vigilar(page);
  await ver(page, "/");
  await ver(page, "/ingresar/");
  await ingresar(page, "/inicio/");
  await ver(page, "/inicio/");
  await expect(page.locator("svg.plano")).toBeVisible(); // el plano del último levantamiento vive en Inicio
  for (const ruta of ["/proyectos/FX-P1/", RUTA]) await ver(page, ruta);
  expect(fallas).toEqual([]);
});

test("Topografía: un levantamiento, sus cuatro pestañas y «Copiar»", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const fallas = await vigilar(page);
  const lev = "/proyectos/FX-P1/topografia/2/";
  await ingresar(page, lev);
  for (const [clave, nombre] of [["resumen", "Resumen"], ["georreferencia", "Georreferencia"], ["control", "Control"], ["derivados", "Derivados"]]) {
    await ver(page, `${lev}?pestana=${clave}`);
    await expect(page.getByRole("navigation", { name: "Secciones del levantamiento" }).getByRole("link", { name: nombre })).toHaveAttribute("aria-current", "page");
    if (clave !== "control") continue;
    await page.getByRole("button", { name: "Copiar puntos de control" }).click();
    await expect(page.locator("#estado-copia")).toContainText("Copiado");
  }
  expect(fallas).toEqual([]);
});

test("Seguimiento: listas, nueva incidencia, detalle y declarar avance (válido y rechazado)", async ({ page }) => {
  const fallas = await vigilar(page);
  const seg = "/proyectos/FX-P1/seguimiento";
  await ingresar(page, `${seg}/bandeja/`, "fx-coordinador");
  for (const ruta of ["bandeja/", "incidencias/", "actividad/", "avance/"]) await ver(page, `${seg}/${ruta}`);

  await ver(page, `${seg}/incidencias/nueva/`);
  await page.getByRole("button", { name: "Crear incidencia" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await page.getByLabel("Elemento").fill("FX-L1-S04");
  await page.getByLabel("Tipo").selectOption("DEFECTO");
  await page.getByLabel("Título").fill("CSP incidencia FIXTURE");
  await page.getByLabel("Prioridad").selectOption("ALTA");
  await page.getByLabel("Responsable").selectOption({ label: "fx-modelador" });
  await page.getByRole("button", { name: "Crear incidencia" }).click();
  await expect(page.getByRole("status").filter({ hasText: "creada." })).toBeVisible();
  expect(new URL(page.url()).pathname).toMatch(/\/incidencias\/\d+\/$/);

  await ver(page, `${seg}/avance/declarar/`);
  await page.getByRole("button", { name: "Declarar avance" }).click();
  await expect(page.locator("#error-declarar")).toBeVisible(); // rechazado: sin tramo
  await page.locator('input[name="tramo"]').last().check();
  await page.locator('input[name="que"]').first().check();
  await page.getByLabel(/^Motivo/).fill("Motivo FIXTURE de la prueba de CSP.");
  await page.getByRole("button", { name: "Declarar avance" }).click();
  await expect(page).toHaveURL(/\/seguimiento\/avance\/\?/);
  await expect(page.locator("#error-declarar")).toHaveCount(0);
  await expect(page.getByRole("status").filter({ hasText: /\S/ }).first()).toBeVisible();
  expect(fallas).toEqual([]);
});

test("Mandante con su cuenta: lista y detalle compartidos", async ({ page }) => {
  const fallas = await vigilar(page);
  const lista = "/proyectos/FX-P1/seguimiento/compartidas/";
  await ingresar(page, lista, "fx-mandante");
  await ver(page, lista);
  await page.getByRole("region", { name: "Tabla de incidencias compartidas" }).getByRole("link", { name: /^R-/ }).first().click();
  await expect(page).toHaveURL(/\/compartidas\/R-[0-9a-f]{10}\/$/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  expect(fallas).toEqual([]);
});

test("ingreso fallido, 403, 404, 500 y cerrar sesión", async ({ page }) => {
  const fallas = await vigilar(page);
  await ver(page, "/ingresar/");
  await page.locator("#us").fill("fx-no-existe");
  await page.locator("#cl").fill("x-clave-erronea-de-prueba");
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page.getByText("Usuario o contraseña incorrectos.")).toBeVisible();

  await ingresar(page, "/inicio/");
  await ver(page, "/proyectos/FX-P2/seguimiento/avance/declarar/", 403); // REVISOR no declara
  await expect(page.getByText("Su rol no permite abrir esta sección.")).toBeVisible();
  await ver(page, "/proyectos/NO-EXISTE/", 404);
  await ver(page, "/_fx/500/", 500);
  await ver(page, "/inicio/");
  await cerrarSesion(page);
  sesiones.delete("fx-dos-proyectos");
  expect(fallas).toEqual([]);
});

test("tema, densidad y menú: plegado y a 360 px", async ({ page }) => {
  const fallas = await vigilar(page);
  const raiz = page.locator("html");
  await ingresar(page, "/proyectos/FX-P1/");
  await page.locator(".menu-usuario summary").click();
  await page.locator("#boton-tema").click();
  await expect(raiz).toHaveAttribute("data-tema", "claro");
  await page.locator("#boton-densidad").click();
  await expect(raiz).toHaveAttribute("data-densidad", "comoda");
  await page.locator(".menu-usuario summary").click(); // se cierra para no tapar la barra
  await page.locator(".barra-lateral__plegar").click();
  await expect(raiz).toHaveAttribute("data-menu", "plegado");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.locator("#boton-menu").click();
  await expect(page.locator("#menu-dialogo")).toHaveAttribute("open", "");
  await revisar(page, "menu-360");
  expect(fallas).toEqual([]);
});

test("cuenta: clave temporal, cambio, segundo factor e ingreso con código", async ({ page }) => {
  const fallas = await vigilar(page);
  const usuario = "fx-temporal-1280";
  await enviarIngreso(page, usuario, process.env.JEJ_FX_CLAVE!);
  await expect(page).toHaveURL(/\/cuenta\/contrasena\//);
  await page.getByRole("button", { name: "Mostrar" }).click();
  await page.getByLabel("Contraseña actual").fill("no es la clave");
  await page.getByLabel("Contraseña nueva", { exact: true }).fill(FRASE);
  await page.getByLabel("Repita la contraseña nueva").fill(FRASE);
  await page.getByRole("button", { name: "Guardar contraseña" }).click();
  await expect(page.getByRole("alert")).toBeVisible();
  await page.getByLabel("Contraseña actual").fill(process.env.JEJ_FX_CLAVE!);
  await page.getByLabel("Contraseña nueva", { exact: true }).fill(FRASE);
  await page.getByLabel("Repita la contraseña nueva").fill(FRASE);
  await page.getByRole("button", { name: "Guardar contraseña" }).click();
  await activarFactor(page, usuario);
  await ver(page, "/cuenta/segundo-factor/");
  await expect(page.getByRole("status").filter({ hasText: "Segundo factor activo" })).toBeVisible();
  await ver(page, "/cuenta/contrasena/");
  await cerrarSesion(page);

  await enviarIngreso(page, usuario, FRASE);
  await expect(page).toHaveURL(/\/ingresar\/codigo\/$/);
  await page.getByLabel("Código de 6 dígitos").fill("00000x");
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page.getByRole("alert")).toContainText("Código incorrecto");
  await page.getByLabel("Código de 6 dígitos").fill(await codigo(page, usuario));
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page).toHaveURL(/\/inicio\/$/);
  expect(fallas).toEqual([]);
});

test("Personas e invitación: invitar, aceptar, cambiar rol, quitar, agregar y anular", async ({ page, context, browser, baseURL }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const fallas = await vigilar(page);
  const personas = "/proyectos/FX-P1/personas/";
  await ingresar(page, personas, "fx-administrador");
  await ver(page, personas);

  const invitar = async (usuario: string) => {
    await ver(page, `${personas}invitar/`);
    await page.getByLabel("Nombre").fill("Persona CSP FIXTURE");
    await page.getByLabel("Usuario").fill(usuario);
    await page.getByLabel("Rol en este proyecto").selectOption("TOPOGRAFO");
    await page.getByRole("button", { name: "Crear enlace" }).click();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Enlace creado");
    const enlace = await page.getByLabel("Enlace de invitación").inputValue();
    tokens.push(new URL(enlace).searchParams.get("t")!);
    return enlace;
  };
  const enlace = new URL(await invitar("fx-invitada"));
  await page.getByRole("button", { name: "Copiar enlace" }).click();

  // quien acepta usa otro navegador, sin sesión
  const otro = await browser.newContext({ baseURL });
  const invitado = await otro.newPage();
  const fallasInvitado = await vigilar(invitado);
  await ver(invitado, "/invitacion/?t=CODIGO-FIXTURE-QUE-NO-SIRVE", 404);
  tokens.push("CODIGO-FIXTURE-QUE-NO-SIRVE");
  await ver(invitado, enlace.pathname + enlace.search);
  await expect(invitado).toHaveURL(/\/invitacion\/$/);
  await invitado.getByLabel("Contraseña", { exact: true }).fill(FRASE);
  await invitado.getByLabel("Repita la contraseña").fill(FRASE);
  await invitado.getByRole("button", { name: "Crear cuenta" }).click();
  await activarFactor(invitado, "fx-invitada");
  await ver(invitado, "/proyectos/FX-P1/");
  expect(fallasInvitado).toEqual([]);
  await otro.close();

  await ver(page, personas);
  await page.getByRole("link", { name: "Cambiar rol de fx-invitada" }).click();
  await page.getByLabel("Rol en este proyecto").selectOption("REVISOR");
  await page.getByRole("button", { name: "Guardar rol" }).click();
  await expect(page.getByRole("status").first()).toContainText("actualizado");
  await page.getByRole("link", { name: "Quitar acceso a fx-invitada" }).click();
  await page.getByRole("button", { name: "Quitar acceso" }).click();
  await expect(page.getByRole("status").first()).toContainText("ya no tiene acceso");

  await ver(page, `${personas}agregar/`);
  await page.getByLabel("Usuario").fill("fx-invitada");
  await page.getByRole("button", { name: "Agregar" }).click();
  await expect(page.getByRole("status").first()).toContainText("Se agregó");

  await invitar("fx-pendiente");
  await ver(page, personas);
  await page.getByRole("button", { name: "Crear otro enlace para fx-pendiente" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Enlace creado");
  tokens.push(new URL(await page.getByLabel("Enlace de invitación").inputValue()).searchParams.get("t")!);
  await ver(page, personas);
  await page.getByRole("button", { name: "Anular la invitación de fx-pendiente" }).click();
  await expect(page.getByRole("status").first()).toContainText("anulada");
  expect(fallas).toEqual([]);
});

test("el registro de la aplicación no guarda códigos de invitación", () => {
  const registro = readFileSync(process.env.JEJ_REGISTRO_PRUEBA!, "utf-8");
  expect(registro).toContain("portal:ingresar"); // control: el archivo sí recoge lo que la aplicación registra
  expect(tokens.length).toBe(4);
  expect(tokens.filter((t) => registro.includes(t))).toEqual([]);
});

// Última: en modo serial `visitadas` junta lo recorrido por las pruebas anteriores.
test("cada ruta HTML de Django quedó recorrida o está excluida con motivo", () => {
  const codigo = `
import json
from django.urls import URLResolver, get_resolver
def recorrer(patrones, ruta, regex):
    for p in patrones:
        r = p.pattern.regex.pattern.removeprefix("^").removesuffix("\\\\Z")
        if isinstance(p, URLResolver):
            yield from recorrer(p.url_patterns, ruta + str(p.pattern), regex + r)
        else:
            yield [ruta + str(p.pattern), "^" + regex + r + "$"]
print(json.dumps(list(recorrer(get_resolver().url_patterns, "", ""))))
`;
  const salida = execFileSync("python", ["manage.py", "shell", "-v", "0", "-c", codigo], { cwd: join(RAIZ, "server") }).toString();
  const rutas: [string, string][] = JSON.parse(salida.trim().split("\n").at(-1)!);
  expect(rutas.length).toBeGreaterThan(15);
  const excluida = (ruta: string) => Object.keys(EXCLUIDAS).some((p) => ruta.startsWith(p));
  const sinCubrir = rutas
    .filter(([ruta, regex]) => !excluida(ruta) && ![...visitadas].some((v) => new RegExp(regex.replaceAll("(?P<", "(?<")).test(v.slice(1))))
    .map(([ruta]) => ruta);
  expect(sinCubrir, "rutas sin recorrer ni excluir").toEqual([]);
  const sobrantes = Object.keys(EXCLUIDAS).filter((p) => !rutas.some(([ruta]) => ruta.startsWith(p)));
  expect(sobrantes, "exclusiones que ya no existen").toEqual([]);
});
