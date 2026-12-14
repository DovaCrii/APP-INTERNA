// Visor v3 C-5 (ficha 7c): en las hojas a 640×400 (dsf 2) y con raíz de 24 px, ninguna pestaña visible muestra menos de 4 caracteres antes de «…»;
// las que no caben pasan al menú «⋯» con su nombre completo; «Cerrar panel» es un botón de ícono con nombre accesible y tooltip.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const caracteres = (page: Page, lista: string) =>
  page.evaluate((sel) => {
    const c = document.createElement("canvas").getContext("2d")!;
    return [...document.querySelectorAll<HTMLElement>(`${sel} [role=tab]:not([hidden]) .pestana-texto`)].map((e) => {
      const s = getComputedStyle(e);
      c.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
      const truncado = e.scrollWidth > e.clientWidth;
      return { texto: e.textContent, truncado, chars: e.clientWidth / c.measureText("0").width };
    });
  }, lista);

async function abrirHoja(page: Page, lado: "izq" | "der", raiz: number) {
  await abrir(page);
  if (raiz !== 16) await page.evaluate((r) => (document.documentElement.style.fontSize = r + "px"), raiz);
  await page.waitForTimeout(400);
  await page.locator(`button[data-cmd="dock-${lado}"]`).click();
  await expect(page.locator(`#panel-${lado}`)).toBeVisible();
  await page.waitForTimeout(300);
}

test.describe("C-5 640×400 dsf 2", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  for (const raiz of [16, 24]) {
    for (const lado of ["izq", "der"] as const) {
      test(`raíz ${raiz} px, hoja ${lado}: ninguna pestaña visible truncada con menos de 4 caracteres; las ocultas están en «⋯»`, async ({ page }) => {
        await abrirHoja(page, lado, raiz);
        const lista = `#tabs-${lado}`;
        const vis = await caracteres(page, lista);
        expect(vis.length, "al menos la pestaña activa queda visible").toBeGreaterThan(0);
        for (const t of vis) if (t.truncado) expect(t.chars, `«${t.texto}»`).toBeGreaterThanOrEqual(4);
        const ocultas = await page.locator(`${lista} [role=tab][hidden]`).evaluateAll((bs) => bs.map((b) => b.getAttribute("data-etiqueta")));
        if (ocultas.length) {
          await page.locator(`#menu-${lado}`).click();
          const menu = page.getByRole("menu", { name: lado === "izq" ? "Opciones del panel izquierdo" : "Opciones del panel derecho" });
          for (const o of ocultas) await expect(menu.getByRole("menuitem", { name: o as string, exact: true })).toBeVisible();
        }
        // la hoja respeta min(max(ancho, 26 rem), 90 vw)
        const w = await page.locator(`#panel-${lado}`).evaluate((e) => e.getBoundingClientRect().width);
        const rem = raiz;
        expect(Math.abs(w - Math.min(Math.max(lado === "izq" ? 260 : 320, 26 * rem), 0.9 * 640))).toBeLessThanOrEqual(1.5);
      });
    }
  }

  test("ajuste: con la hoja forzada a 15 rem las pestañas que no caben con 4 caracteres pasan al menú «⋯» (nombre completo) y la activa nunca se oculta", async ({ page }) => {
    await abrirHoja(page, "der", 16);
    await page.addStyleTag({ content: "#app #panel-der { width: 15rem !important; }" });
    await page.waitForTimeout(300);
    const ocultas = await page.locator("#tabs-der [role=tab][hidden]").evaluateAll((bs) => bs.map((b) => b.getAttribute("data-etiqueta")));
    expect(ocultas.length, "a 15 rem no caben las cuatro").toBeGreaterThan(0);
    await expect(page.locator('#tabs-der [role=tab][aria-selected="true"]')).toBeVisible();
    for (const t of await caracteres(page, "#tabs-der")) if (t.truncado) expect(t.chars, `«${t.texto}»`).toBeGreaterThanOrEqual(4);
    await page.locator("#menu-der").click();
    const menu = page.getByRole("menu", { name: "Opciones del panel derecho" });
    for (const o of ocultas) await expect(menu.getByRole("menuitem", { name: o as string, exact: true })).toBeVisible();
    // elegir una oculta la muestra y la deja activa
    await menu.getByRole("menuitem", { name: ocultas[0] as string, exact: true }).click();
    await expect(page.locator(`#tabs-der [role=tab][data-etiqueta="${ocultas[0]}"]`)).toBeVisible();
    await expect(page.locator(`#tabs-der [role=tab][data-etiqueta="${ocultas[0]}"]`)).toHaveAttribute("aria-selected", "true");
  });

  test("«Cerrar panel» es un botón de ícono con aria-label y tooltip, sin texto visible", async ({ page }) => {
    await abrirHoja(page, "der", 16);
    const b = page.locator("#cerrar-der");
    await expect(b).toHaveAttribute("aria-label", "Cerrar panel");
    expect(((await b.textContent()) ?? "").trim()).toBe("");
    await expect(b.locator("svg")).toBeVisible();
    await b.hover();
    await page.waitForTimeout(700);
    await expect(page.locator("#tooltip")).toHaveText("Cerrar panel");
    await b.click();
    await expect(page.locator("#panel-der")).toBeHidden();
  });

  test("negativo: forzar una pestaña a 1 rem sin pasar por el ajuste se detecta (menos de 4 caracteres)", async ({ page }) => {
    await abrirHoja(page, "der", 16);
    await page.addStyleTag({ content: "#tabs-der .pestana-texto { max-width: 1.2rem !important; }" });
    const vis = await caracteres(page, "#tabs-der");
    expect(vis.some((t) => t.truncado && t.chars < 4)).toBe(true);
  });
});
