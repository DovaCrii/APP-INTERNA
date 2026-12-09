import { test } from "@playwright/test";
import { abrir, aPantalla, estado, expect } from "./util";

const centro = (page: any, id: string) => page.evaluate((i: string) => (window as any).__jej.centroElemento(i), id);
const enfocar = (page: any, id: string) => page.evaluate((i: string) => (window as any).__jej.enfocar(i), id);

test("F-2.1-picking A4: clic en el centro de 6 elementos selecciona el jej_id correcto", async ({ page }) => {
  await abrir(page);
  const casos: Array<[string, string[]]> = [
    ["FX-L1-S02", ["FX-L1-S02"]],
    ["FX-L1-S05", ["FX-L1-S05"]],
    ["FX-L1-S10", ["FX-L1-S10"]], // S09 no sirve de oráculo: su centro es donde está la válvula V1
    ["FX-L1-S11", ["FX-L1-S11"]],
    ["FX-L1-TERRENO", ["FX-L1-TERRENO"]],
    ["FX-L1-V1.ACTUADOR", ["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]], // la válvula se selecciona completa
  ];
  let aciertos = 0;
  for (const [id, esperado] of casos) {
    await enfocar(page, id);
    const c = await centro(page, id);
    const s = await aPantalla(page, c);
    await page.mouse.click(s.x, s.y);
    const sel: string[] = (await estado(page)).seleccion;
    if (sel.slice().sort().join() === esperado.slice().sort().join()) aciertos++;
    else console.log(`FALLA ${id}: seleccionó ${sel}`);
  }
  expect(aciertos).toBe(6);
});

test("F-2.1-picking: clic en el vacío no selecciona y Esc limpia la selección", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S02");
  expect((await estado(page)).seleccion).toEqual(["FX-L1-S02"]);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Escape");
  expect((await estado(page)).seleccion).toEqual([]);
  const box = (await page.locator("#lienzo").boundingBox())!;
  await page.mouse.click(box.x + 6, box.y + 6);
  expect((await estado(page)).seleccion).toEqual([]);
});

test("F-2.3-propiedades: el panel muestra el jej_id, la descripción FIXTURE y el grupo de la válvula", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-V1.CUERPO");
  await expect(page.locator("#prop-id")).toHaveText("FX-L1-V1.CUERPO");
  await expect(page.locator("#propiedades")).toContainText("[FIXTURE]");
  await expect(page.locator("#propiedades")).toContainText("FX-L1-V1.ACTUADOR"); // grupo
  await expect(page.locator("#propiedades")).toContainText("ifc_guid");
});
