// Visor v3 D-3 (ficha 7b): en los modos «uno» (1024–1279 px) y «hojas» (<1024 px) el dock lateral oculto deja un riel de 28 px con sus pestañas en vertical.
import { test } from "@playwright/test";
import { abrir, clicEn, estado, expect } from "./util";

const caja = (page: any, sel: string) => page.locator(sel).evaluate((e: Element) => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; });

test.describe("D-3 modo «uno» (1024×768)", () => {
  test.use({ viewport: { width: 1024, height: 768 } });

  test("con selección se ve #propiedades; el lienzo mide ≥ 1024−320−4−28 px y el riel izquierdo de 28 px lleva Árbol, Capas y Vistas en vertical", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
    await expect(page.locator("#propiedades")).toBeVisible();
    await expect(page.locator("#prop-id")).toBeVisible();
    const lienzo = await caja(page, "#lienzo");
    expect(lienzo.w).toBeGreaterThanOrEqual(1024 - 320 - 4 - 28 - 1);
    const riel = await caja(page, "#riel-izq");
    expect(Math.round(riel.w)).toBe(28);
    expect(await page.locator("#riel-izq button").allInnerTexts()).toEqual(["Árbol", "Capas", "Vistas"]);
    for (const b of await page.locator("#riel-izq button").all()) {
      const s = await b.evaluate((e) => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e); return { w: r.width, h: r.height, wm: c.writingMode, fs: c.fontSize, fw: c.fontWeight }; });
      expect(s.wm).toBe("vertical-rl");
      expect(s.w).toBeGreaterThanOrEqual(24);
      expect(s.h).toBeGreaterThanOrEqual(24);
      expect(s.fs).toBe("12px");
      expect(s.fw).toBe("400");
    }
    await expect(page.locator("#riel-der")).toBeHidden();
  });

  test("un clic en «Árbol» del riel intercambia los docks: se ve el árbol y el riel pasa a la derecha con Propiedades", async ({ page }) => {
    await abrir(page);
    await page.locator('#riel-izq button[data-riel-tab="estructura"]').click();
    await expect(page.locator("#panel-izq")).toBeVisible();
    await expect(page.locator("#estructura")).toBeVisible();
    await expect(page.locator("#panel-der")).toBeHidden();
    await expect(page.locator("#riel-der")).toBeVisible();
    expect(await page.locator("#riel-der button").allInnerTexts()).toEqual(["Propiedades", "Medición", "Corte", "Boceto"]);
    await page.locator('#riel-der button[data-riel-tab="propiedades"]').click();
    await expect(page.locator("#panel-der")).toBeVisible();
    await expect(page.locator("#panel-izq")).toBeHidden();
  });

  test("negativo: sin el riel «Árbol» no es alcanzable con un clic (el control del dock oculto no está a la vista)", async ({ page }) => {
    await abrir(page);
    await page.addStyleTag({ content: "#riel-izq { display: none !important; }" });
    await expect(page.locator("#tab-estructura")).toBeHidden();
    await expect(page.locator('button[data-riel-tab="estructura"]')).toBeHidden();
  });

  test("picking ±1 mm intacto con el riel (clic sobre S02 selecciona S02)", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.enfocar("FX-L1-S02"));
    await page.waitForTimeout(300);
    const c = await page.evaluate(() => (window as any).__jej.centroElemento("FX-L1-S02"));
    await clicEn(page, c);
    expect((await estado(page)).seleccion).toContain("FX-L1-S02");
  });
});

test.describe("D-3 modo «hojas» (800×600)", () => {
  test.use({ viewport: { width: 800, height: 600 } });
  test("ambos rieles a la vista; un clic en un riel abre la hoja de ese dock sin mover el lienzo", async ({ page }) => {
    await abrir(page);
    await expect(page.locator("#riel-izq")).toBeVisible();
    await expect(page.locator("#riel-der")).toBeVisible();
    const antes = await caja(page, "#lienzo");
    await page.locator('#riel-der button[data-riel-tab="medicion"]').click();
    await expect(page.locator("#panel-der")).toBeVisible();
    await expect(page.locator("#medicion")).toBeVisible();
    const despues = await caja(page, "#lienzo");
    expect(despues).toEqual(antes);
    await expect(page.locator("#riel-der")).toBeVisible(); // el riel sigue a la vista junto a la hoja
  });
});

test("D-3 negativo: a 1280 px (modo completo) no hay rieles", async ({ page }) => {
  await abrir(page);
  await expect(page.locator("#riel-izq")).toBeHidden();
  await expect(page.locator("#riel-der")).toBeHidden();
});
