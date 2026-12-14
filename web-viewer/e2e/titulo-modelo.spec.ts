// Visor v3 C-7 (ficha 7c): con la cabecera de menos de 56 rem el título del modelo se reduce a «FX-L1 v1» (la insignia FIXTURE ya informa) y se ve completo.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

test.describe("C-7 640×400 dsf 2", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("el título es «FX-L1 v1», visible completo (sin elipsis), con el título largo en el tooltip", async ({ page }) => {
    await abrir(page);
    const t = page.locator("#titulo");
    await expect(t).toHaveText("FX-L1 v1");
    expect(await t.evaluate((e) => e.scrollWidth <= e.clientWidth)).toBe(true);
    await t.hover();
    await page.waitForTimeout(700);
    await expect(page.locator("#tooltip")).toContainText("FIXTURE sintético");
    await expect(page.locator("#estado-modelo .estado-fixture")).toBeVisible(); // la insignia FIXTURE sigue informando
  });
});

test.describe("C-7 1280×800", () => {
  test("negativo: con la cabecera ancha (>= 56 rem) el título conserva el texto completo con FIXTURE", async ({ page }) => {
    await abrir(page);
    await expect(page.locator("#titulo")).toContainText("FIXTURE sintético");
    await expect(page.locator("#titulo")).not.toHaveText("FX-L1 v1");
  });
});

// R-12 (7d): el título también se reduce con la cabecera < 72 rem (1100 px = 68,75 rem); a 1280 (80 rem) sigue completo.
test.describe("R-12 1100×760", () => {
  test.use({ viewport: { width: 1100, height: 760 } });
  test("con la cabecera de 68,75 rem el título es «FX-L1 v1»", async ({ page }) => {
    await abrir(page);
    await expect(page.locator("#titulo")).toHaveText("FX-L1 v1");
  });
});
