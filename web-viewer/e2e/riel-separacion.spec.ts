// Visor v3 C-6 (ficha 7c): pestañas verticales del riel separadas >= 8 px, sin solape y dentro del riel; si no caben, las últimas pasan al menú «⋯» del riel.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const medir = (page: Page, riel: string) =>
  page.evaluate((sel) => {
    const r = document.querySelector<HTMLElement>(sel)!.getBoundingClientRect();
    const bs = [...document.querySelectorAll<HTMLElement>(`${sel} button`)].filter((b) => b.getClientRects().length > 0);
    const rects = bs.map((b) => {
      const x = b.getBoundingClientRect();
      return { t: b.textContent || b.getAttribute("aria-label"), top: x.top, bottom: x.bottom, left: x.left, right: x.right };
    });
    return { riel: { top: r.top, bottom: r.bottom, left: r.left, right: r.right }, rects };
  }, riel);

function comprobar(m: Awaited<ReturnType<typeof medir>>) {
  expect(m.rects.length).toBeGreaterThan(0);
  for (const [i, x] of m.rects.entries()) {
    expect(x.top, `«${x.t}» dentro del riel (arriba)`).toBeGreaterThanOrEqual(m.riel.top - 0.5);
    expect(x.bottom, `«${x.t}» dentro del riel (abajo)`).toBeLessThanOrEqual(m.riel.bottom + 0.5);
    expect(x.left).toBeGreaterThanOrEqual(m.riel.left - 0.5);
    expect(x.right).toBeLessThanOrEqual(m.riel.right + 0.5);
    if (i > 0) expect(x.top - m.rects[i - 1].bottom, `separación entre «${m.rects[i - 1].t}» y «${x.t}»`).toBeGreaterThanOrEqual(7.99);
  }
}

test.describe("C-6 640×400 dsf 2", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  for (const raiz of [16, 24]) {
    for (const riel of ["#riel-izq", "#riel-der"]) {
      test(`raíz ${raiz} px, ${riel}: sin solape, dentro del riel y con >= 8 px de separación`, async ({ page }) => {
        await abrir(page);
        if (raiz !== 16) await page.evaluate((r) => { document.documentElement.style.fontSize = r + "px"; window.dispatchEvent(new Event("resize")); }, raiz);
        await page.waitForTimeout(400);
        comprobar(await medir(page, riel));
      });
    }
  }

  test("si no caben (raíz 24 px, riel de alto reducido) aparece «⋯» con las pestañas que faltan, y elegirlas abre el panel", async ({ page }) => {
    await abrir(page);
    await page.addStyleTag({ content: "#riel-der { max-height: 11rem !important; }" });
    await page.evaluate(() => { document.documentElement.style.fontSize = "24px"; window.dispatchEvent(new Event("resize")); });
    await page.waitForTimeout(400);
    const mas = page.locator("#riel-der button.riel-mas");
    await expect(mas).toBeVisible();
    comprobar(await medir(page, "#riel-der"));
    const ocultas = await page.locator("#riel-der button.riel-tab[hidden]").evaluateAll((bs) => bs.map((b) => b.textContent));
    expect(ocultas.length).toBeGreaterThan(0);
    await mas.click();
    const menu = page.getByRole("menu", { name: "Más paneles derechos" });
    for (const o of ocultas) await expect(menu.getByRole("menuitem", { name: o as string, exact: true })).toBeVisible();
    await menu.getByRole("menuitem", { name: ocultas[0] as string, exact: true }).click();
    await expect(page.locator("#panel-der")).toBeVisible();
  });

  test("negativo: con el gap original de 2 px la comprobación de separación falla", async ({ page }) => {
    await abrir(page);
    await page.addStyleTag({ content: ".riel { gap: 2px !important; }" });
    await page.waitForTimeout(300);
    const m = await medir(page, "#riel-der");
    const sep = m.rects.slice(1).map((x, i) => x.top - m.rects[i].bottom);
    expect(Math.min(...sep)).toBeLessThan(8);
  });
});
