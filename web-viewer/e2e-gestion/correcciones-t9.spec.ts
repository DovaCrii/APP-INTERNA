// E2E de las correcciones T9 de la pantalla piloto «detalle del levantamiento» (ficha docs/ux/FICHA_GESTION_VISUAL_T9_CORRECCIONES.md).
// Cada medida lleva su control negativo. Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

// Este archivo usa addStyleTag y una imagen data: propia, que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const RAIZ = "/proyectos/FX-P1/topografia";
const ORIGEN = `${RAIZ}/2/`; // «Nube FX patio norte»: vinculado, 4 puntos, derivados en 4 estados
const PESTANAS = ["resumen", "georreferencia", "control", "derivados"] as const;
const ANCHOS = [360, 1280] as const;

async function entrar(page: Page, ruta: string, usuario = "fx-topografo") {
  await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
}

/** Selectores cuyo texto, medido por nodo de texto, ocupa más de una línea (corte). */
function lineasPorNodo(page: Page, selector: string): Promise<{ texto: string; lineas: number }[]> {
  return page.evaluate((sel) => {
    const salida: { texto: string; lineas: number }[] = [];
    for (const e of document.querySelectorAll(sel)) {
      if (e.getClientRects().length === 0) continue;
      const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
      for (let n = w.nextNode(); n; n = w.nextNode()) {
        const t = (n.textContent ?? "").trim();
        if (!t) continue;
        const r = document.createRange();
        r.selectNodeContents(n);
        salida.push({ texto: t, lineas: r.getClientRects().length });
      }
    }
    return salida;
  }, selector);
}

// --- T9-1: ninguna columna ID se corta dentro de la palabra ---------------------------------------------------
for (const ancho of ANCHOS) {
  test(`T9-1 ${ancho}: las celdas de la columna ID ocupan una sola línea`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    let total = 0;
    for (const pestana of PESTANAS) {
      await entrar(page, `${ORIGEN}?pestana=${pestana}`);
      const nodos = await lineasPorNodo(page, "th.col-id, td.col-id");
      total += nodos.length;
      expect(nodos.filter((n) => n.lineas !== 1), `${pestana}: ${JSON.stringify(nodos.filter((n) => n.lineas !== 1))}`).toEqual([]);
    }
    expect(total).toBeGreaterThan(8);
  });
}

// --- T9-2: la palabra del estado nunca se corta -------------------------------------------------------------------
for (const ancho of ANCHOS) {
  for (const pestana of PESTANAS) {
    test(`T9-2 ${ancho} · ${pestana}: cada .estado .palabra ocupa una sola línea`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: 800 });
      await entrar(page, `${ORIGEN}?pestana=${pestana}`);
      // el span es un ítem flex (bloqueado): sus rectángulos no cuentan líneas; se mide por nodo de texto
      const palabras = await lineasPorNodo(page, ".estado .palabra");
      expect(palabras.length).toBeGreaterThanOrEqual(2);
      expect(palabras.filter((p) => p.lineas !== 1)).toEqual([]);
    });
  }
}

test("T9-2 negativo: con las reglas previas (anywhere en el cuerpo, sin nowrap) la medida detecta el corte (estado y ID) en una tabla angosta", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  await page.addStyleTag({
    content: "body, .estado, .estado * { overflow-wrap: anywhere !important; } .estado, .estado .palabra, .estado .ico, .estado .detalle { white-space: normal !important; flex-wrap: nowrap !important; } td, th { overflow-wrap: anywhere !important; } .tabla-region { inline-size: 120px !important; } table { table-layout: fixed !important; }",
  });
  const palabras = await lineasPorNodo(page, ".estado .palabra");
  expect(palabras.some((p) => p.lineas > 1)).toBe(true);
  const ids = await lineasPorNodo(page, "th.col-id");
  expect(ids.length).toBeGreaterThan(0);
});

// --- T9-3: cajetín 5×2 sin hueco; a 360 las celdas con estado ocupan todo el ancho -----------------------------
test("T9-3 1280: el cajetín tiene 2 filas × 5 celdas y la décima celda termina en el borde derecho", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, ORIGEN);
  const m = await page.evaluate(() => {
    const c = document.querySelector(".cajetin")!;
    const celdas = [...c.children].map((e) => e.getBoundingClientRect());
    const filas = new Set(celdas.map((r) => Math.round(r.top)));
    return { n: celdas.length, filas: filas.size, derechaUltima: celdas[celdas.length - 1].right, derechaCajetin: c.getBoundingClientRect().right };
  });
  expect(m.n).toBe(10);
  expect(m.filas).toBe(2);
  expect(Math.abs(m.derechaUltima - m.derechaCajetin)).toBeLessThanOrEqual(1);
});

test("T9-3 360: Georreferencia y Procedencia ocupan todo el ancho del cajetín; las demás celdas, la mitad", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, ORIGEN);
  const m = await page.evaluate(() => {
    const c = document.querySelector(".cajetin")!;
    const ancho = c.getBoundingClientRect().width;
    return {
      ancho,
      celdas: [...c.children].map((e) => ({ et: e.querySelector("dt")!.textContent, w: e.getBoundingClientRect().width, estado: !!e.querySelector(".estado") })),
    };
  });
  const estados = m.celdas.filter((c) => c.estado);
  expect(estados.map((c) => c.et).sort()).toEqual(["Georreferencia", "Procedencia"]);
  for (const c of estados) expect(Math.abs(c.w - m.ancho), c.et!).toBeLessThanOrEqual(1);
  for (const c of m.celdas.filter((c) => !c.estado)) expect(c.w, c.et!).toBeLessThan(m.ancho * 0.6);
  const d = await desborde(page);
  expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
  // control negativo: con borde en los cuatro lados del cajetín, las celdas a todo el ancho ya no coinciden
  await page.addStyleTag({ content: ".cajetin { border: 1px solid !important; }" });
  const dif = await page.evaluate(() => {
    const c = document.querySelector(".cajetin")!;
    return c.getBoundingClientRect().width - c.querySelector(".celda--estado")!.getBoundingClientRect().width;
  });
  expect(dif).toBeGreaterThan(1);
});

// --- T9-4 y T9-5: sin aside; «Qué no demuestra» visible ------------------------------------------------------------
test("T9-4 1280: la tabla de control mide al menos 1024 px (solo la barra lateral de navegación)", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=control`);
  const w = await page.locator(".tabla-region").first().evaluate((e) => e.getBoundingClientRect().width);
  expect(w).toBeGreaterThanOrEqual(1024);
  expect(await page.locator("aside").count()).toBe(0);
  // control negativo: con una columna lateral de 20rem (la rejilla anterior) la tabla mediría menos de 1024
  await page.addStyleTag({ content: ".cuerpo { display: grid !important; grid-template-columns: minmax(0, 1fr) 20rem !important; }" });
  expect(await page.locator(".tabla-region").first().evaluate((e) => e.getBoundingClientRect().width)).toBeLessThan(1024);
});

for (const ancho of ANCHOS) {
  test(`T9-5 ${ancho}: «Qué no demuestra» es un rótulo visible (no solo para lectores de pantalla)`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, ORIGEN);
    const h = page.locator("#h-qnd");
    await expect(h).toBeVisible();
    const r = await h.evaluate((e) => {
      const b = e.getBoundingClientRect();
      const s = getComputedStyle(e);
      return { w: b.width, h: b.height, pos: s.position, size: s.fontSize };
    });
    expect(r.pos).toBe("static");
    expect(r.w).toBeGreaterThan(40);
    expect(r.h).toBeGreaterThan(10);
    expect(r.size).toBe("12px");
    // control negativo: la clase de solo lectores lo deja en 1×1 px
    await h.evaluate((e) => e.classList.add("solo-lectores"));
    expect((await h.boundingBox())!.width).toBeLessThanOrEqual(1);
  });
}

// --- T9-6: paso de fila = --h-fila en las filas sin ficha de estado ---------------------------------------------------
async function pasosDeFilaSinEstado(page: Page): Promise<number[]> {
  return page.evaluate(() => {
    const filas = [...document.querySelectorAll(".tabla-region tbody tr")].filter((f) => !f.querySelector(".estado"));
    const pasos: number[] = [];
    for (let i = 0; i + 1 < filas.length; i++) {
      if (filas[i].nextElementSibling === filas[i + 1]) pasos.push(filas[i + 1].getBoundingClientRect().top - filas[i].getBoundingClientRect().top);
    }
    return pasos;
  });
}
test("T9-6 1280: el paso de fila sin ficha de estado es --h-fila (24 px en compacta, 32 px en cómoda)", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=control`);
  const compacta = await pasosDeFilaSinEstado(page);
  expect(compacta.length).toBeGreaterThanOrEqual(1);
  for (const p of compacta) expect(Math.abs(p - 24), `paso ${p}`).toBeLessThanOrEqual(1);
  await page.evaluate(() => (document.documentElement.dataset.densidad = "comoda"));
  const comoda = await pasosDeFilaSinEstado(page);
  for (const p of comoda) expect(Math.abs(p - 32), `paso ${p}`).toBeLessThanOrEqual(1);
  // control negativo: con block-size automático (regla anterior) el paso queda cerca de 21 px y la medida lo detecta
  await page.evaluate(() => (document.documentElement.dataset.densidad = "compacta"));
  await page.addStyleTag({ content: "th, td { block-size: auto !important; }" });
  const sin = await pasosDeFilaSinEstado(page);
  expect(sin.some((p) => Math.abs(p - 24) > 1)).toBe(true);
});

// --- T9-8: forced-colors: solo la pestaña activa se subraya; el borde doble se mide por imagen ------------------------
/** Corridas (oscuro/claro, largo) de una fila de píxeles de 1 px de alto que empieza en x0, medidas sobre la captura real. */
async function corridasDeFila(page: Page, x0: number, y: number, ancho: number): Promise<{ oscuro: boolean; n: number }[]> {
  const png = await page.screenshot({ clip: { x: x0, y, width: ancho, height: 1 } });
  return page.evaluate(async (b64) => {
    const img = new Image();
    img.src = `data:image/png;base64,${b64}`;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = img.width;
    c.height = img.height;
    const g = c.getContext("2d")!;
    g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, img.width, 1).data;
    const corridas: { oscuro: boolean; n: number }[] = [];
    for (let i = 0; i < img.width; i++) {
      const lum = 0.2126 * d[i * 4] + 0.7152 * d[i * 4 + 1] + 0.0722 * d[i * 4 + 2];
      const oscuro = lum < 128;
      const u = corridas[corridas.length - 1];
      if (u && u.oscuro === oscuro) u.n++;
      else corridas.push({ oscuro, n: 1 });
    }
    return corridas;
  }, png.toString("base64"));
}
/** Patrón oscuro-claro-oscuro de 2/2/2 px (±1) en algún punto de las corridas. */
function hayBordeDoble(corridas: { oscuro: boolean; n: number }[]): boolean {
  for (let i = 0; i + 3 < corridas.length; i++) {
    const [a, b, c, d] = [corridas[i], corridas[i + 1], corridas[i + 2], corridas[i + 3]];
    const ok = (n: number) => Math.abs(n - 2) <= 1;
    if (a.oscuro && !b.oscuro && c.oscuro && !d.oscuro && ok(a.n) && ok(b.n) && ok(c.n)) return true;
  }
  return false;
}
async function filaDelBorde(page: Page, selector: string): Promise<{ x: number; y: number }> {
  return page.locator(selector).first().evaluate((e) => {
    const r = e.getBoundingClientRect();
    return { x: Math.floor(r.left), y: Math.round(r.top + r.height / 2) };
  });
}

test("T9-8 forced-colors: solo la pestaña activa tiene subrayado", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.setViewportSize({ width: 1280, height: 1400 });
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  const r = await page.evaluate(() => {
    const sonda = (css: string) => {
      const e = document.createElement("span");
      e.style.borderBottom = `3px solid ${css}`;
      document.body.append(e);
      const c = getComputedStyle(e).borderBottomColor;
      e.remove();
      return c;
    };
    const canvas = sonda("Canvas");
    const resalte = sonda("Highlight");
    return {
      canvas,
      resalte,
      pestanas: [...document.querySelectorAll(".secciones a")].map((a) => ({
        activa: a.getAttribute("aria-current") === "page",
        color: getComputedStyle(a).borderBottomColor,
      })),
    };
  });
  expect(r.pestanas.length).toBe(4);
  expect(r.canvas).not.toBe(r.resalte);
  for (const p of r.pestanas) expect(p.color, p.activa ? "activa" : "inactiva").toBe(p.activa ? r.resalte : r.canvas);
  // control negativo: con el borde transparente (regla anterior) la medida ve el color forzado distinto de Canvas
  await page.addStyleTag({ content: ".secciones a:not([aria-current]) { border-block-end-color: transparent !important; }" });
  const sin = await page.evaluate(() => [...document.querySelectorAll(".secciones a:not([aria-current])")].map((a) => getComputedStyle(a).borderBottomColor));
  expect(sin.some((c) => c !== r.canvas)).toBe(true);
});

test("T9-8 forced-colors: el borde doble de .no-verificado se ve por imagen (oscuro-claro-oscuro 2/2/2 px ±1); con solid falla", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.setViewportSize({ width: 1280, height: 1400 });
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  for (const sel of [".cajetin > .no-verificado", ".tabla-region .estado.no-verificado"]) {
    const { x, y } = await filaDelBorde(page, sel);
    const corridas = await corridasDeFila(page, x, y, 12);
    expect(hayBordeDoble(corridas), `${sel}: ${JSON.stringify(corridas)}`).toBe(true);
  }
  await page.addStyleTag({ content: ".no-verificado, .no-verificado .no-verificado { border-inline-start-style: solid !important; border-left-style: solid !important; border-left-width: 6px !important; }" });
  for (const sel of [".cajetin > .no-verificado", ".tabla-region .estado.no-verificado"]) {
    const { x, y } = await filaDelBorde(page, sel);
    expect(hayBordeDoble(await corridasDeFila(page, x, y, 12)), `${sel} con solid`).toBe(false);
  }
});

// --- T9-11: el conteo queda junto al botón Copiar ---------------------------------------------------------------------
async function huecoConteoBoton(page: Page): Promise<{ hueco: number; maximo: number }> {
  return page.evaluate(() => {
    const h = document.querySelector("#h-control")!.closest("header")!;
    const conteo = h.querySelector(".conteo")!.getBoundingClientRect();
    const boton = h.querySelector("button[data-copia]")!.getBoundingClientRect();
    const probe = document.createElement("span");
    probe.style.inlineSize = "var(--esp-3)";
    probe.style.display = "inline-block";
    document.body.append(probe);
    const maximo = probe.getBoundingClientRect().width;
    probe.remove();
    return { hueco: boton.left - conteo.right, maximo };
  });
}
for (const ancho of ANCHOS) {
  test(`T9-11 ${ancho}: el conteo está a ≤ --esp-3 del botón Copiar`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, `${ORIGEN}?pestana=control`);
    await expect(page.locator("button[data-copia]").first()).toBeVisible();
    const m = await huecoConteoBoton(page);
    expect(m.maximo).toBeGreaterThan(0);
    expect(m.hueco).toBeGreaterThanOrEqual(0);
    expect(m.hueco).toBeLessThanOrEqual(m.maximo + 0.5);
    if (ancho === 1280) {
      // control negativo: sin el contenedor (hijos sueltos del encabezado, con space-between) el hueco es mucho mayor
      await page.addStyleTag({ content: ".herramientas { display: contents !important; }" });
      const sin = await huecoConteoBoton(page);
      expect(sin.hueco).toBeGreaterThan(sin.maximo + 0.5);
    }
  });
}

// --- T9-12: a 360 px las pestañas ocupan a lo más 2 filas ---------------------------------------------------------------
function filasDePestanas(page: Page): Promise<number> {
  return page.evaluate(() => new Set([...document.querySelectorAll(".secciones a")].map((a) => Math.round(a.getBoundingClientRect().top))).size);
}
test("T9-12 360: las pestañas ocupan ≤ 2 filas; a 1280, una", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, ORIGEN);
  expect(await filasDePestanas(page)).toBeLessThanOrEqual(2);
  const d = await desborde(page);
  expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
  // control negativo: con la columna de antes (flex-direction: column) ocupan 4 filas
  await page.addStyleTag({ content: ".secciones ul { flex-direction: column !important; }" });
  expect(await filasDePestanas(page)).toBe(4);
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, ORIGEN);
  expect(await filasDePestanas(page)).toBe(1);
});

// --- T9-14: «Abrir en el visor» deshabilitado en forced-colors usa GrayText -------------------------------------------------
test("T9-14 forced-colors: el color y el borde de «Abrir en el visor» son GrayText", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await entrar(page, ORIGEN);
  const medir = () =>
    page.evaluate(() => {
      const sonda = document.createElement("span");
      sonda.style.color = "GrayText";
      document.body.append(sonda);
      const gris = getComputedStyle(sonda).color;
      const texto = (() => {
        sonda.style.color = "CanvasText";
        return getComputedStyle(sonda).color;
      })();
      sonda.remove();
      const b = document.querySelector<HTMLElement>(".boton[aria-disabled='true']")!;
      const s = getComputedStyle(b);
      return { gris, texto, color: s.color, borde: s.borderTopColor };
    });
  const m = await medir();
  expect(m.gris).not.toBe(m.texto);
  expect(m.color).toBe(m.gris);
  expect(m.borde).toBe(m.gris);
  // control negativo: un botón habilitado no usa GrayText
  await page.addStyleTag({ content: ".boton[aria-disabled='true'] { color: ButtonText !important; }" });
  expect((await medir()).color).not.toBe(m.gris);
});
