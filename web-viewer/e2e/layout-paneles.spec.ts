// Visor v3 D-16 (ficha 7b): jej.layout/2 guarda dónde está cada panel movido; migra desde /1; un valor inválido vuelve al defecto con 1 advertencia.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";
import { hook } from "./util-v2";

const nombres = (page: Page, sel: string) => page.locator(`${sel} [role=tab]`).allInnerTexts();
const guardado = (page: Page, clave = "jej.layout/2") => page.evaluate((k) => localStorage.getItem(k), clave);
const recargar = async (page: Page) => {
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
};
const advertencias = (page: Page) => hook<any>(page, "mensajes").then((m) => m.lista.filter((x: any) => x.origen === "Diseño" && x.nivel === "aviso"));

test("D-16: mover Medición abajo y recargar la deja abajo; «Restablecer diseño» la devuelve", async ({ page }) => {
  await abrir(page);
  await page.locator("#tab-medicion").click();
  await page.locator("#menu-der").click();
  await page.getByRole("menu", { name: "Opciones del panel derecho" }).getByRole("menuitem", { name: "Abajo" }).click();
  expect(await nombres(page, "#tabs-inf")).toContain("Medición");
  expect(JSON.parse((await guardado(page))!).paneles).toEqual({ medicion: "inf" });
  await recargar(page);
  expect(await nombres(page, "#tabs-inf")).toContain("Medición");
  expect(await nombres(page, "#tabs-der")).not.toContain("Medición");
  expect(await advertencias(page)).toHaveLength(0);
  await page.evaluate(() => (window as any).__jej.ejecutar("restablecer-diseno"));
  expect(await nombres(page, "#tabs-der")).toContain("Medición");
  expect(await guardado(page)).toBeNull();
  await recargar(page);
  expect(await nombres(page, "#tabs-der")).toContain("Medición");
});

test("D-16 negativo: sin guardado, tras recargar Medición sigue arriba a la derecha (no hay estado fantasma)", async ({ page }) => {
  await abrir(page);
  await recargar(page);
  expect(await nombres(page, "#tabs-der")).toContain("Medición");
  expect(await nombres(page, "#tabs-inf")).not.toContain("Medición");
});

test("D-16: un /1 válido migra conservando los tamaños y sin advertencia", async ({ page }) => {
  await page.addInitScript(() => {
    if (!localStorage.getItem("jej.layout/2") && !sessionStorage.getItem("ya")) {
      sessionStorage.setItem("ya", "1");
      localStorage.setItem("jej.layout/1", JSON.stringify({ v: 1, izq: { ancho: 300, abierto: true }, der: { ancho: 400, abierto: true }, inf: { alto: 220, abierto: false } }));
    }
  });
  await abrir(page);
  const s = await hook<any>(page, "shell");
  expect(s.layout).toMatchObject({ v: 2, paneles: {}, izq: { ancho: 300 }, der: { ancho: 400 } });
  expect(s.invalido).toBe(false);
  expect(await advertencias(page)).toHaveLength(0);
});

for (const [nombre, valor] of [
  ["un ID desconocido", `{"v":2,"paneles":{"fantasma":"inf"},"izq":{"ancho":300,"abierto":true},"der":{"ancho":320,"abierto":true},"inf":{"alto":220,"abierto":false}}`],
  ["un ID duplicado", `{"v":2,"paneles":{"medicion":"inf","medicion":"izq"},"izq":{"ancho":300,"abierto":true},"der":{"ancho":320,"abierto":true},"inf":{"alto":220,"abierto":false}}`],
  ["JSON dañado", "{no es json"],
] as const) {
  test(`D-16: ${nombre} vuelve al defecto y deja 1 advertencia en Mensajes`, async ({ page }) => {
    await page.addInitScript((v) => localStorage.setItem("jej.layout/2", v), valor);
    await abrir(page);
    const s = await hook<any>(page, "shell");
    expect(s.invalido).toBe(true);
    expect(s.layout.izq.ancho).toBe(260);
    expect(s.layout.paneles).toEqual({});
    expect(await nombres(page, "#tabs-der")).toContain("Medición");
    expect(await advertencias(page)).toHaveLength(1);
  });
}

test("D-16: los presets de ancho se rotulan «Nombre · N px»", async ({ page }) => {
  await abrir(page);
  await page.locator("#menu-der").click();
  const menu = page.getByRole("menu", { name: "Opciones del panel derecho" });
  expect(await menu.getByRole("menuitemradio").allInnerTexts()).toEqual(["Estrecho · 260 px", "Normal · 320 px", "Ancho · 440 px"]);
  await page.keyboard.press("Escape");
  await page.locator("#menu-izq").click();
  expect(await page.getByRole("menu", { name: "Opciones del panel izquierdo" }).getByRole("menuitemradio").allInnerTexts()).toEqual(["Estrecho · 200 px", "Normal · 260 px", "Ancho · 400 px"]);
});
