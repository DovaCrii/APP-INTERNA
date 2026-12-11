// Visor v3 D-13 (ficha 7b): con la raíz en 24 px, las pestañas de dock no saltan de línea (se recortan con «…» y tooltip) y la etiqueta de cada capa no baja bajo su casilla.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

async function raiz24(page: Page) {
  await abrir(page);
  await page.evaluate(() => (document.documentElement.style.fontSize = "24px"));
  await page.waitForTimeout(300);
}

/** Pestañas visibles cuyo top se aparta de la primera de su lista (fuera de la primera fila). */
const fueraDePrimeraFila = (page: Page) =>
  page.evaluate(() =>
    [...document.querySelectorAll(".pestanas:not(#cinta-tabs)")].flatMap((lista) => {
      const bs = [...lista.querySelectorAll<HTMLElement>("button.pestana")].filter((b) => b.getClientRects().length);
      if (!bs.length) return [];
      const top = bs[0].getBoundingClientRect().top;
      return bs.filter((b) => Math.abs(b.getBoundingClientRect().top - top) > 1).map((b) => `${lista.id}:${b.textContent}`);
    }),
  );

test("D-13: con la raíz en 24 px ninguna pestaña de dock queda fuera de la primera fila", async ({ page }) => {
  await raiz24(page);
  await page.locator("#dock-inf-alternar").click();
  expect(await fueraDePrimeraFila(page)).toEqual([]);
});

test("D-13 negativo: con flex-wrap: wrap y sin encogimiento la medición detecta pestañas en una segunda fila", async ({ page }) => {
  await raiz24(page);
  await page.addStyleTag({ content: ".pestanas { flex-wrap: wrap !important; } .pestanas button.pestana { flex: none !important; display: inline-flex !important; }" }); // C-5: también muestra las pestañas que pasaron al menú «⋯»
  expect((await fueraDePrimeraFila(page)).length).toBeGreaterThan(0);
});

test("D-13: la pestaña recortada conserva su etiqueta completa en el DOM y en el tooltip", async ({ page }) => {
  await raiz24(page);
  const r = await page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>("#tabs-izq button.pestana, #tabs-der button.pestana")]
      .map((b) => ({ txt: b.textContent!, recortada: (b.querySelector(".pestana-texto") as HTMLElement).scrollWidth > (b.querySelector(".pestana-texto") as HTMLElement).clientWidth + 1, id: b.id }))
      .filter((x) => x.recortada),
  );
  for (const x of r) {
    await page.locator(`#${x.id}`).hover();
    await page.waitForTimeout(700);
    await expect(page.locator("#tooltip")).toContainText(x.txt);
  }
  // C-5: con 24 px una pestaña se recorta (con >= 4 caracteres) o, si no cabe así, pasa al menú «⋯» del dock
  const enMenu = await page.locator("#tabs-izq [role=tab][hidden], #tabs-der [role=tab][hidden]").count();
  expect(r.length + enMenu).toBeGreaterThan(0);
});

test("D-13: cada fila de capa es casilla | muestra | etiqueta en una sola línea, con la raíz en 24 px", async ({ page }) => {
  await raiz24(page);
  await page.locator("#tab-capas").click();
  const filas = await page.locator("label.fila-capa").evaluateAll((ls) =>
    ls.map((l) => {
      const [cb, sw, tx] = [l.querySelector("input")!, l.querySelector(".swatch")!, l.querySelector(".trunc")!].map((e) => e.getBoundingClientRect());
      return { grid: getComputedStyle(l).gridTemplateColumns.split(" ").length, bajoCasilla: tx.top >= cb.bottom - 1, aLaDerecha: tx.left >= sw.right - 1, mismaLinea: Math.abs(tx.top + tx.height / 2 - (cb.top + cb.height / 2)) <= 4 };
    }),
  );
  expect(filas.length).toBeGreaterThan(0);
  for (const f of filas) expect(f).toEqual({ grid: 3, bajoCasilla: false, aLaDerecha: true, mismaLinea: true });
});

test("D-13 negativo: con la fila en flujo envolvente la etiqueta larga baja bajo su casilla y la medición lo detecta", async ({ page }) => {
  await raiz24(page);
  await page.locator("#tab-capas").click();
  await page.addStyleTag({ content: "label.fila-capa { display: flex !important; flex-wrap: wrap !important; } label.fila-capa > .trunc { max-width: none !important; white-space: normal !important; flex: 0 0 100% !important; }" });
  const baja = await page.locator("label.fila-capa").first().evaluate((l) => l.querySelector(".trunc")!.getBoundingClientRect().top >= l.querySelector("input")!.getBoundingClientRect().bottom - 1);
  expect(baja).toBe(true);
});
