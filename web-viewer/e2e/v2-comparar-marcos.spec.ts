// E24b T6: la comparación C1 nunca cruza marcos en silencio.
import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { abrir, abrirEstado } from "./util";
import { hook, tab } from "./util-v2";

const C1_VINCULO = readFileSync(new URL("../test/datos/comparacion_vinculo_kernel.json", import.meta.url), "utf-8");
const comparar = async (page: any) => {
  await tab(page, "Leyenda").click();
  await page.locator("#btn-comparar").click();
  await page.locator("#cmp-encabezado, #cmp-error, #cmp-estado").first().waitFor();
};

test("v2 con otra georreferencia: «No evaluado», sin colores ni tabla", async ({ page }) => {
  await page.route("**/datos/scene-config-v2.json", async (ruta) => {
    const r = await ruta.fetch();
    const c = await r.json();
    c.georeference = "georef-validada.json";
    await ruta.fulfill({ response: r, json: c });
  });
  await abrir(page);
  await comparar(page);
  await expect(page.locator("#cmp-estado")).toHaveText("No evaluado: marcos distintos");
  await expect(page.locator("#cmp-tabla")).toHaveCount(0);
  expect((await hook<any>(page, "coloreo")).activo).toBe(false);
});

const servirC1Vinculada = (page: any) => page.route("**/comparacion-v1-v2.json", (r: any) => r.fulfill({ contentType: "application/json", body: C1_VINCULO }));

test("«No evaluado» queda a la vista con los marcos de A y B, sin desplazar desde la prueba", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await abrir(page);
  await servirC1Vinculada(page);
  await comparar(page);
  await expect(page.locator("#cmp-estado")).toBeInViewport({ ratio: 0.99 });
  await expect(page.locator("#cmp-marcos")).toBeInViewport({ ratio: 0.99 });
  await page.locator("#dock-inf-cuerpo").evaluate((e) => (e.scrollTop = 0));
  await expect(page.locator("#cmp-marcos")).not.toBeInViewport({ ratio: 0.99 });
});

test("C1 con vínculo sobre datos sin ese vínculo: «No evaluado»", async ({ page }) => {
  await abrir(page);
  await servirC1Vinculada(page);
  await comparar(page);
  await expect(page.locator("#cmp-estado")).toHaveText("No evaluado: marcos distintos");
});

test("la misma C1 en VINCULADO se evalúa y lo declara", async ({ page }) => {
  await abrirEstado(page, "VINCULADO");
  await servirC1Vinculada(page); // la ruta registrada al final tiene prioridad
  await comparar(page);
  await expect(page.locator("#cmp-nota")).toHaveText("Evaluada con el vínculo FX-VINC-1");
  await expect(page.locator("#cmp-tabla")).toHaveCount(1);
});
