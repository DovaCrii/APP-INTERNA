// Encargo 9 T9: modo presentación (T): paneles fuera, la insignia de georreferencia siempre visible, Esc sale, atajos de boceto inactivos.
import { test } from "@playwright/test";
import { abrir, estado, expect, tecla } from "./util";
import { BASE_RENDER, infoRender, LIENZO_BASE } from "./util-v2";

test("T9: T entra y sale; en presentación no hay paneles, controles de cabecera ni barra CAD y la insignia de georreferencia sigue visible", async ({ page }) => {
  await abrir(page);
  await tecla(page, "T");
  expect((await estado(page)).presentacion).toBe(true);
  for (const id of ["#panel-izq", "#panel-der", "#tema", "#versiones", "#barra-cad"]) await expect(page.locator(id)).toBeHidden();
  await expect(page.locator("#estado-georef")).toBeVisible();
  await expect(page.locator("#estado-georef")).toContainText("Georreferencia NO validada");
  await expect(page.locator("#estado-epsg")).toBeVisible();
  await expect(page.locator("#aviso-presentacion")).toBeVisible();
  await expect(page.locator("#aviso-presentacion")).toContainText("Esc para salir");
  await expect(page.locator("#estado-modo")).toContainText("presentación");
  const b = (await page.locator("#lienzo").boundingBox())!;
  expect(b.width).toBeGreaterThan(LIENZO_BASE.width); // el lienzo aprovecha el espacio de los paneles
  await tecla(page, "T");
  expect((await estado(page)).presentacion).toBe(false);
  for (const id of ["#panel-izq", "#panel-der", "#tema", "#versiones", "#barra-cad"]) await expect(page.locator(id)).toBeVisible();
});

test("T9: la insignia también se ve en presentación con georreferencia validada", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await tecla(page, "T");
  await expect(page.locator("#estado-georef")).toBeVisible();
  await expect(page.locator("#estado-georef")).toContainText("Georreferencia validada");
});

test("T9: Esc sale de la presentación y deja los paneles como estaban; al salir el lienzo vuelve a 760×692 y el render a la base", async ({ page }) => {
  await abrir(page);
  await tecla(page, "T");
  await page.keyboard.press("Escape");
  expect((await estado(page)).presentacion).toBe(false);
  await expect(page.locator("#panel-izq")).toBeVisible();
  const b = (await page.locator("#lienzo").boundingBox())!;
  expect({ width: b.width, height: b.height }).toEqual(LIENZO_BASE);
  expect(await infoRender(page)).toEqual(BASE_RENDER);
});

test("T9: si los paneles estaban ocultos (H) antes de presentar, siguen ocultos al salir", async ({ page }) => {
  await abrir(page);
  await tecla(page, "H");
  await expect(page.locator("#panel-der")).toBeHidden();
  await tecla(page, "T");
  await tecla(page, "T");
  await expect(page.locator("#panel-der")).toBeHidden();
  await tecla(page, "H");
  await expect(page.locator("#panel-der")).toBeVisible();
});

test("T9 negativo: en presentación las teclas de boceto, medir y paneles no hacen nada", async ({ page }) => {
  await abrir(page);
  await tecla(page, "T");
  for (const k of ["D", "M", "H"]) {
    await page.keyboard.press(k);
    const e = await estado(page);
    expect(e.modo, k).toBe("nav");
    expect(e.presentacion, k).toBe(true);
  }
  await expect(page.locator("#panel-der")).toBeHidden();
  // control: la navegación sí sigue funcionando (planta)
  await page.keyboard.press("1");
  await page.waitForTimeout(250);
  expect(Math.abs((await estado(page)).camara.dir[2])).toBeGreaterThan(0.99);
});

test("T9 negativo: entrar a presentación desde el boceto sale del modo boceto (no quedan atajos de dibujo activos)", async ({ page }) => {
  await abrir(page);
  await tecla(page, "D");
  expect((await estado(page)).modo).toBe("boceto");
  await page.keyboard.press("T");
  const e = await estado(page);
  expect(e.presentacion).toBe(true);
  expect(e.modo).toBe("nav");
});

test("T9 control: fuera de presentación D sí entra al boceto (el negativo anterior no pasa por otra causa)", async ({ page }) => {
  await abrir(page);
  await tecla(page, "D");
  expect((await estado(page)).modo).toBe("boceto");
});
