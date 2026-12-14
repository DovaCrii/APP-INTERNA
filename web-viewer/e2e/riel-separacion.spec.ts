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

// R-2 (7d): a 200 % (640×400 efectivos, raíz 24 px) el rect del TEXTO (Range) queda dentro de su botón y del riel, con >= 8 px entre textos; lo que no cabe pasa al «⋯».
const medirTextos = (page: Page, riel: string) =>
  page.evaluate((sel) => {
    const rr = document.querySelector<HTMLElement>(sel)!.getBoundingClientRect();
    const bs = [...document.querySelectorAll<HTMLElement>(`${sel} button`)].filter((b) => b.getClientRects().length > 0);
    return {
      riel: { top: rr.top, bottom: rr.bottom, left: rr.left, right: rr.right },
      items: bs.map((b) => {
        const rg = document.createRange();
        rg.selectNodeContents(b);
        const t = rg.getBoundingClientRect();
        const x = b.getBoundingClientRect();
        const hayTexto = (b.textContent || "").trim().length > 0;
        return { n: b.textContent || b.getAttribute("aria-label"), hayTexto, t: { top: t.top, bottom: t.bottom, left: t.left, right: t.right }, b: { top: x.top, bottom: x.bottom, left: x.left, right: x.right } };
      }),
    };
  }, riel);

function comprobarTextos(m: Awaited<ReturnType<typeof medirTextos>>) {
  const con = m.items.filter((i) => i.hayTexto);
  expect(con.length).toBeGreaterThan(0);
  for (const [i, x] of con.entries()) {
    expect(x.t.top, `texto «${x.n}» dentro de su botón (arriba)`).toBeGreaterThanOrEqual(x.b.top - 0.5);
    expect(x.t.bottom, `texto «${x.n}» dentro de su botón (abajo)`).toBeLessThanOrEqual(x.b.bottom + 0.5);
    expect(x.t.left).toBeGreaterThanOrEqual(m.riel.left - 0.5);
    expect(x.t.right).toBeLessThanOrEqual(m.riel.right + 0.5);
    expect(x.t.top).toBeGreaterThanOrEqual(m.riel.top - 0.5);
    expect(x.t.bottom, `texto «${x.n}» dentro del riel`).toBeLessThanOrEqual(m.riel.bottom + 0.5);
    if (i > 0) expect(x.t.top - con[i - 1].t.bottom, `separación entre textos «${con[i - 1].n}» y «${x.n}»`).toBeGreaterThanOrEqual(7.99);
  }
}

test.describe("R-2 (7d) 640×400 dsf 2, raíz 24 px: rect del texto", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  // (se oculta la barra de estado: a 200 % ocupa ~126 px y el riel solo mide ~82 px; su altura es materia de R-7) la barra de estado a 200 % ocupa mucho alto y deja un riel de ~80 px (solo cabe el «⋯»): se fija un alto que deja cabida a algunas pestañas y no a todas
  for (const [riel, alto] of [["#riel-izq", "8rem"], ["#riel-der", "11rem"]] as const) {
    test(`${riel}: texto dentro del botón y del riel, >= 8 px entre textos; lo que no cabe va al «⋯»`, async ({ page }) => {
      await abrir(page);
      await page.addStyleTag({ content: `${riel} { max-height: ${alto} !important; } #app { grid-template-rows: auto 0 minmax(0, 1fr) 0 0 !important; } #cinta, #barra-estado, #dock-inf { display: none !important; }` });
      await page.evaluate(() => { document.documentElement.style.fontSize = "24px"; window.dispatchEvent(new Event("resize")); });
      await page.waitForTimeout(400);
      const m = await medirTextos(page, riel);
      comprobarTextos(m);
      expect(await page.locator(`${riel} button.riel-mas`).count(), "no caben todas: existe el «⋯»").toBe(1);
      expect(await page.locator(`${riel} button.riel-tab[hidden]`).count()).toBeGreaterThan(0);
      comprobar(await medir(page, riel));
    });
  }

  test("si la pestaña activa queda dentro del «⋯», ese botón lleva la barra de activo de 3 px y aria-label «Más paneles (activo: X)»", async ({ page }) => {
    await abrir(page);
    await page.addStyleTag({ content: "#riel-der { max-height: 6rem !important; }" });
    await page.evaluate(() => { document.documentElement.style.fontSize = "24px"; window.dispatchEvent(new Event("resize")); });
    await page.waitForTimeout(400);
    const mas = page.locator("#riel-der button.riel-mas");
    await expect(mas).toBeVisible();
    expect(await page.locator("#riel-der button.riel-tab[aria-current='true'][hidden]").count()).toBe(1);
    const nombre = await page.locator("#riel-der button.riel-tab:not(.riel-mas)[aria-current='true']").evaluate((b) => b.textContent);
    await expect(mas).toHaveAttribute("aria-label", `Más paneles (activo: ${nombre})`);
    expect(await mas.evaluate((b) => getComputedStyle(b).borderLeftWidth)).toBe("3px");
  });

  test("negativo: con botones forzados a 2rem la medición solo de botones pasa pero el rect del texto delata el desborde", async ({ page }) => {
    await abrir(page);
    await page.addStyleTag({ content: "#riel-der { max-height: 30rem !important; } #app { grid-template-rows: auto 0 minmax(0, 1fr) 0 0 !important; } #cinta, #barra-estado, #dock-inf { display: none !important; }" });
    await page.evaluate(() => { document.documentElement.style.fontSize = "24px"; window.dispatchEvent(new Event("resize")); });
    await page.waitForTimeout(400);
    // se fuerza después del reflujo (sin evento resize): los botones quedan más bajos que su texto
    await page.addStyleTag({ content: "#riel-der button.riel-tab:not(.riel-mas) { height: 2rem !important; min-height: 0 !important; }" });
    const m = await medirTextos(page, "#riel-der");
    const soloBotones = m.items.slice(1).every((x, i) => x.b.top - m.items[i].b.bottom >= 7.99);
    expect(soloBotones, "medir solo botones: separación correcta").toBe(true);
    expect(m.items.some((x) => x.hayTexto && (x.t.top < x.b.top - 0.5 || x.t.bottom > x.b.bottom + 0.5)), "el texto desborda su botón").toBe(true);
  });
});
