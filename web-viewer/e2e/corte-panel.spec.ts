// Visor v3 D-4 (ficha 7b): pestaña «Corte» del inspector con los seis campos en rejilla etiqueta/campo/unidad; los botones comparten estado con la cinta.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";
import { tab } from "./util-v2";

const CAMPOS = ["e_min_m", "e_max_m", "n_min_m", "n_max_m", "el_min_m", "el_max_m"];
const LARGO = "-6289573.214"; // 12 caracteres

const desborde = (page: any) =>
  page.evaluate((cs: string[]) => cs.map((k) => { const i = document.getElementById(`corte-${k}`) as HTMLInputElement; return i.scrollWidth - i.clientWidth; }), CAMPOS) as Promise<number[]>;

test("D-4: el inspector tiene Propiedades · Medición · Corte · Boceto y Capas queda solo con capas e «Ignorar fondo en snap»", async ({ page }) => {
  await abrir(page);
  expect(await page.locator("#tabs-der [role=tab]").allInnerTexts()).toEqual(["Propiedades", "Medición", "Corte", "Boceto"]);
  await expect(page.locator("#capas #corte")).toHaveCount(0);
  await expect(page.locator("#capas input[type=checkbox]")).toHaveCount(6); // 5 capas + «Ignorar fondo»
  await expect(page.locator("#capas label", { hasText: "Ignorar fondo en snap" })).toHaveCount(1);
});

test("D-4: los seis campos admiten un valor de 12 caracteres sin recortarlo, alineado a la derecha y con unidad «m»", async ({ page }) => {
  await abrir(page);
  await tab(page, "Corte").click();
  for (const k of CAMPOS) await page.locator(`#corte-${k}`).fill(LARGO);
  expect((await desborde(page)).every((d) => d <= 0)).toBe(true);
  const s = await page.locator("#corte-e_min_m").evaluate((e) => { const c = getComputedStyle(e); return { ta: c.textAlign, nv: c.fontVariantNumeric }; });
  expect(s.ta).toBe("right");
  expect(s.nv).toContain("tabular-nums");
  expect(await page.locator(".corte-rejilla .corte-unidad").allInnerTexts()).toEqual(["m", "m", "m", "m", "m", "m"]);
});

test("D-4 negativo: con el ancho antiguo de 7em el mismo valor se recorta", async ({ page }) => {
  await abrir(page);
  await tab(page, "Corte").click();
  await page.addStyleTag({ content: ".corte-rejilla input { width: 7em !important; }" });
  for (const k of CAMPOS) await page.locator(`#corte-${k}`).fill(LARGO);
  expect((await desborde(page)).some((d) => d > 0)).toBe(true);
});

test("D-4: «Ajustar a selección» tiene el mismo aria-disabled en la cinta y en el panel, con y sin selección", async ({ page }) => {
  await abrir(page);
  await tab(page, "Corte").click();
  await page.locator("#cinta-tab-corte").click();
  const cinta = page.locator('#barra-cad [data-cmd="corte-ajustar"]');
  const panel = page.locator("#corte-ajustar");
  await expect(cinta).toHaveAttribute("aria-disabled", "true");
  await expect(panel).toHaveAttribute("aria-disabled", "true");
  await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
  await expect(cinta).not.toHaveAttribute("aria-disabled", /.*/);
  await expect(panel).not.toHaveAttribute("aria-disabled", /.*/);
  await page.evaluate(() => (window as any).__jej.seleccionar([]));
  await expect(panel).toHaveAttribute("aria-disabled", "true");
});

test("D-4: «Editar caja» de la cinta selecciona la pestaña Corte y enfoca E mín", async ({ page }) => {
  await abrir(page);
  await page.locator("#cinta-tab-corte").click();
  await page.locator('#barra-cad [data-cmd="corte-editar"]').click();
  await expect(page.locator("#tab-corte")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#corte-e_min_m")).toBeFocused();
});

// R-6 (7d): el panel Corte muestra coma decimal sin miles y parsea con la gramática de parsearEntrada (U1 = C + U6).
test("R-6: la caja se muestra con coma decimal y sin miles («299990,000»); «299990.5» se acepta y «299.990,5» y «300.010» se rechazan con mensaje", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await tab(page, "Corte").click();
  const e = page.locator("#corte-e_min_m");
  await expect(e).toHaveValue(/^\d+,\d{3}$/);
  expect(await e.inputValue()).not.toContain(".");
  const original = await e.inputValue();
  expect(Number(original.replace(",", "."))).toBeGreaterThan(299000);
  // aceptado: punto decimal con un solo separador
  await page.locator("#corte-e_min_m").fill("299990.5");
  await page.locator("#corte-e_max_m").fill("300500,250");
  await page.locator("#corte-n_min_m").fill("5999990");
  await page.locator("#corte-n_max_m").fill("6000500");
  await page.locator("#corte-el_min_m").fill("90");
  await page.locator("#corte-el_max_m").fill("120");
  await page.locator("#corte-aplicar").click();
  await expect(page.locator("#corte-mensaje")).toHaveText("");
  await expect(page.locator("#corte-e_min_m")).toHaveValue("299990,500");
  // rechazados (negativos)
  for (const malo of ["299.990,5", "300.010"]) {
    await page.locator("#corte-e_min_m").fill(malo);
    await page.locator("#corte-aplicar").click();
    await expect(page.locator("#corte-mensaje")).toContainText("rechazada");
    await expect(page.locator("#corte-mensaje")).toContainText(malo === "300.010" ? "ambiguo" : "miles");
    expect((await page.evaluate(() => (window as any).__jej.corte())).planos).toBe(0);
  }
  // U6 acotada (7e): «299990.123» (parte entera de 6 dígitos) no es ambiguo y el panel lo acepta
  await page.locator("#corte-e_min_m").fill("299990.123");
  await page.locator("#corte-aplicar").click();
  await expect(page.locator("#corte-mensaje")).toHaveText("");
  await expect(page.locator("#corte-e_min_m")).toHaveValue("299990,123");
});
