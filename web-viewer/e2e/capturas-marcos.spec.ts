// Capturas de revisión de diseño de E24b (etiqueta @capturas: no corren en el e2e normal). Salen a web-viewer/capturas/marcos
// (no se versiona). Solo datos sintéticos FIXTURE. No afirma nada: son imágenes para la revisión de Opus.
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { abrir, abrirEstado, aPantalla } from "./util";
import { tab } from "./util-v2";

const DIR = join(import.meta.dirname, "..", "capturas", "marcos");
mkdirSync(DIR, { recursive: true });

const ESTADOS = ["PENDIENTE_DECLARAR", "SIN_GEOREFERENCIA", "LOCAL_DECLARADO", "VINCULADO", "EPSG_DECLARADO", "EPSG_VALIDADO"];
const TAMANOS = [
  { id: "1280x800", width: 1280, height: 800, raiz: 16 },
  { id: "640x400-raiz24", width: 640, height: 400, raiz: 24 },
];

test.describe("@capturas E24b marcos", () => {
  for (const estado of ESTADOS)
    for (const esquema of ["light", "dark"] as const)
      for (const t of TAMANOS)
        test(`popover ${estado} ${esquema} ${t.id}`, async ({ page }) => {
          await page.emulateMedia({ colorScheme: esquema });
          await page.setViewportSize({ width: t.width, height: t.height });
          await abrirEstado(page, estado);
          await page.evaluate((px) => (document.documentElement.style.fontSize = `${px}px`), t.raiz);
          await page.waitForTimeout(400);
          await page.locator("#estado-georef").click();
          await page.screenshot({ path: join(DIR, `popover-${estado}-${esquema}-${t.id}.png`) });
        });

  // barra con el cursor sobre un vértice conocido, sin popover
  const conCursor = async (page: Page, estado: string, raiz: number, nombre: string) => {
    await abrirEstado(page, estado);
    await page.evaluate((px) => (document.documentElement.style.fontSize = `${px}px`), raiz);
    await page.waitForTimeout(400);
    const p = await aPantalla(page, [300000, 6000000, 100]);
    await page.mouse.move(p.x - 3, p.y + 2);
    await expect(page.locator("#estado-coord")).toContainText(" m"); // la barra creció: el vértice se movió
    const q = await aPantalla(page, [300000, 6000000, 100]);
    await page.mouse.move(q.x, q.y);
    await expect(page.locator("#estado-coord")).toContainText(" m");
    await page.waitForTimeout(300);
    await page.screenshot({ path: join(DIR, `${nombre}.png`) });
  };

  for (const estado of ESTADOS)
    test(`barra con cursor ${estado} 1280x800`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: "light" });
      await conCursor(page, estado, 16, `barra-cursor-${estado}-1280x800`);
    });

  for (const estado of ["LOCAL_DECLARADO", "VINCULADO"])
    test(`barra con cursor ${estado} 640x400`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: "light" });
      await page.setViewportSize({ width: 640, height: 400 });
      await conCursor(page, estado, 24, `barra-cursor-${estado}-640x400-raiz24`);
    });

  test("selector de marcos con los datos por defecto", async ({ page }) => {
    await abrir(page);
    await page.locator("#estado-marco button").click();
    await page.screenshot({ path: join(DIR, "selector-por-defecto.png") });
  });

  test("C1 no evaluada", async ({ page }) => {
    await page.route("**/datos/scene-config-v2.json", async (ruta) => {
      const r = await ruta.fetch();
      const c = await r.json();
      c.georeference = "georef-validada.json";
      await ruta.fulfill({ response: r, json: c });
    });
    await abrir(page);
    await tab(page, "Leyenda").click();
    await page.locator("#btn-comparar").click();
    await page.locator("#cmp-estado").waitFor();
    await page.locator("#cmp-estado").scrollIntoViewIfNeeded();
    await page.screenshot({ path: join(DIR, "c1-no-evaluada.png") });
  });

  test("panel Corte en coordenadas locales", async ({ page }) => {
    await abrirEstado(page, "PENDIENTE_DECLARAR");
    await tab(page, "Corte").click();
    await page.screenshot({ path: join(DIR, "corte-local.png") });
  });
});
