// Visor v3 T9: rejilla de propiedades (categorías <details>, nombre / valor / unidad, «sin dato», jej_id truncado y copiable).
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

const E = {
  jej_id: "FX-L1-TUBO-0001-ABCDEFGHIJKLMNOP",
  nodo: "nodo_demo",
  capa: "hdpe",
  tipo: "TUBO",
  grupo: null,
  desc: "tubo sintético [FIXTURE]",
  ifc_guid: null as string | null,
  props: { od_mm: 110, cota_eje_m: 489573.2143, largo_m: 12, estado: "ok", sin_sufijo: 7, vacio: null, pts: [1.5, 2] },
};

test("T9: tres columnas, categorías abiertas, unidades por sufijo, cifras es-CL y «sin dato» literal", async ({ page }) => {
  await abrir(page);
  await page.evaluate((e) => (window as any).__jej.mostrarPropiedades(e), E);
  await expect(page.locator("#propiedades details.categoria")).toHaveCount(2);
  for (const d of await page.locator("#propiedades details.categoria").all()) await expect(d).toHaveAttribute("open", "");
  const fila = (n: string) => page.locator("#propiedades tr", { has: page.locator(`th:text-is("${n}")`) });
  expect(await fila("od_mm").locator("td").allInnerTexts()).toEqual(["110", "mm"]);
  expect(await fila("cota_eje_m").locator("td").allInnerTexts()).toEqual(["489.573,214", "m"]);
  expect(await fila("largo_m").locator("td").allInnerTexts()).toEqual(["12,000", "m"]); // C-2 (7c): todo número de una fila _m con 3 decimales fijos;
  expect(await fila("pts").locator("td").first().innerText()).toBe("1,500, 2");
  // sin sufijo reconocido: sin unidad inventada
  expect((await fila("sin_sufijo").locator("td").allInnerTexts())[1]).toBe("");
  // ausentes: literal «sin dato» y sin unidad
  expect(await fila("ifc_guid").locator("td").allInnerTexts()).toEqual(["sin dato", ""]);
  expect(await fila("vacio").locator("td").allInnerTexts()).toEqual(["sin dato", ""]);
  // cifras tabulares alineadas a la derecha; texto a la izquierda
  expect(await fila("od_mm").locator("td").first().evaluate((e) => getComputedStyle(e).textAlign)).toBe("right");
  expect(await fila("estado").locator("td").first().evaluate((e) => getComputedStyle(e).textAlign)).not.toBe("right");
  // cada tabla declara 3 columnas
  expect(await page.locator("#propiedades table.rejilla-prop").first().locator("col").count()).toBe(3);
});

test("T9: el jej_id largo se trunca al medio con el valor completo accesible y #prop-id se conserva", async ({ page }) => {
  await abrir(page);
  await page.evaluate((e) => (window as any).__jej.mostrarPropiedades(e), E);
  await expect(page.locator("#prop-id [aria-hidden=true]")).toHaveText("FX-L1-TU…KLMNOP");
  await expect(page.locator("#prop-id .solo-lectores")).toHaveText(E.jej_id);
  await page.locator("#prop-id .trunc").focus();
  await expect(page.locator("#tooltip")).toHaveText(E.jej_id);
});

test("T9: «Copiar» deja el jej_id completo en el portapapeles y lo anuncia; un id corto no se trunca", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page);
  await page.evaluate((e) => (window as any).__jej.mostrarPropiedades(e), E);
  await page.locator("#prop-copiar").click();
  await expect(page.locator("#prop-copia")).toHaveText("jej_id copiado");
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(E.jej_id);
  await page.evaluate((e) => (window as any).__jej.mostrarPropiedades({ ...e, jej_id: "FX-L1-S02" }), E);
  await expect(page.locator("#prop-id")).toHaveText("FX-L1-S02");
  await expect(page.locator("#prop-id .solo-lectores")).toHaveCount(0);
});

test("T9: sin selección el panel lo dice y con una pieza real conserva #prop-id y el texto de propiedades", async ({ page }) => {
  await abrir(page);
  await expect(page.locator("#propiedades")).toContainText("Haz clic en una pieza.");
  await page.goto("/?linea=FX-L1&v=1&pieza=FX-L1-S02");
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await expect(page.locator("#prop-id")).toHaveText("FX-L1-S02");
  await expect(page.locator("#propiedades")).toContainText("ifc_guid");
});
