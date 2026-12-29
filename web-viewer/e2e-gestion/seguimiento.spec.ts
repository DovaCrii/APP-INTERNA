// E2E de Seguimiento (encargo 30). Datos FIXTURE de `sembrar_seguimiento_fx`; entra con la ruta de prueba.
// Mide desborde, axe en ambos temas y solicitudes externas, con control negativo. No prueba lector de pantalla ni cumplimiento global de WCAG.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { desborde, razon } from "./medidas";

// Este archivo usa addStyleTag (controles negativos), que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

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
  ["bandeja-vencidas", "fx-modelador", `${SEG}/bandeja/`],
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
    // a 768 solo se exige la lista de incidencias (E41b T3, V-03)
    for (const ancho of nombre === "lista" ? [360, 768, 1280] : [360, 1280]) {
      await page.setViewportSize({ width: ancho, height: 800 });
      if (ancho === 360 && nombre === "lista con detalle") {
        // a este ancho la lista no se muestra: se comprueba el detalle
        await expect(page.locator(".seg-cuerpo--detalle > .seg-principal")).toBeHidden();
        const d = await desborde(page);
        expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
        continue;
      }
      expect(await page.locator(".tabla-region:visible").count()).toBeGreaterThan(0);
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

/** Axe y capturas, a 360 y 1280 y en ambos temas, del estado que la página ya muestra (sirve tras un POST). */
async function capturarEstado(page: Page, nombre: string, carpeta = CARPETA) {
  for (const esquema of ESQUEMAS) {
    await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
    for (const ancho of [360, 1280]) {
      await page.setViewportSize({ width: ancho, height: 800 });
      expect(await violaciones(page), `${nombre} ${ancho} ${esquema}`).toEqual([]);
      const d = await desborde(page);
      expect(d.scrollWidth, `${nombre} ${ancho}`).toBeLessThanOrEqual(d.innerWidth);
      await page.screenshot({ path: `${carpeta}/${ancho}x800-${esquema}-${nombre}.png`, fullPage: true });
    }
  }
}

async function crearIncidencia(page: Page, titulo: string): Promise<string> {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/nueva/`);
  await page.getByLabel("Elemento").fill("FX-L1-S04");
  await page.getByLabel("Tipo").selectOption("DEFECTO");
  await page.getByLabel("Título").fill(titulo);
  await page.getByLabel("Prioridad").selectOption("ALTA");
  await page.getByLabel("Responsable").selectOption({ label: "fx-modelador" });
  await page.getByRole("button", { name: "Crear incidencia" }).click();
  await expect(page.getByRole("status").filter({ hasText: "creada." })).toBeVisible();
  return new URL(page.url()).pathname;
}

test("estados: 409 con el texto conservado", async ({ page }) => {
  const ruta = await crearIncidencia(page, "Conflicto FIXTURE");
  await abrir(page, "fx-modelador", ruta);
  await page.getByRole("button", { name: "Iniciar" }).click();
  await expect(page.getByRole("status").filter({ hasText: "iniciada." })).toBeVisible();
  const otra = await page.context().newPage();
  await otra.goto(ruta);
  for (const [p, texto] of [[page, "Texto que llega tarde (FIXTURE)."], [otra, "Resuelta primero (FIXTURE)."]] as const) {
    await p.locator("summary", { hasText: "Resolver" }).click();
    await p.getByLabel("Resolución").fill(texto);
  }
  await otra.getByRole("button", { name: "Resolver" }).click();
  await expect(otra.getByRole("status").filter({ hasText: "resuelta." })).toBeVisible();
  await page.getByRole("button", { name: "Resolver" }).click();
  await expect(page.getByLabel("Texto que no se guardó")).toHaveValue("Texto que llega tarde (FIXTURE).");
  await capturarEstado(page, "error-409");
});

test("estados: 422, reasignar abierto y nota de reasignación", async ({ page }) => {
  await abrir(page, "fx-coordinador", await crearIncidencia(page, "Reasignación FIXTURE"));
  await page.locator("summary", { hasText: "Descartar" }).click();
  await page.getByRole("button", { name: "Descartar" }).click();
  await expect(page.getByRole("alert")).toContainText("Escriba el motivo.");
  await capturarEstado(page, "error-422");
  await page.locator("summary", { hasText: "Reasignar" }).click();
  await capturarEstado(page, "reasignar-abierto");
  await page.locator(".seg-accion select[name=responsable]").selectOption({ label: "fx-especialista" });
  await page.locator(".seg-accion input[name=vence]").fill("2026-12-30");
  await page.getByRole("button", { name: "Reasignar" }).click();
  await expect(page.locator("main")).toContainText("Responsable: antes fx-modelador, ahora fx-especialista.");
  await capturarEstado(page, "nota-reasignacion");
});

test("avance a 360: se ve la curva angosta, con su último corte", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/avance/?ver=2026-12-18`);
  await page.setViewportSize({ width: 360, height: 800 });
  await expect(page.locator("svg.seg-curva--angosta")).toBeVisible();
  await expect(page.locator("svg.seg-curva").first()).toBeHidden();
  const region = page.locator(".seg-curva-region");
  expect(await region.evaluate((e) => e.scrollWidth <= e.clientWidth)).toBe(true);
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(page.locator("svg.seg-curva").first()).toBeVisible();
  await expect(page.locator("svg.seg-curva--angosta")).toBeHidden();
});

for (const [nombre, usuario, ruta] of [
  ["lista", "fx-coordinador", `${SEG}/incidencias/`],
  ["bandeja", "fx-modelador", `${SEG}/bandeja/`],
] as const) {
  test(`${nombre} a 360: el rótulo «Vence» no se repite`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await abrir(page, usuario, ruta);
    const texto = await page.locator("main#contenido").innerText();
    expect(texto).toMatch(/Vencida hace|Vence hoy|Vence en/);
    expect(texto).not.toMatch(/Vence:\s*Venc/);
  });
}

test("avance a 360: «Ver» y «Comparar con» ocupan el ancho completo", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await abrir(page, "fx-coordinador", `${SEG}/avance/?ver=2026-12-18&base=2026-12-11`);
  const faltan = () =>
    page.locator(".seg-barra-lectura").evaluate((f) =>
      ["ver", "base"].map((n) => f.clientWidth - f.querySelector(`select[name=${n}]`)!.closest("label")!.getBoundingClientRect().width),
    );
  for (const resto of await faltan()) expect(resto).toBeLessThanOrEqual(1);
  // control negativo: sin la regla, cada selector queda en media fila
  await page.addStyleTag({ content: ".seg-barra-lectura label { grid-column: auto !important; }" });
  for (const resto of await faltan()) expect(resto).toBeGreaterThan(100);
});

// --- declarar avance (encargo 32) ---
const CARPETA_E32 = "capturas/gestion/e32";
const DECLARAR = `${SEG}/avance/declarar/`;
const botonDeclarar = (page: Page) => page.getByRole("button", { name: "Declarar avance", exact: true });

/** Marca un tramo como completado, sin enviar. */
async function marcar(page: Page, tramo: string) {
  await page.getByRole("checkbox", { name: tramo }).check();
  await page.getByRole("radio", { name: "Completado", exact: true }).check();
}

/** El Modelador declara desde Avance y el Revisor verifica. */
async function declararYVerificar(page: Page, tramo: string) {
  await abrir(page, "fx-modelador", `${SEG}/avance/`);
  await page.getByRole("link", { name: "Declarar avance", exact: true }).click();
  await expect(page).toHaveURL(`${BASE}${DECLARAR}?linea=FX-L1`);
  await marcar(page, tramo);
  await botonDeclarar(page).click();
  await expect(page.getByRole("status").filter({ hasText: `${tramo}: declarado completado al` })).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`elemento=${tramo}`));

  await abrir(page, "fx-revisor", `${SEG}/avance/?elemento=${tramo}`);
  await page.getByRole("button", { name: "Verificar avance" }).click();
  await expect(page.getByRole("status").filter({ hasText: `${tramo}: avance verificado.` })).toBeVisible();
}

test("declarar y verificar con JavaScript", async ({ page }) => {
  await declararYVerificar(page, "FX-L1-S08");
});

test("declarar y verificar sin JavaScript", async ({ browser }) => {
  const ctx = await browser.newContext({ javaScriptEnabled: false, baseURL: BASE });
  await declararYVerificar(await ctx.newPage(), "FX-L1-S09");
  await ctx.close();
});

test("declarar: sin desborde ni columnas cortadas, axe en ambos temas y sin solicitudes externas", async ({ page }) => {
  const externas: string[] = [];
  page.on("request", (r) => {
    if (!r.url().startsWith(BASE) && !r.url().startsWith("data:")) externas.push(r.url());
  });
  await abrir(page, "fx-modelador", `${DECLARAR}?tramo=FX-L1-S11`);
  for (const ancho of ANCHOS) {
    await page.setViewportSize({ width: ancho, height: 800 });
    const d = await desborde(page);
    expect(d.scrollWidth, `${ancho} px`).toBeLessThanOrEqual(d.innerWidth);
    if (ancho === 360 || ancho === 1280) {
      expect(await tablasCortadas(page), `${ancho} px`).toEqual([]);
      // el estado se lee en texto en ambos anchos
      await expect(page.locator(".col-declarado .seg-declarado").first()).toBeVisible();
    }
  }
  await capturarEstado(page, "declarar-inicial", CARPETA_E32);
  expect(externas).toEqual([]);
});

test("declarar: tras un 422 por motivo el foco queda en el motivo", async ({ page }) => {
  await abrir(page, "fx-modelador", DECLARAR);
  await marcar(page, "FX-L1-S11");
  await page.getByLabel("Fecha del hecho").fill("2026-12-18");
  await botonDeclarar(page).click();
  await expect(page.getByRole("alert")).toContainText("escriba el motivo.");
  await expect(page.getByLabel(/^Motivo/)).toBeFocused();
  await capturarEstado(page, "declarar-422-motivo", CARPETA_E32);
});

test("declarar: el foco va al campo con error y axe pasa (qué declara, fecha)", async ({ page }) => {
  await abrir(page, "fx-modelador", DECLARAR);
  await page.getByRole("checkbox", { name: "FX-L1-S11" }).check();
  await botonDeclarar(page).click();
  await expect(page.getByRole("radio", { name: "Completado", exact: true })).toBeFocused();
  expect(await violaciones(page)).toEqual([]);
  await page.getByRole("radio", { name: "Completado", exact: true }).check();
  await page.getByLabel("Fecha del hecho").fill("");
  await botonDeclarar(page).click();
  await expect(page.getByLabel("Fecha del hecho")).toBeFocused();
  expect(await violaciones(page)).toEqual([]);
});

test("declarar: 409 sin cambio con el foco en los tramos", async ({ page }) => {
  await abrir(page, "fx-modelador", DECLARAR);
  await marcar(page, "FX-L1-S01");
  await botonDeclarar(page).click();
  await expect(page.getByRole("alert")).toContainText("Sin cambio: FX-L1-S01 ya figura completado");
  await expect(page.getByRole("checkbox").first()).toBeFocused();
  await capturarEstado(page, "declarar-409", CARPETA_E32);
});

test("declarar: capturas con colores forzados, sin desborde", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active", reducedMotion: "reduce" });
  for (const ancho of [360, 1280]) {
    await page.setViewportSize({ width: ancho, height: 800 });
    await abrir(page, "fx-modelador", `${DECLARAR}?tramo=FX-L1-S11`);
    const d = await desborde(page);
    expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
    await page.screenshot({ path: `${CARPETA_E32}/${ancho}x800-forzados-declarar.png`, fullPage: true });
  }
});

test("declarar: 200 filas no desbordan y el segundo envío se descarta", async ({ page }) => {
  await abrir(page, "fx-modelador", DECLARAR);
  await page.evaluate(() => {
    const cuerpo = document.querySelector(".seg-tabla tbody")!;
    for (let i = 0; i < 200; i++) cuerpo.append(cuerpo.firstElementChild!.cloneNode(true));
  });
  for (const ancho of ANCHOS) {
    await page.setViewportSize({ width: ancho, height: 800 });
    const d = await desborde(page);
    expect(d.scrollWidth, `${ancho} px`).toBeLessThanOrEqual(d.innerWidth);
  }
  const cancelados = await page.evaluate(() => {
    const f = document.querySelector("form[data-una-vez]")!;
    return [1, 2].map(() => !f.dispatchEvent(new Event("submit", { cancelable: true })));
  });
  expect(cancelados).toEqual([false, true]);
});


test("panel del tramo: anular abierto, con axe y sin desborde", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/avance/?elemento=FX-L1-S02`);
  await page.locator("summary", { hasText: "Anular declaración" }).first().click();
  await expect(page.getByRole("button", { name: "Anular declaración" }).first()).toBeVisible();
  await capturarEstado(page, "panel-anular", CARPETA_E32);
});

/** Tras el envío, el aviso y el campo enfocado están a la vez en la ventana. */
async function errorALaVista(page: Page) {
  await expect(page.locator("#error-declarar")).toBeInViewport();
  await expect(page.locator(":focus")).toBeInViewport();
}

test("declarar a 360×800: el error y el campo enfocado se ven juntos", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await abrir(page, "fx-modelador", DECLARAR);
  await page.getByRole("checkbox", { name: "FX-L1-S11" }).check();
  await botonDeclarar(page).click(); // sin «qué declara»
  await expect(page.getByRole("alert")).toContainText("Elija qué declara.");
  await errorALaVista(page);
  await page.getByRole("radio", { name: "Completado", exact: true }).check();
  await page.getByLabel("Fecha del hecho").fill("");
  await botonDeclarar(page).click();
  await expect(page.getByRole("alert")).toContainText("Indique la fecha del hecho.");
  await errorALaVista(page);
  await page.getByLabel("Fecha del hecho").fill("2026-12-18");
  await botonDeclarar(page).click();
  await expect(page.getByRole("alert")).toContainText("escriba el motivo.");
  await errorALaVista(page);
  await abrir(page, "fx-modelador", DECLARAR);
  await marcar(page, "FX-L1-S01");
  await botonDeclarar(page).click();
  await expect(page.getByRole("alert")).toContainText("Sin cambio:");
  await errorALaVista(page);
});

test("panel del tramo: anular deshabilitado para el Modelador", async ({ page }) => {
  await abrir(page, "fx-modelador", `${SEG}/avance/?elemento=FX-L1-S02`);
  await expect(page.getByRole("button", { name: "Anular declaración" })).toBeDisabled();
  await capturarEstado(page, "panel-anular-deshabilitado", CARPETA_E32);
});

test("crear: el error queda junto al campo, con el foco en él y sin violaciones de axe (E41 T8)", async ({ page }) => {
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/nueva/`);
  await page.getByLabel("Elemento").fill("FX-L1-S01");
  await page.getByRole("button", { name: "Crear incidencia" }).click();
  await expect(page.getByLabel("Tipo")).toBeFocused();
  await expect(page.getByLabel("Tipo")).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator("[autofocus], [aria-invalid]")).toHaveCount(1);
  await expect(page.getByLabel("Elemento")).toHaveValue("FX-L1-S01");
  expect(await violaciones(page)).toEqual([]);
});

// --- E41b T3 (V-03): en angosto los datos de la incidencia fluyen en filas ------------------------------------
test("E41b T3 incidencias a 360: los datos bajo el título comparten filas; a 1280 no se duplican", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/`);
  const datos = page.locator(".seg-tabla tbody tr").first().locator(".seg-angosta > *");
  const tops = await datos.evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().top)));
  expect(tops.length).toBe(4);
  expect(new Set(tops).size).toBeLessThan(tops.length);
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(page.locator(".seg-tabla .seg-angosta").first()).toBeHidden();
});

// --- E41b T4 (V-08, V-09): la curva no se estira y cada muestra de la leyenda queda junto a su texto ------------
test("E41b T4 avance a 1440: rótulos de la curva entre 12 y 14 px y leyenda separada por ítem", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, "fx-coordinador", `${SEG}/avance/?ver=2026-12-18`);
  const px = () =>
    page.locator("svg.seg-curva:not(.seg-curva--angosta)").evaluate((svg: SVGSVGElement) => {
      const escala = svg.getBoundingClientRect().width / svg.viewBox.baseVal.width;
      return [...svg.querySelectorAll("text")].map((t) => parseFloat(getComputedStyle(t).fontSize) * escala);
    });
  const rotulos = await px();
  expect(rotulos.length).toBeGreaterThan(0);
  for (const r of rotulos) {
    expect(r).toBeGreaterThanOrEqual(12);
    expect(r).toBeLessThanOrEqual(14);
  }
  const sep = await page.locator(".seg-leyenda").first().evaluate((u) => {
    const li = u.querySelector("li")!;
    return [parseFloat(getComputedStyle(u).columnGap), parseFloat(getComputedStyle(li).columnGap)];
  });
  expect(sep[0]).toBeGreaterThan(sep[1]);
  // control negativo: sin el ancho máximo los rótulos se agrandan
  await page.addStyleTag({ content: ".seg-curva { max-inline-size: none !important; }" });
  expect(Math.max(...(await px()))).toBeGreaterThan(14);
});

// --- E41b T6 (V-15 a V-17): columnas de la bandeja alineadas, filtros y motivos de botones ----------------------
test("E41b T6 bandeja a 1440: las columnas de todas las tablas empiezan en la misma posición", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, "fx-coordinador", `${SEG}/bandeja/`);
  const inicios = () => page.locator(".seg-tabla").evaluateAll((t) => t.map((tabla) => [...tabla.querySelectorAll("thead th")].map((th) => th.getBoundingClientRect().left)));
  const desajuste = async () => {
    const filas = await inicios();
    expect(filas.length).toBeGreaterThan(1);
    return Math.max(...filas.flatMap((f) => f.map((x, i) => Math.abs(x - filas[0][i]))));
  };
  expect(await desajuste()).toBeLessThanOrEqual(1);
  expect(await tablasCortadas(page)).toEqual([]);
  // control negativo: con anchos automáticos dejan de coincidir
  await page.addStyleTag({ content: ".seg-tabla--fija { table-layout: auto !important; } .seg-tabla--fija th { inline-size: auto !important; }" });
  expect(await desajuste()).toBeGreaterThan(1);
});

test("E41b T6: «Quitar filtros» centrado con los campos y el motivo de un botón deshabilitado queda entero", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/?q=zzzz-sin-coincidencias`);
  const centro = async (s: string) => {
    const c = (await page.locator(s).first().boundingBox())!;
    return c.y + c.height / 2;
  };
  expect(Math.abs((await centro(".filtros > a")) - (await centro(".filtros button")))).toBeLessThanOrEqual(1);
  await abrir(page, "fx-revisor", `${SEG}/avance/?ver=previa&fecha=2026-12-22&base=2026-12-18&elemento=FX-L1-S05`);
  const parrafos = await page.locator("p:has(> button:disabled)").evaluateAll((ps) =>
    ps.map((p) => {
      const b = p.querySelector("button")!.getBoundingClientRect();
      const m = p.querySelector("span")!.getBoundingClientRect();
      return m.left >= b.right || m.top >= b.bottom;
    }),
  );
  expect(parrafos.length).toBeGreaterThan(0);
  expect(parrafos.every(Boolean)).toBe(true);
});

// --- E41c C5: con error en un campo, la grilla de «Nueva incidencia» no se descuadra -----------------------------
for (const campo of ["linea", "jej_id", "tipo", "prioridad"] as const) {
  test(`E41c C5 nueva incidencia a 1440 con error en ${campo}: cada par comparte fila y el error va antes`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await abrir(page, "fx-coordinador", `${SEG}/incidencias/nueva/`);
    await page.getByLabel("Elemento").fill(campo === "jej_id" ? "NO-EXISTE" : "FX-L1-S04");
    if (campo !== "tipo") await page.getByLabel("Tipo").selectOption("DEFECTO");
    if (campo !== "prioridad") await page.getByLabel("Prioridad").selectOption("ALTA");
    await page.getByLabel("Título").fill("Incidencia FIXTURE");
    await page.getByLabel("Responsable").selectOption({ label: "fx-modelador" });
    if (campo === "linea") await page.locator("select[name=linea]").evaluate((s: HTMLSelectElement) => (s.selectedOptions[0].value = "NO"));
    await page.getByRole("button", { name: "Crear incidencia" }).click();
    await expect(page.locator(`[name=${campo}]`)).toHaveAttribute("aria-invalid", "true");
    const abajo = async (n: string) => {
      const c = (await page.locator(`[name=${n}]`).boundingBox())!;
      return c.y + c.height;
    };
    expect(Math.abs((await abajo("linea")) - (await abajo("jej_id")))).toBeLessThanOrEqual(1);
    expect(Math.abs((await abajo("tipo")) - (await abajo("prioridad")))).toBeLessThanOrEqual(1);
    const antes = await page.evaluate((n) => !!(document.getElementById("error-crear")!.compareDocumentPosition(document.querySelector(`[name=${n}]`)!) & Node.DOCUMENT_POSITION_FOLLOWING), campo);
    expect(antes).toBe(true);
  });
}

// --- E41c C6: el anillo de foco del botón principal se separa del botón -------------------------------------------
for (const esquema of ["light", "dark"] as const) {
  test(`E41c C6 ${esquema}: anillo separado 2 px, con contraste 3:1 frente al halo, y botón frente al halo`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
    await abrir(page, "fx-coordinador", `${SEG}/incidencias/nueva/`);
    await page.getByLabel("Vencimiento (opcional)").focus();
    const boton = page.getByRole("button", { name: "Crear incidencia" });
    for (let i = 0; i < 5 && !(await boton.evaluate((b) => b === document.activeElement)); i++) await page.keyboard.press("Tab");
    const e = await boton.evaluate((b) => {
      const s = getComputedStyle(b);
      return { offset: s.outlineOffset, anillo: s.outlineColor, fondo: s.backgroundColor, halo: s.boxShadow.match(/rgba?\([^)]*\)/)![0], sombra: s.boxShadow };
    });
    expect(e.offset).toBe("2px");
    expect(e.sombra).toContain("0px 0px 0px 4px");
    expect(razon(e.anillo, e.halo), "anillo frente al halo").toBeGreaterThanOrEqual(3);
    expect(razon(e.fondo, e.halo), "botón frente al halo").toBeGreaterThanOrEqual(3);
  });
}

// --- E41c C7: la tabla de Tareas cabe a 768 y los rótulos de la barra plegada no tocan los bordes ----------------
test("E41c C7: Tareas a 768 no se corta y «Desviación» queda a la vista, con todas las columnas", async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  await abrir(page, "fx-coordinador", `${SEG}/avance/?ver=2026-12-18`);
  const region = page.getByRole("region", { name: "Tabla de tareas" });
  const m = await region.evaluate((r) => ({ s: r.scrollWidth, c: r.clientWidth }));
  expect(m.s, `${m.s} > ${m.c}`).toBeLessThanOrEqual(m.c);
  await region.scrollIntoViewIfNeeded();
  await expect(region.locator("thead th", { hasText: "Desviación" })).toBeInViewport();
  expect(await region.locator("thead th:visible").count()).toBe(8);
});

test("E41c C7: barra plegada con al menos 2 px libres a cada lado de los rótulos, sin bajar de 12 px", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, "fx-coordinador", `${SEG}/incidencias/`);
  await page.getByRole("button", { name: "Plegar" }).click();
  const medidas = await page.locator(".barra-lateral").first().evaluate((barra) => {
    const b = barra.getBoundingClientRect();
    const salida: { texto: string; izq: number; der: number; px: number }[] = [];
    const paseo = document.createTreeWalker(barra, NodeFilter.SHOW_TEXT);
    for (let n = paseo.nextNode(); n; n = paseo.nextNode()) {
      const rango = document.createRange();
      rango.selectNodeContents(n);
      const r = rango.getBoundingClientRect();
      if (!n.textContent!.trim() || r.width <= 1) continue;
      salida.push({ texto: n.textContent!.trim(), izq: r.left - b.left, der: b.right - r.right, px: parseFloat(getComputedStyle(n.parentElement!).fontSize) });
    }
    return salida;
  });
  expect(medidas.map((x) => x.texto)).toContain("Seguimiento");
  for (const x of medidas) {
    expect(Math.min(x.izq, x.der), `${x.texto}: ${x.izq.toFixed(1)} y ${x.der.toFixed(1)} px`).toBeGreaterThanOrEqual(2);
    expect(x.px).toBeGreaterThanOrEqual(12);
  }
});

// --- E41c R1: en la barra plegada la marca de sección termina antes del rótulo ------------------------------------
for (const [nombre, ruta, marca] of [["Incidencias", "incidencias/", '[aria-current="page"]'], ["Bandeja", "bandeja/", ".ramo"]] as const) {
  test(`E41c R1 ${nombre}: la barra de acento de ${marca} termina antes del rótulo`, async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await abrir(page, "fx-coordinador", `${SEG}/${ruta}`);
    await page.getByRole("button", { name: "Plegar" }).click();
    const m = await page.locator(`.barra-lateral ${marca}`).first().evaluate((a) => {
      const s = getComputedStyle(a, "::before");
      const fin = a.getBoundingClientRect().top + parseFloat(s.top) + parseFloat(s.height);
      return { fin, rotulo: a.querySelector("span")!.getBoundingClientRect().top, alto: parseFloat(s.height) };
    });
    expect(m.alto).toBeGreaterThan(0);
    expect(m.fin, `${m.fin} > ${m.rotulo}`).toBeLessThanOrEqual(m.rotulo);
  });
}
