// E2E de la vista del Mandante (encargo 33, T8). Datos FIXTURE: crea sus propias incidencias para no alterar las de otros recorridos.
// Mide desborde, axe en ambos temas, solicitudes externas y revisa el HTML recibido. No prueba lector de pantalla ni cumplimiento global de WCAG.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

const BASE = "http://127.0.0.1:8791";
const CARPETA = "capturas/gestion/e33";
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const ANCHOS = [360, 640, 1024, 1280];
const ESQUEMAS = ["light", "dark"] as const;
const PROYECTO = "/proyectos/FX-P1";
const SEG = `${PROYECTO}/seguimiento`;
const LISTA_MA = `${SEG}/compartidas/`;
/** Lo que no puede llegar al navegador del Mandante (el nombre propio de su cuenta sí aparece en la cabecera). */
const PROHIBIDO = /U-\d{4}|INC-\d+|\b[0-9a-f]{64}\b|route_sha|name="version"|fx-coordinador|fx-modelador|fx-revisor|fx-especialista|489573|6297014/;

async function abrir(page: Page, usuario: string, ruta: string) {
  const r = await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
  return r;
}

const violaciones = async (page: Page) => {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
  expect(r.passes.length, "axe no evaluó nada").toBeGreaterThan(5);
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`);
};

async function sinDatosInternos(page: Page) {
  expect((await page.content()).match(PROHIBIDO)?.[0] ?? "").toBe("");
}

/** Ambos temas a 360 y 1280 con axe y captura; desborde en los cuatro anchos; sin solicitudes externas. */
async function revisar(page: Page, usuario: string, ruta: string, nombre: string, preparar?: (p: Page) => Promise<void>) {
  const externas: string[] = [];
  const anotar = (r: { url(): string }) => {
    if (!r.url().startsWith(BASE) && !r.url().startsWith("data:")) externas.push(r.url());
  };
  page.on("request", anotar);
  for (const esquema of ESQUEMAS) {
    await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
    for (const ancho of [360, 1280]) {
      await page.setViewportSize({ width: ancho, height: 800 });
      await abrir(page, usuario, ruta);
      await preparar?.(page);
      if (usuario === "fx-mandante") await sinDatosInternos(page);
      expect(await violaciones(page), `${nombre} ${esquema} ${ancho}`).toEqual([]);
      await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-${nombre}.png`, fullPage: true });
    }
  }
  for (const ancho of ANCHOS) {
    await page.setViewportSize({ width: ancho, height: 800 });
    const d = await desborde(page);
    expect(d.scrollWidth, `${nombre} ${ancho} px`).toBeLessThanOrEqual(d.innerWidth);
  }
  page.off("request", anotar);
  expect(externas).toEqual([]);
}

/** El Coordinador crea una incidencia y devuelve la ruta de su detalle interno. */
async function crear(page: Page, titulo: string): Promise<string> {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/nueva/`);
  await page.getByLabel("Elemento").fill("FX-L1-S04");
  await page.getByLabel("Tipo").selectOption("DEFECTO");
  await page.getByLabel("Título").fill(titulo);
  await page.getByLabel("Descripción").fill("Descripción FIXTURE para la vista del Mandante.");
  await page.getByLabel("Prioridad").selectOption("ALTA");
  await page.getByLabel("Responsable").selectOption({ label: "fx-modelador" });
  await page.getByRole("button", { name: "Crear incidencia" }).click();
  await expect(page.getByRole("status").filter({ hasText: "creada." })).toBeVisible();
  return new URL(page.url()).pathname;
}

async function abrirCompartir(page: Page) {
  await page.locator("summary", { hasText: "Compartir con el Mandante" }).click();
}

/** Comparte y devuelve la referencia `R-` que verá el Mandante. */
async function compartir(page: Page, ruta: string): Promise<string> {
  await abrir(page, "fx-coordinador", ruta);
  await abrirCompartir(page);
  await page.getByLabel("Leí lo que verá el Mandante").check();
  await page.getByRole("button", { name: "Compartir con el Mandante" }).click();
  await expect(page.getByRole("status").filter({ hasText: "compartida con el Mandante." })).toBeVisible();
  const texto = await page.locator("section[aria-labelledby='h-visibilidad']").innerText();
  return texto.match(/R-[0-9a-f]{10}/)![0];
}

test.describe.serial("vista del Mandante", () => {
  let abierta = "";
  let refAbierta = "";
  let refCerrada = "";
  let refDescartada = "";

  test("panel de compartir abierto, deshabilitado y compartido", async ({ page }) => {
    abierta = await crear(page, "E33 abierta FIXTURE");
    await revisar(page, "fx-coordinador", abierta, "compartir-abierto", abrirCompartir);
    await revisar(page, "fx-revisor", abierta, "compartir-deshabilitado");
    refAbierta = await compartir(page, abierta);
    await revisar(page, "fx-coordinador", abierta, "compartir-compartida");
  });

  test("prepara una cerrada y una descartada", async ({ page }) => {
    const cerrada = await crear(page, "E33 cerrada FIXTURE");
    refCerrada = await compartir(page, cerrada);
    await abrir(page, "fx-modelador", cerrada);
    await page.getByRole("button", { name: "Iniciar" }).click();
    await page.locator("summary", { hasText: "Resolver" }).click();
    await expect(page.getByText("El Mandante verá este texto.")).toBeVisible();
    await page.getByLabel("Resolución").fill("Resolución FIXTURE visible.");
    await page.getByRole("button", { name: "Resolver" }).click();
    await abrir(page, "fx-revisor", cerrada);
    await page.getByRole("button", { name: "Verificar y cerrar" }).click();
    await expect(page.getByRole("status").filter({ hasText: "verificada y cerrada." })).toBeVisible();

    const descartada = await crear(page, "E33 descartada FIXTURE");
    refDescartada = await compartir(page, descartada);
    await page.locator("summary", { hasText: "Descartar" }).click();
    await page.getByLabel("Motivo", { exact: true }).fill("Motivo FIXTURE del descarte.");
    await page.getByRole("button", { name: "Descartar" }).click();
    await expect(page.getByRole("status").filter({ hasText: "descartada." })).toBeVisible();
  });

  test("lista normal, filtro sin resultados y Resumen con incidencias", async ({ page }) => {
    await abrir(page, "fx-mandante", LISTA_MA);
    const filas = page.getByRole("region", { name: "Tabla de incidencias compartidas" }).locator("tbody tr");
    for (const ref of [refAbierta, refCerrada, refDescartada]) await expect(filas.filter({ hasText: ref })).toHaveCount(1);
    // la siembra FIXTURE ya comparte incidencias: el conteo del Resumen se compara con las filas
    const total = await filas.count();
    await revisar(page, "fx-mandante", LISTA_MA, "lista");
    await revisar(page, "fx-mandante", `${LISTA_MA}?estado=EN_CURSO`, "lista-filtro-sin-resultados");
    await expect(page.getByText("Ninguna incidencia compartida tiene ese estado.")).toBeVisible();
    await revisar(page, "fx-mandante", `${PROYECTO}/`, "resumen");
    await expect(page.getByText(`${total} incidencias compartidas con usted.`)).toBeVisible();
  });

  test("detalle abierto, cerrado, descartado y con error", async ({ page }) => {
    await revisar(page, "fx-mandante", `${LISTA_MA}${refAbierta}/`, "detalle-abierto");
    await revisar(page, "fx-mandante", `${LISTA_MA}${refCerrada}/`, "detalle-cerrado");
    await expect(page.getByRole("heading", { name: "Resolución" })).toBeVisible();
    await revisar(page, "fx-mandante", `${LISTA_MA}${refDescartada}/`, "detalle-descartado");
    await expect(page.getByRole("heading", { name: "Motivo del descarte" })).toBeVisible();
    await revisar(page, "fx-mandante", `${LISTA_MA}${refAbierta}/`, "detalle-con-error", async (p) => {
      await p.getByRole("button", { name: "Enviar comentario" }).click();
      await expect(p.getByRole("alert")).toContainText("Escriba el comentario.");
    });
  });

  test("colores forzados: lista y detalle legibles, sin desborde", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
    for (const [nombre, ruta] of [["lista", LISTA_MA], ["detalle", `${LISTA_MA}${refAbierta}/`]]) {
      for (const ancho of [360, 1280]) {
        await page.setViewportSize({ width: ancho, height: 800 });
        await abrir(page, "fx-mandante", ruta);
        const d = await desborde(page);
        expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
        await page.screenshot({ path: `${CARPETA}/${ancho}x800-forced-colors-${nombre}.png`, fullPage: true });
      }
    }
  });
});

/** Compartir y comentar, respuesta del Mandante, «sin respuesta», contestación y dejar de compartir. */
async function recorrido(page: Page, titulo: string) {
  const interna = await crear(page, titulo);
  const ref = await compartir(page, interna);
  await page.getByRole("textbox", { name: "Comentario" }).fill("Primer comentario FIXTURE del equipo.");
  await page.getByLabel("Visible para el Mandante").check();
  await page.getByRole("button", { name: "Comentar" }).click();
  await expect(page.getByRole("status").filter({ hasText: "comentario agregado." })).toBeVisible();

  await abrir(page, "fx-mandante", `${PROYECTO}/`);
  await page.locator(".barra-lateral").getByRole("link", { name: "Incidencias compartidas" }).click();
  await expect(page).toHaveURL(`${BASE}${LISTA_MA}`);
  await page.getByRole("link", { name: ref }).click();
  await expect(page.getByRole("heading", { level: 1, name: titulo })).toBeVisible();
  await expect(page.locator("#h-comentarios").locator("xpath=ancestor::section")).toContainText("Equipo J.E.J.");
  await page.getByRole("textbox", { name: "Comentario" }).fill("Respuesta FIXTURE del Mandante.");
  await page.getByRole("button", { name: "Enviar comentario" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Comentario enviado." })).toBeVisible();
  await expect(page.locator("#h-comentarios").locator("xpath=ancestor::section")).toContainText("Usted");
  await sinDatosInternos(page);

  const fila = () => page.getByRole("region", { name: "Tabla de incidencias", exact: true }).locator("tr", { hasText: titulo });
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/?mandante=sin_respuesta`);
  await expect(fila()).toContainText("Comentario del Mandante sin respuesta");
  await abrir(page, "fx-coordinador", interna);
  await page.getByRole("textbox", { name: "Comentario" }).fill("Contestación FIXTURE.");
  await page.getByLabel("Visible para el Mandante").check();
  await page.getByRole("button", { name: "Comentar" }).click();
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/?mandante=compartidas`);
  await expect(fila()).toContainText("Compartida");
  await expect(fila()).not.toContainText("sin respuesta");

  await abrir(page, "fx-coordinador", interna);
  await page.locator("summary", { hasText: "Dejar de compartir" }).click();
  await page.getByLabel("Motivo (interno)").fill("Motivo FIXTURE interno.");
  await page.getByRole("button", { name: "Dejar de compartir" }).click();
  await expect(page.getByRole("status").filter({ hasText: "se dejó de compartir" })).toBeVisible();
  const r = await abrir(page, "fx-mandante", `${LISTA_MA}${ref}/`);
  expect(r!.status()).toBe(404);
  await sinDatosInternos(page);
}

test("recorrido del Mandante con JavaScript", async ({ page }) => {
  await recorrido(page, "E33 recorrido con JS FIXTURE");
});

test("recorrido del Mandante sin JavaScript", async ({ browser }) => {
  const ctx = await browser.newContext({ javaScriptEnabled: false, baseURL: BASE });
  await recorrido(await ctx.newPage(), "E33 recorrido sin JS FIXTURE");
  await ctx.close();
});

/** Va al final del archivo, que corre último: deja de compartir todo (incluido lo sembrado) para ver el vacío. */
test("sin nada compartido: lista vacía y Resumen", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/?mandante=compartidas`);
  const enlaces = page.getByRole("region", { name: "Tabla de incidencias", exact: true }).locator("tbody a");
  const rutas = await enlaces.evaluateAll((as) => [...new Set(as.map((a) => a.getAttribute("href")!))]);
  for (const ruta of rutas) {
    await abrir(page, "fx-coordinador", ruta);
    await page.locator("summary", { hasText: "Dejar de compartir" }).click();
    await page.getByLabel("Motivo (interno)").fill("Motivo FIXTURE para ver el vacío.");
    await page.getByRole("button", { name: "Dejar de compartir" }).click();
    await expect(page.getByRole("status").filter({ hasText: "se dejó de compartir" })).toBeVisible();
  }
  await abrir(page, "fx-mandante", LISTA_MA);
  await expect(page.getByText("Aún no hay incidencias compartidas con usted en este proyecto.")).toBeVisible();
  await revisar(page, "fx-mandante", LISTA_MA, "lista-vacia");
  await revisar(page, "fx-mandante", `${PROYECTO}/`, "resumen-vacio");
});
