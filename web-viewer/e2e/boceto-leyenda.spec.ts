// Visor v3 D-14 (ficha 7b): el inspector Boceto es una rejilla de parámetros (los modos van solo en la cinta) y la leyenda no separa la etiqueta de su n más de 40 rem.
import { test } from "@playwright/test";
import { abrir, expect, tecla } from "./util";

test("D-14: el inspector Boceto tiene la rejilla Snap, Restricción, Pendiente, Ø, Texto de la nota y Ruta activa, sin botones de modo", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  await page.locator("#tab-boceto").click();
  const nombres = await page.locator("#boceto .rejilla-param .param-nombre").allInnerTexts();
  expect(nombres).toEqual(["Snap", "Restricción", "Pendiente", "Ø (mm, FIXTURE)", "Texto de la nota", "Ruta activa"]);
  for (const id of ["#sel-snap", "#sel-pend", "#sel-diam", "#nota-texto"]) await expect(page.locator(id)).toBeVisible();
  // los modos viven solo en la cinta
  for (const b of ["Ruta", "Nota", "plano-A", "plano-H", "plano-V"]) await expect(page.locator(`#boceto button[data-bt="${b}"]`)).toHaveCount(0);
  await expect(page.locator("#exportar-boceto, #limpiar-boceto")).toHaveCount(0);
  for (const c of ["herr-ruta", "herr-nota", "plano-a", "plano-h", "plano-v", "bo-exportar", "bo-limpiar"]) await expect(page.locator(`#barra-cad [data-cmd="${c}"]`)).toHaveCount(1);
});

test("D-14 negativo: la etiqueta y su campo están en columnas distintas (nombre a la izquierda del campo)", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  await page.locator("#tab-boceto").click();
  const r = await page.evaluate(() => {
    const n = document.querySelector("#boceto .param-nombre")!.getBoundingClientRect();
    const c = document.querySelector("#boceto .param-campo")!.getBoundingClientRect();
    return { izq: n.right <= c.left + 1, mismaFila: Math.abs(n.top + n.height / 2 - (c.top + c.height / 2)) < 8 };
  });
  expect(r).toEqual({ izq: true, mismaFila: true });
});

test.describe("D-14 leyenda en el dock inferior ancho (1920×1080)", () => {
  test.use({ viewport: { width: 1920, height: 1080 } });
  const medir = (page: any) =>
    page.evaluate(() => {
      const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
      const f = [...document.querySelectorAll("#leyenda-clases li")].map((li) => (li.querySelector(".leyenda-n")!.getBoundingClientRect().right - li.querySelector(".leyenda-texto")!.getBoundingClientRect().left) / rem);
      const ns = [...document.querySelectorAll("#leyenda-clases .leyenda-n")].map((e) => getComputedStyle(e).textAlign);
      return { max: Math.max(...f), n: f.length, ns };
    });
  test("la distancia etiqueta–n es ≤ 40 rem y n va alineado a la derecha", async ({ page }) => {
    await abrir(page);
    await page.locator("#dock-inf-alternar").click();
    await page.locator("#tab-leyenda").click();
    await page.locator("#sel-atributo").selectOption({ index: 1 });
    await expect(page.locator("#leyenda-clases li").first()).toBeVisible();
    const m = await medir(page);
    expect(m.n).toBeGreaterThan(1);
    expect(m.max).toBeLessThanOrEqual(40.1);
    expect(new Set(m.ns)).toEqual(new Set(["right"]));
  });
  test("negativo: sin max-width la distancia supera 40 rem en un dock ancho", async ({ page }) => {
    await abrir(page);
    await page.locator("#dock-inf-alternar").click();
    await page.locator("#tab-leyenda").click();
    await page.locator("#sel-atributo").selectOption({ index: 1 });
    await expect(page.locator("#leyenda-clases li").first()).toBeVisible();
    await page.addStyleTag({ content: ".leyenda-lista { max-width: none !important; }" });
    expect((await medir(page)).max).toBeGreaterThan(40.1);
  });
});
