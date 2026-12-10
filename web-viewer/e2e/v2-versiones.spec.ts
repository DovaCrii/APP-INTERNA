// Encargo 9 T8: línea de versiones en la pestaña Vistas (reloj de diseño con procedencia, «copia FIXTURE», versión actual).
import { test } from "@playwright/test";
import { abrir, expect } from "./util";
import { tab } from "./util-v2";

const items = async (page: any): Promise<string[]> => (await page.locator("#linea-versiones button").allInnerTexts()).map((t: string) => t.replace(/\s+/g, " ").trim());

test("T8: 4 versiones con fecha de diseño y procedencia; v3 y v4 se declaran copia FIXTURE", async ({ page }) => {
  await abrir(page);
  await tab(page, "Vistas").click();
  const t = await items(page);
  expect(t).toHaveLength(4);
  expect(t[0]).toBe("v1 · diseño 2026-12-09 · FIXTURE");
  expect(t[1]).toMatch(/^v2 · diseño \d{4}-\d{2}-\d{2} · FIXTURE$/);
  expect(t[2]).toBe("v3 · copia FIXTURE de v1 · diseño 2026-12-09 · FIXTURE");
  expect(t[3]).toMatch(/^v4 · copia FIXTURE de v2 · /);
});

test("T8: la versión abierta lleva aria-current y cambia al cargar otra (clic en la línea de tiempo)", async ({ page }) => {
  await abrir(page);
  await tab(page, "Vistas").click();
  await expect(page.locator('#linea-versiones [aria-current="true"]')).toHaveCount(1);
  await expect(page.locator('#linea-versiones [data-version="1"]')).toHaveAttribute("aria-current", "true");
  await page.locator('#linea-versiones [data-version="2"]').click();
  await page.waitForFunction(() => (window as any).__jej.estado().version === 2);
  await expect(page.locator('#linea-versiones [data-version="2"]')).toHaveAttribute("aria-current", "true");
  await expect(page.locator('#linea-versiones [aria-current="true"]')).toHaveCount(1);
});

test("T8 negativo: sin reloj de diseño en la configuración se lee «sin dato» (no se inventa fecha)", async ({ page }) => {
  await page.route("**/scene-config-v*.json", async (ruta: any) => {
    const r = await ruta.fetch();
    const c = await r.json();
    delete c.relojes;
    await ruta.fulfill({ response: r, json: c });
  });
  await abrir(page);
  await tab(page, "Vistas").click();
  const t = await items(page);
  expect(t).toHaveLength(4);
  expect(t[0]).toBe("v1 · fecha de diseño: sin dato");
  expect(t[2]).toBe("v3 · copia FIXTURE de v1 · fecha de diseño: sin dato");
  for (const x of t) expect(x).not.toMatch(/\d{4}-\d{2}-\d{2}/);
});

test("T8 negativo: valor de reloj no ISO también da «sin dato»", async ({ page }) => {
  await page.route("**/scene-config-v*.json", async (ruta: any) => {
    const r = await ruta.fetch();
    const c = await r.json();
    c.relojes = { ...(c.relojes ?? {}), diseno: { valor: "pronto", procedencia: "DECLARADA", fuente: "x" } };
    await ruta.fulfill({ response: r, json: c });
  });
  await abrir(page);
  await tab(page, "Vistas").click();
  expect((await items(page))[0]).toBe("v1 · fecha de diseño: sin dato");
});
