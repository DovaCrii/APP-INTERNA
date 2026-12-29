// E2E de las correcciones T10 de la pantalla piloto «detalle del levantamiento» (ficha docs/ux/FICHA_GESTION_VISUAL_T10_REVISION.md).
// Cada medida lleva su control negativo. Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

// Este archivo usa addStyleTag (controles negativos), que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const RAIZ = "/proyectos/FX-P1/topografia";
const ORIGEN = `${RAIZ}/2/`; // «Nube FX patio norte»: vinculado, 4 puntos, derivados en 4 estados
const PESTANAS = ["resumen", "georreferencia", "control", "derivados"] as const;

async function entrar(page: Page, ruta: string, usuario = "fx-topografo") {
  await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
}

/** Nodos de texto de los selectores dados que ocupan más de una línea (corte), medidos por nodo de texto. */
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

// --- T10-1: los identificadores en mono dentro de celdas no se parten dentro del token ---------------------------------
test("T10-1 360: cada `td .mono` y `th .mono` ocupa una sola línea en todas las pestañas y la página no desborda", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  let total = 0;
  for (const pestana of PESTANAS) {
    await entrar(page, `${ORIGEN}?pestana=${pestana}`);
    const nodos = await lineasPorNodo(page, "td .mono, th .mono");
    total += nodos.length;
    expect(nodos.filter((n) => n.lineas !== 1), `${pestana}: ${JSON.stringify(nodos.filter((n) => n.lineas !== 1))}`).toEqual([]);
    const d = await desborde(page);
    expect(d.scrollWidth, `${pestana}: desborde de la página`).toBeLessThanOrEqual(d.innerWidth);
  }
  expect(total).toBeGreaterThan(8);
  // control negativo: con `overflow-wrap: anywhere` de antes, algún identificador del historial se parte
  await entrar(page, `${ORIGEN}?pestana=georreferencia`);
  await page.addStyleTag({ content: "td .mono, th .mono { overflow-wrap: anywhere !important; white-space: normal !important; }" });
  const roto = await lineasPorNodo(page, "td .mono, th .mono");
  expect(roto.some((n) => n.lineas > 1), `ningún token se partió: ${JSON.stringify(roto)}`).toBe(true);
});

// --- T10-2: cajetín sin huecos en el borde exterior (360: fila completa o par; 1280: 5×2) -----------------------------------
/** Filas del cajetín: celdas agrupadas por borde superior, con su extremo derecho y el del cajetín. */
function filasCajetin(page: Page) {
  return page.evaluate(() => {
    const c = document.querySelector(".cajetin")!;
    const derechaCajetin = c.getBoundingClientRect().right;
    const filas = new Map<number, { et: string; derecha: number; estado: boolean }[]>();
    for (const e of c.children) {
      const r = e.getBoundingClientRect();
      const fila = filas.get(Math.round(r.top)) ?? [];
      fila.push({ et: e.querySelector("dt")!.textContent!.trim(), derecha: r.right, estado: e.classList.contains("celda--estado") });
      filas.set(Math.round(r.top), fila);
    }
    return { derechaCajetin, filas: [...filas.values()] };
  });
}

test("T10-2 360: ninguna fila del cajetín deja un hueco (todas llegan al borde derecho y solo las celdas con estado van solas)", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, ORIGEN);
  const m = await filasCajetin(page);
  expect(m.filas.length).toBe(6);
  for (const fila of m.filas) {
    const ultima = fila[fila.length - 1];
    expect(Math.abs(ultima.derecha - m.derechaCajetin), fila.map((c) => c.et).join(" | ")).toBeLessThanOrEqual(1);
    if (fila.length === 1) expect(fila[0].estado, `«${fila[0].et}» sola en su fila sin ser celda con estado`).toBe(true);
    else expect(fila.length).toBe(2);
  }
  expect(m.filas.map((f) => f.map((c) => c.et).join(" | "))).toEqual([
    "Tipo | SHA-256",
    "Georreferencia",
    "Procedencia",
    "Marco vigente | EPSG declarado",
    "Datum vertical | Unidad",
    "Declaró | Declarado el",
  ]);
  const d = await desborde(page);
  expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
  // control negativo: con «Marco vigente» en 3.ª posición (orden previo) aparece una celda sola sin estado
  await page.evaluate(() => {
    const c = document.querySelector(".cajetin")!;
    const marco = [...c.children].find((e) => e.querySelector("dt")!.textContent!.trim() === "Marco vigente")!;
    c.insertBefore(marco, c.children[2]);
  });
  const previo = await filasCajetin(page);
  expect(previo.filas.some((f) => f.length === 1 && !f[0].estado), "el orden previo debía dejar un hueco").toBe(true);
});

test("T10-2 1280: el cajetín sigue en 2 filas × 5 celdas, con las certezas en la primera fila", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, ORIGEN);
  const m = await filasCajetin(page);
  expect(m.filas.map((f) => f.map((c) => c.et))).toEqual([
    ["Tipo", "SHA-256", "Georreferencia", "Procedencia", "Marco vigente"],
    ["EPSG declarado", "Datum vertical", "Unidad", "Declaró", "Declarado el"],
  ]);
  for (const fila of m.filas) expect(Math.abs(fila[4].derecha - m.derechaCajetin)).toBeLessThanOrEqual(1);
});

// --- T10-4: GrayText del botón deshabilitado, comparado con una sonda en la misma página (sin RGB fijo) ---------------------
// (T9-14 ya compara con la sonda; aquí el control negativo es el pedido por la revisión: servir gestion.css sin `color: GrayText`.)
async function medirGrayText(page: Page) {
  return page.evaluate(() => {
    const sonda = document.createElement("span");
    sonda.style.color = "GrayText";
    document.body.append(sonda);
    const gris = getComputedStyle(sonda).color;
    sonda.remove();
    const b = document.querySelector<HTMLElement>(".boton[aria-disabled='true']")!;
    return { gris, color: getComputedStyle(b).color };
  });
}

test("T10-4 forced-colors: el color de «Abrir en el visor» deshabilitado es el de la sonda GrayText; sin `color: GrayText` en la hoja deja de serlo", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await entrar(page, ORIGEN);
  const m = await medirGrayText(page);
  expect(m.color).toBe(m.gris);

  // control negativo: la misma hoja servida sin la declaración `color: GrayText`
  let quitadas = 0;
  await page.route("**/static/ui/gestion.css*", async (route) => {
    const resp = await route.fetch();
    const css = (await resp.text()).replace(/(\[aria-disabled="true"\],\s*button:disabled\s*\{\s*)color:\s*GrayText;/g, () => {
      quitadas++;
      return "$1";
    });
    await route.fulfill({ response: resp, body: css });
  });
  await entrar(page, ORIGEN);
  expect(quitadas, "la hoja debía contener la declaración").toBe(1);
  const sin = await medirGrayText(page);
  expect(sin.color).not.toBe(sin.gris);
});
