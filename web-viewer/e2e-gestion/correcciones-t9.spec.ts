// E2E de las correcciones T9 de la pantalla piloto «detalle del levantamiento» (ficha docs/ux/FICHA_GESTION_VISUAL_T9_CORRECCIONES.md).
// Cada medida lleva su control negativo. Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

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
