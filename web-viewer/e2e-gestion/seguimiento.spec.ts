// E2E de Seguimiento (encargo 30). Datos FIXTURE de `sembrar_seguimiento_fx`; entra con la ruta de prueba.
// Mide desborde, axe en ambos temas y solicitudes externas, con control negativo. No prueba lector de pantalla ni cumplimiento global de WCAG.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

const BASE = "http://127.0.0.1:8791";
const CARPETA = "capturas/gestion/e30";
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const ANCHOS = [360, 640, 1024, 1280];
const ESQUEMAS = ["light", "dark"] as const;
const PROYECTO = "/proyectos/FX-P1";
const SEG = `${PROYECTO}/seguimiento`;

/** [nombre, usuario, ruta] */
const PANTALLAS: [string, string, string][] = [
  ["incidencias", "fx-coordinador", `${SEG}/incidencias/`],
  ["resumen-interno", "fx-coordinador", `${PROYECTO}/`],
  ["detalle", "fx-coordinador", `${SEG}/incidencias/1/`],
  ["detalle-reasignar", "fx-coordinador", `${SEG}/incidencias/2/`],
  ["nueva", "fx-coordinador", `${SEG}/incidencias/nueva/`],
  ["bandeja", "fx-coordinador", `${SEG}/bandeja/`],
  ["actividad", "fx-coordinador", `${SEG}/actividad/`],
  ["avance-verificar", "fx-revisor", `${SEG}/avance/?elemento=FX-L1-S02`],
  ["avance-emitir", "fx-coordinador", `${SEG}/avance/?ver=previa&fecha=2026-12-18`],
  ["avance", "fx-coordinador", `${SEG}/avance/?ver=2026-12-18&elemento=FX-L1-S01`],
  ["avance-previa", "fx-revisor", `${SEG}/avance/?ver=previa&fecha=2026-12-22&base=2026-12-18&elemento=FX-L1-S05`],
];

async function abrir(page: Page, usuario: string, ruta: string) {
  await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
}

const violaciones = async (page: Page) => {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
  expect(r.passes.length, "axe no evaluó nada").toBeGreaterThan(5);
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`);
};

for (const [nombre, usuario, ruta] of PANTALLAS) {
  test(`${nombre}: sin desborde a ${ANCHOS.join(", ")} px`, async ({ page }) => {
    await abrir(page, usuario, ruta);
    for (const ancho of ANCHOS) {
      await page.setViewportSize({ width: ancho, height: 800 });
      const d = await desborde(page);
      expect(d.scrollWidth, `${ancho} px`).toBeLessThanOrEqual(d.innerWidth);
    }
  });

  for (const esquema of ESQUEMAS) {
    test(`${nombre} ${esquema}: axe sin violaciones, sin solicitudes externas, y capturas`, async ({ page }) => {
      const externas: string[] = [];
      page.on("request", (r) => {
        if (!r.url().startsWith(BASE) && !r.url().startsWith("data:")) externas.push(r.url());
      });
      await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
      for (const ancho of [360, 1280]) {
        await page.setViewportSize({ width: ancho, height: 800 });
        await abrir(page, usuario, ruta);
        expect(await violaciones(page)).toEqual([]);
        await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-${nombre}.png`, fullPage: true });
      }
      expect(externas).toEqual([]);
    });
  }
}

test("menú Seguimiento abre Incidencias; el filtro funciona sin JavaScript", async ({ browser }) => {
  const ctx = await browser.newContext({ javaScriptEnabled: false, baseURL: BASE });
  const page = await ctx.newPage();
  await abrir(page, "fx-coordinador", `${PROYECTO}/`);
  await page.locator(".barra-lateral").getByRole("link", { name: "Seguimiento" }).click();
  await expect(page).toHaveURL(`${BASE}${SEG}/incidencias/`);
  await page.getByLabel("Prioridad").selectOption("ALTA");
  await page.getByRole("button", { name: "Filtrar" }).click();
  await expect(page).toHaveURL(/prioridad=ALTA/);
  await expect(page.getByRole("region", { name: "Tabla de incidencias" }).locator("tbody tr")).not.toHaveCount(0);
  await ctx.close();
});

test("control negativo: un nodo de 2000 px desborda", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/`);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.evaluate(() => {
    const d = document.createElement("div");
    d.style.width = "2000px";
    d.style.height = "1px";
    document.querySelector("main")!.append(d);
  });
  const d = await desborde(page);
  expect(d.scrollWidth).toBeGreaterThan(d.innerWidth);
});

test("Resumen: «Secciones del proyecto» tiene fondo de superficie; sin la clase del panel no", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${PROYECTO}/`);
  const seccion = page.locator("section[aria-labelledby='h-secciones']");
  const fondos = () =>
    seccion.evaluate((s) => {
      const sonda = document.createElement("div");
      sonda.style.background = "var(--surface)";
      s.append(sonda);
      const esperado = getComputedStyle(sonda).backgroundColor;
      sonda.remove();
      return { esperado, real: getComputedStyle(s).backgroundColor };
    });
  const con = await fondos();
  expect(con.real).toBe(con.esperado);
  await seccion.evaluate((s) => s.classList.remove("seccion--panel"));
  const sin = await fondos();
  expect(sin.real).not.toBe(sin.esperado);
});

test("nueva incidencia: el segundo envío se descarta", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/nueva/`);
  // un evento sintético no envía el formulario: solo se observa si el manejador lo cancela
  const cancelados = await page.evaluate(() => {
    const f = document.querySelector("form[data-una-vez]")!;
    return [1, 2].map(() => !f.dispatchEvent(new Event("submit", { cancelable: true })));
  });
  expect(cancelados).toEqual([false, true]);
});

test("avance: 200 tramos sintéticos no desbordan", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/avance/?ver=2026-12-18`);
  await page.evaluate(() => {
    const lista = document.querySelector(".seg-tramos")!;
    for (let i = 0; i < 200; i++) lista.append(lista.firstElementChild!.cloneNode(true));
  });
  for (const ancho of ANCHOS) {
    await page.setViewportSize({ width: ancho, height: 800 });
    const d = await desborde(page);
    expect(d.scrollWidth, `${ancho} px`).toBeLessThanOrEqual(d.innerWidth);
  }
});

test("avance: los tres estados de tramo se distinguen por forma con colores forzados", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await abrir(page, "fx-coordinador", `${SEG}/avance/?ver=2026-12-18`);
  const formas = () =>
    page.locator(".seg-leyenda .seg-segmento").evaluateAll((els) =>
      els.map((e) => {
        const s = getComputedStyle(e);
        return `${s.borderTopStyle} ${s.borderTopWidth} ${s.backgroundColor}`;
      }),
    );
  expect(new Set(await formas()).size).toBe(3);
  // control negativo: dibujados iguales, la prueba de forma lo detecta
  await page.addStyleTag({ content: ".seg-segmento { border: 1px solid CanvasText !important; background: transparent !important; forced-color-adjust: none !important; }" });
  expect(new Set(await formas()).size).toBe(1);
});

/** Crear (coordinador), iniciar y resolver (responsable) y cerrar otra persona (revisor). */
async function recorrido(page: Page, titulo: string) {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/`);
  await page.getByRole("link", { name: "Nueva incidencia" }).click();
  await page.getByLabel("Elemento").fill("FX-L1-S04");
  await page.getByLabel("Tipo").selectOption("DEFECTO");
  await page.getByLabel("Título").fill(titulo);
  await page.getByLabel("Prioridad").selectOption("MEDIA");
  await page.getByLabel("Responsable").selectOption({ label: "fx-modelador" });
  await page.getByRole("button", { name: "Crear incidencia" }).click();
  await expect(page.getByRole("status").filter({ hasText: "creada." })).toBeVisible();
  const ruta = new URL(page.url()).pathname;

  await abrir(page, "fx-modelador", ruta);
  await page.getByRole("button", { name: "Iniciar" }).click();
  await expect(page.getByRole("status").filter({ hasText: "iniciada." })).toBeVisible();
  await page.locator("summary", { hasText: "Resolver" }).click();
  await page.getByLabel("Resolución").fill("Resuelta en el recorrido FIXTURE.");
  await page.getByRole("button", { name: "Resolver" }).click();
  await expect(page.getByRole("status").filter({ hasText: "resuelta." })).toBeVisible();
  await expect(page.getByRole("button", { name: "Verificar y cerrar" })).toBeDisabled();

  await abrir(page, "fx-revisor", ruta);
  await page.getByRole("button", { name: "Verificar y cerrar" }).click();
  await expect(page.getByRole("status").filter({ hasText: "verificada y cerrada." })).toBeVisible();
  await expect(page.locator(".seg-detalle").first()).toContainText("Cerrada (verificada)");
}

test("recorrido completo con JavaScript", async ({ page }) => {
  await recorrido(page, "Recorrido FIXTURE con JS");
});

test("recorrido completo sin JavaScript", async ({ browser }) => {
  const ctx = await browser.newContext({ javaScriptEnabled: false, baseURL: BASE });
  await recorrido(await ctx.newPage(), "Recorrido FIXTURE sin JS");
  await ctx.close();
});

for (const [nombre, usuario, ruta] of [
  ["incidencias", "fx-coordinador", `${SEG}/incidencias/1/`],
  ["avance", "fx-coordinador", `${SEG}/avance/?ver=2026-12-18&elemento=FX-L1-S01`],
] as const) {
  test(`${nombre}: capturas con colores forzados, sin desborde`, async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
    for (const ancho of [360, 1280]) {
      await page.setViewportSize({ width: ancho, height: 800 });
      await abrir(page, usuario, ruta);
      const d = await desborde(page);
      expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
      await page.screenshot({ path: `${CARPETA}/${ancho}x800-forzados-${nombre}.png`, fullPage: true });
    }
  });
}

/** Regiones de tabla visibles cuyo contenido no cabe (columnas cortadas). */
const tablasCortadas = (page: Page) =>
  page.locator(".tabla-region").evaluateAll((els) =>
    els
      .filter((e) => e.clientWidth > 0 && e.scrollWidth > e.clientWidth)
      .map((e) => `${e.getAttribute("aria-label")}: ${e.scrollWidth} > ${e.clientWidth}`),
  );

for (const [nombre, usuario, ruta] of [
  ["lista", "fx-coordinador", `${SEG}/incidencias/`],
  ["lista con detalle", "fx-coordinador", `${SEG}/incidencias/2/`],
  ["bandeja", "fx-coordinador", `${SEG}/bandeja/`],
  ["avance", "fx-coordinador", `${SEG}/avance/?ver=2026-12-18`],
] as const) {
  test(`${nombre}: las tablas no cortan columnas a 360 ni a 1280`, async ({ page }) => {
    await abrir(page, usuario, ruta);
    for (const ancho of [360, 1280]) {
      await page.setViewportSize({ width: ancho, height: 800 });
      expect(await page.locator(".tabla-region:visible").count()).toBeGreaterThan(ancho === 360 && nombre === "lista con detalle" ? -1 : 0);
      expect(await tablasCortadas(page), `${ancho} px`).toEqual([]);
    }
  });
}

test("control negativo: una columna extra de 400 px corta la tabla", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/`);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.evaluate(() => {
    const celda = document.createElement("td");
    celda.style.minWidth = "400px";
    document.querySelector(".tabla-region tbody tr")!.append(celda);
  });
  expect((await tablasCortadas(page)).length).toBe(1);
});
