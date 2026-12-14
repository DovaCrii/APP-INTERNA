// E2E de las correcciones T10 de la pantalla piloto «detalle del levantamiento» (ficha docs/ux/FICHA_GESTION_VISUAL_T10_REVISION.md).
// Cada medida lleva su control negativo. Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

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
