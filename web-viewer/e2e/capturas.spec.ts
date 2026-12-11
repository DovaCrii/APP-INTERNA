// Capturas de revisión de diseño (visor v3, T1/T15). Etiqueta @capturas: NO corren en el e2e normal; se lanzan con `pixi run capturas-visor`.
// Salen a web-viewer/capturas/<CAPTURAS_FASE> (OBLIGATORIA: «antes» o «despues»; sin ella la corrida falla para no sobrescribir la línea base); esa carpeta no se versiona. Solo datos sintéticos FIXTURE.
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { test } from "@playwright/test";
import { abrir, clicEn, tecla } from "./util";

// C-4 (7c): sin fase explícita no se escribe nada (antes el valor por defecto «antes» sobrescribía la línea base). Solo en modo capturas, para no romper el e2e normal.
const FASE = process.env.CAPTURAS_FASE;
if (process.env.CAPTURAS && FASE !== "antes" && FASE !== "despues") {
  throw new Error("capturas.spec.ts: defina CAPTURAS_FASE=antes|despues (ej. $env:CAPTURAS_FASE='despues')");
}
const DIR = join(import.meta.dirname, "..", "capturas", FASE ?? "sin-fase");
if (process.env.CAPTURAS) mkdirSync(DIR, { recursive: true });

for (const esquema of ["light", "dark"] as const) {
  test.describe(`@capturas ${esquema}`, () => {
    test.use({ colorScheme: esquema });

    test(`reposo con selección (${esquema})`, async ({ page }) => {
      await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S02");
      await page.screenshot({ path: join(DIR, `reposo-seleccion-${esquema}.png`) });
    });

    test(`medir con resultado (${esquema})`, async ({ page }) => {
      await abrir(page);
      await tecla(page, "m");
      const [a, b] = await page.evaluate(() => {
        const j = (window as any).__jej;
        return [j.centroElemento("FX-L1-S02"), j.centroElemento("FX-L1-S05")];
      });
      await clicEn(page, a);
      await clicEn(page, b);
      await page.screenshot({ path: join(DIR, `medir-${esquema}.png`) });
    });

    test(`boceto y rayos X (${esquema})`, async ({ page }) => {
      await abrir(page);
      await tecla(page, "d");
      await tecla(page, "x");
      await page.screenshot({ path: join(DIR, `boceto-xray-${esquema}.png`) });
    });

    test(`coloreo y leyenda (${esquema})`, async ({ page }) => {
      await abrir(page);
      await page.evaluate(() => (window as any).__jej.colorearPor("tipo"));
      await page.getByRole("tab", { name: "Leyenda" }).click();
      await page.screenshot({ path: join(DIR, `coloreo-leyenda-${esquema}.png`) });
    });

    test(`estructura y comparación (${esquema})`, async ({ page }) => {
      await abrir(page);
      await page.getByRole("tab", { name: /Estructura|Árbol/ }).click();
      await page.getByRole("tab", { name: "Leyenda" }).click();
      await page.locator("#btn-comparar").click();
      await page.waitForTimeout(300);
      await page.screenshot({ path: join(DIR, `estructura-comparacion-${esquema}.png`) });
    });
  });
}

test("@capturas 1024×768 reposo", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await abrir(page);
  await page.screenshot({ path: join(DIR, "reposo-1024x768.png") });
});
