// Visor v3 D-9 (ficha 7b): la última medición en tres columnas nombre / valor / unidad (valor a la derecha, cifras tabulares) y el formato técnico plegado.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test, type Page } from "@playwright/test";
import { abrir, aPantalla, expect, tecla } from "./util";
import { hook } from "./util-v2";

const ESP = JSON.parse(readFileSync(resolve(import.meta.dirname, "../../contracts/fixtures/visor_fx/esperado_medicion_fx.json"), "utf-8"));

async function medir(page: Page) {
  await abrir(page);
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  const a = await aPantalla(page, ESP.a_m);
  const b = await aPantalla(page, ESP.b_m);
  await page.mouse.click(a.x, a.y);
  await page.mouse.click(b.x, b.y);
  await expect(page.locator("#resultado-medicion")).toBeVisible();
}

/** x de la coma decimal de cada valor de las 5 filas con 3 decimales (distancias y deltas). */
const comas = (page: Page) =>
  page.locator("#resultado-medicion td.prop-valor").evaluateAll((tds) =>
    tds.slice(0, 5).map((td) => {
      const n = td.firstChild as Text;
      const i = n.textContent!.indexOf(",");
      const r = document.createRange();
      r.setStart(n, i);
      r.setEnd(n, i + 1);
      return r.getBoundingClientRect().left;
    }),
  );

test("D-9: cada fila de la última medición tiene nombre, valor y unidad en columnas propias; el valor va a la derecha", async ({ page }) => {
  await medir(page);
  const filas = await page.locator("#resultado-medicion tbody tr").evaluateAll((trs) => trs.map((tr) => ({ n: tr.children.length, th: tr.children[0].tagName, ta: getComputedStyle(tr.children[1]).textAlign, nums: getComputedStyle(tr.children[1]).fontVariantNumeric, u: tr.children[2].textContent })));
  expect(filas).toHaveLength(6);
  for (const f of filas) expect(f).toMatchObject({ n: 3, th: "TH", ta: "right" });
  expect(filas.map((f) => f.u)).toEqual(["m", "m", "m", "m", "m", "%"]);
  expect(filas[0].nums).toContain("tabular-nums");
});

test("D-9: la coma decimal de las cifras con 3 decimales queda alineada (±1 px)", async ({ page }) => {
  await medir(page);
  const xs = await comas(page);
  expect(Math.max(...xs) - Math.min(...xs)).toBeLessThanOrEqual(1);
});

test("D-9 negativo: con el valor a la izquierda y sin cifras tabulares la coma NO queda alineada", async ({ page }) => {
  await medir(page);
  await page.addStyleTag({ content: "#resultado-medicion td.prop-valor { text-align: left !important; font-variant-numeric: normal !important; }" });
  const xs = await comas(page);
  expect(Math.max(...xs) - Math.min(...xs)).toBeGreaterThan(1);
});

test("D-9: el formato técnico está en «Vista previa del formato técnico», cerrado, y al abrirlo muestra el mismo texto copiable", async ({ page }) => {
  await medir(page);
  const d = page.locator("details.vista-previa");
  await expect(d.locator("summary")).toHaveText("Vista previa del formato técnico");
  await expect(d).not.toHaveAttribute("open", "");
  await expect(page.locator("#med-texto")).toBeHidden();
  await d.locator("summary").click();
  await expect(page.locator("#med-texto")).toBeVisible();
  expect(await page.locator("#med-texto").inputValue()).toContain("M1:");
});
