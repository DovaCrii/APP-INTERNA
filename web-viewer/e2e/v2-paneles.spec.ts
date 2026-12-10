// Encargo 9 (visor v2) T0/T1: línea base de render, pestañas ARIA de los paneles y construcción de DOM sin innerHTML.
import { test } from "@playwright/test";
import { abrir, expect, tecla } from "./util";
import { BASE_RENDER, infoRender, LIENZO_BASE } from "./util-v2";

test("T0 línea base: con las funciones v2 apagadas el lienzo y los contadores de render son los de main", async ({ page }) => {
  await abrir(page);
  const b = await page.locator("#lienzo").boundingBox();
  expect({ width: b?.width, height: b?.height }).toEqual(LIENZO_BASE);
  expect(await infoRender(page)).toEqual(BASE_RENDER);
});

test("T1: dos tablist con las pestañas pedidas, roles ARIA y paneles ocultos coherentes", async ({ page }) => {
  await abrir(page);
  const izq = page.locator("#tabs-izq");
  const der = page.locator("#tabs-der");
  await expect(izq).toHaveAttribute("role", "tablist");
  await expect(der).toHaveAttribute("role", "tablist");
  expect(await izq.getByRole("tab").allInnerTexts()).toEqual(["Árbol", "Capas", "Vistas"]) // v3 T8: «Estructura» pasa a «Árbol» y se ordena Árbol · Capas · Vistas;
  expect(await der.getByRole("tab").allInnerTexts()).toEqual(["Propiedades", "Medición", "Corte", "Boceto"]) // v3 T8: Leyenda pasa al dock inferior;
  await page.locator("#dock-inf-alternar").click(); // el dock inferior plegado oculta su cuerpo: se abre para comprobar su panel
  for (const t of await page.locator("#tabs-izq, #tabs-der, #tabs-inf").getByRole("tab").all()) { // solo los docks; la cinta se prueba en cinta.spec.ts
    const ctrl = await t.getAttribute("aria-controls");
    const panel = page.locator(`#${ctrl}`);
    await expect(panel).toHaveAttribute("role", "tabpanel");
    await expect(panel).toHaveAttribute("aria-labelledby", (await t.getAttribute("id"))!);
    const sel = (await t.getAttribute("aria-selected")) === "true";
    if (sel) await expect(panel).toBeVisible();
    else await expect(panel).toBeHidden();
    await expect(t).toHaveAttribute("tabindex", sel ? "0" : "-1");
  }
  await expect(izq.getByRole("tab", { name: "Capas" })).toHaveAttribute("aria-selected", "true");
  await expect(der.getByRole("tab", { name: "Propiedades" })).toHaveAttribute("aria-selected", "true");
});

test("T1: el clic y las flechas/Inicio/Fin cambian de pestaña y mueven el foco (tabindex itinerante)", async ({ page }) => {
  await abrir(page);
  // v3 T8: orden Árbol · Capas · Vistas
  await page.getByRole("tab", { name: "Árbol" }).click();
  await expect(page.locator("#estructura")).toBeVisible();
  await expect(page.locator("#capas")).toBeHidden();
  await page.getByRole("tab", { name: "Capas" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Vistas" })).toBeFocused();
  await expect(page.getByRole("tab", { name: "Vistas" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#vistas")).toBeVisible();
  await page.keyboard.press("ArrowRight"); // vuelve al principio
  await expect(page.getByRole("tab", { name: "Árbol" })).toBeFocused();
  await page.keyboard.press("ArrowLeft"); // y al final
  await expect(page.getByRole("tab", { name: "Vistas" })).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Home");
  await expect(page.getByRole("tab", { name: "Árbol" })).toBeFocused();
  await page.keyboard.press("End");
  await expect(page.getByRole("tab", { name: "Vistas" })).toBeFocused();
  // la Leyenda vive en el dock inferior: elegir su pestaña con el dock plegado lo abre; las propiedades no se tocan
  await expect(page.locator("#leyenda")).toBeHidden();
  await page.locator("#tabs-inf").getByRole("tab", { name: "Leyenda" }).click();
  await expect(page.locator("#leyenda")).toBeVisible();
  await expect(page.locator("#propiedades")).toBeVisible();
});

test("T1: medir y boceto abren su pestaña; al salir del modo se vuelve a Propiedades", async ({ page }) => {
  await abrir(page);
  await tecla(page, "m");
  await expect(page.getByRole("tab", { name: "Medición" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#medicion")).toBeVisible();
  await tecla(page, "m");
  await expect(page.getByRole("tab", { name: "Propiedades" })).toHaveAttribute("aria-selected", "true");
  await tecla(page, "d");
  await expect(page.locator("#tabs-der").getByRole("tab", { name: "Boceto" })).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#sel-snap")).toBeVisible();
});

const MALICIOSO = {
  jej_id: "X-1",
  nodo: "<b>nodo</b>",
  capa: "hdpe",
  tipo: "TUBO",
  grupo: null,
  desc: '<img src=x onerror="window.__xss=1"> descripción',
  ifc_guid: null,
  props: { nota: '<img src=x onerror="window.__xss=2">', lista: ["<script>window.__xss=3</script>", 1.23456] },
};

test("T1 negativo: una propiedad con <img onerror> se muestra como texto y no se ejecuta ni crea nodos", async ({ page }) => {
  await abrir(page);
  await page.evaluate((e) => (window as any).__jej.mostrarPropiedades(e), MALICIOSO);
  await page.waitForTimeout(200);
  expect(await page.evaluate(() => (window as any).__xss)).toBeUndefined();
  expect(await page.locator("#propiedades img, #propiedades script, #propiedades b:not(#prop-id)").count()).toBe(0);
  const t = await page.locator("#propiedades").innerText();
  expect(t).toContain('<img src=x onerror="window.__xss=2">');
  expect(t).toContain("<script>window.__xss=3</script>, 1,235");
  expect(t).toContain("<b>nodo</b>");
  // control del detector: el mismo texto vía innerHTML SÍ ejecutaría el manejador (si no, la prueba anterior no probaría nada)
  await page.evaluate(() => {
    const d = document.createElement("div");
    d.innerHTML = '<img src=x onerror="window.__xss=99">';
    document.body.append(d);
  });
  await page.waitForFunction(() => (window as any).__xss === 99);
  // control positivo: el panel normal sigue mostrando una pieza real
  await page.goto("/?linea=FX-L1&v=1&pieza=FX-L1-S02");
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await expect(page.locator("#prop-id")).toHaveText("FX-L1-S02");
});
