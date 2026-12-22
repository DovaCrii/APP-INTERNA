// E24b B1: «una línea si se puede» a 1280×800, en los datos por defecto y en los seis estados.
import { test, type Page } from "@playwright/test";
import { abrir, abrirEstado, aPantalla, expect, lineasBarraEstado } from "./util";

const CASOS = ["POR_DEFECTO", "PENDIENTE_DECLARAR", "SIN_GEOREFERENCIA", "LOCAL_DECLARADO", "VINCULADO", "EPSG_DECLARADO", "EPSG_VALIDADO"];
const LOCALES = ["POR_DEFECTO", "PENDIENTE_DECLARAR", "SIN_GEOREFERENCIA", "LOCAL_DECLARADO"];

const cargar = (page: Page, caso: string) => (caso === "POR_DEFECTO" ? abrir(page) : abrirEstado(page, caso));
const alto = (page: Page, id: string) => page.locator(id).evaluate((e) => e.getBoundingClientRect().height);
/** true si el nodo está entero dentro de la barra y sin recorte propio. */
const completo = (page: Page, id: string) =>
  page.locator(id).evaluate((e) => {
    const r = e.getBoundingClientRect();
    const b = document.getElementById("barra-estado")!.getBoundingClientRect();
    return e.scrollWidth <= e.clientWidth + 1 && r.left >= b.left - 0.5 && r.right <= b.right + 0.5 && r.bottom <= b.bottom + 0.5 && r.width > 0;
  });

for (const caso of CASOS) {
  test(`${caso}: barra en una línea de 28 px, marco y estado completos`, async ({ page }) => {
    await cargar(page, caso);
    await page.waitForTimeout(300);
    expect(await lineasBarraEstado(page)).toBe(1);
    expect(await alto(page, "#barra-estado")).toBe(28);
    expect(await completo(page, "#estado-marco")).toBe(true);
    expect(await completo(page, "#estado-georef")).toBe(true);
    const datum = (await page.locator("#estado-datum").textContent())!;
    expect(datum).toMatch(/^Datum vertical: /);
    await page.locator("#estado-datum").hover();
    await expect(page.locator("#tooltip")).toHaveText(datum);
  });

  test(`${caso}: con el cursor sobre el modelo`, async ({ page }) => {
    await cargar(page, caso);
    await page.waitForTimeout(300);
    const antes = await alto(page, "#lienzo");
    const p = await aPantalla(page, [300000, 6000000, 100]);
    await page.mouse.move(p.x - 3, p.y + 2);
    await page.mouse.move(p.x, p.y);
    await expect(page.locator("#estado-coord")).toContainText(" m");
    await page.waitForTimeout(300);
    const lineas = await lineasBarraEstado(page);
    test.info().annotations.push({ type: "lineas", description: `${caso}: ${lineas}` });
    console.log(`lineas de la barra con cursor · ${caso}: ${lineas}`);
    if (LOCALES.includes(caso)) expect(await alto(page, "#lienzo")).toBe(antes);
    else {
      expect(lineas).toBeLessThanOrEqual(2);
      if (caso !== "EPSG_VALIDADO") await expect(page.locator("#estado-coord")).toContainText("(sin validar)");
      expect(await completo(page, "#estado-coord")).toBe(true);
    }
  });
}

test("control negativo: un marco de 40 rem obliga a más de una línea", async ({ page }) => {
  await abrir(page);
  await page.addStyleTag({ content: "#estado-marco { min-width: 40rem !important; }" });
  await page.waitForTimeout(400);
  expect(await lineasBarraEstado(page)).toBeGreaterThan(1);
});
