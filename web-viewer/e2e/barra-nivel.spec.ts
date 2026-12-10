// Visor v3 D-10 (ficha 7b): la barra de estado se adapta a su ancho (consulta de contenedor): <72 rem selección corta y modelo «v1 · 18 el.»;
// <48 rem el modelo se reduce a la insignia FIXTURE. E, N, EL, EPSG, datum e insignia de georreferencia nunca se ocultan ni se truncan a menos de 4 caracteres.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const visibleTexto = (page: Page, sel: string) =>
  page.locator(sel).evaluate((e) => {
    const c = e.cloneNode(true) as HTMLElement;
    c.querySelectorAll(".solo-lectores, [hidden], svg").forEach((x) => x.remove());
    return (c.textContent ?? "").replace(/\s+/g, " ").trim();
  });

/** Caracteres visibles mínimos de los elementos truncados de la barra: ancho disponible / ancho de «0» en su fuente. */
const truncados = (page: Page) =>
  page.evaluate(() => {
    const c = document.createElement("canvas").getContext("2d")!;
    return [...document.querySelectorAll<HTMLElement>("#barra-estado .trunc")]
      .filter((e) => e.scrollWidth > e.clientWidth + 1)
      .map((e) => {
        const s = getComputedStyle(e);
        c.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
        return { id: e.parentElement!.id, chars: e.clientWidth / c.measureText("0").width, texto: e.textContent };
      });
  });

async function preparar(page: Page) {
  await abrir(page);
  await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
}

test("D-10 ancho (1280): selección «Selección: 1 · FX-L1-S02» y modelo completo, sin truncar a menos de 4 caracteres", async ({ page }) => {
  await preparar(page);
  await expect(page.locator("#estado-sel")).toHaveText("Selección: 1 · FX-L1-S02");
  expect(await visibleTexto(page, "#estado-sel")).toContain("Selección:");
  await expect(page.locator("#estado-modelo")).toContainText("FX-L1 v1 · 18 elementos");
  for (const x of await truncados(page)) expect(x.chars, `${x.id}: «${x.texto}»`).toBeGreaterThanOrEqual(4); // criterio de la ficha: nunca <4 caracteres antes de «…»
});

test.describe("D-10 medio (1024)", () => {
  test.use({ viewport: { width: 1024, height: 768 } });
  test("la selección pasa a ícono + «1 · FX-L1-S02» y el modelo a «v1 · 18 el.» con el texto completo en el tooltip", async ({ page }) => {
    await preparar(page);
    expect(await visibleTexto(page, "#estado-sel")).toBe("1 · FX-L1-S02");
    await expect(page.locator("#estado-sel svg")).toBeVisible();
    await expect(page.locator("#estado-sel")).toHaveText("Selección: 1 · FX-L1-S02"); // el nombre accesible no cambia
    await expect(page.locator("#estado-modelo .trunc")).toHaveText("v1 · 18 el.");
    await page.locator("#estado-modelo").hover();
    await page.waitForTimeout(700);
    await expect(page.locator("#tooltip")).toContainText("FX-L1 v1 · 18 elementos");
    for (const id of ["estado-coord", "estado-epsg", "estado-datum", "estado-georef"]) await expect(page.locator(`#${id}`)).toBeVisible();
  });
});

test.describe("D-10 estrecho (640×400, dsf 2)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("el modelo se reduce a la insignia FIXTURE; E, N, EL, EPSG, datum y georreferencia siguen visibles; ningún truncado con menos de 4 caracteres", async ({ page }) => {
    await preparar(page);
    await expect(page.locator("#estado-modelo .estado-fixture")).toBeVisible();
    await expect(page.locator("#estado-modelo .trunc")).toHaveCount(0);
    for (const id of ["estado-coord", "estado-epsg", "estado-datum", "estado-georef"]) await expect(page.locator(`#${id}`)).toBeVisible();
    const t = await truncados(page);
    for (const x of t) expect(x.chars, `${x.id}: «${x.texto}»`).toBeGreaterThanOrEqual(4);
  });
  test("negativo: con el segmento de selección forzado a 1 rem la medición lo detecta (menos de 4 caracteres)", async ({ page }) => {
    await preparar(page);
    await page.addStyleTag({ content: "#barra-estado #estado-sel { min-width: 0 !important; max-width: 1.2rem !important; flex: none !important; } #estado-sel .trunc { max-width: 1.2rem; }" });
    const t = await truncados(page);
    expect(t.some((x) => x.chars < 4)).toBe(true);
  });
});
