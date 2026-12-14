// Visor v3 D-15 (ficha 7b): casilla propia (1 rem, borde --border-strong, marcada en --primary con visto --on-primary, fila ≥ 24 px) y filtro de búsqueda con el estilo de los controles.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

/** Resuelve un token a rgb() usando un elemento temporal, para comparar con estilos calculados. */
const token = (page: Page, nombre: string) =>
  page.evaluate((n) => {
    const d = document.createElement("div");
    d.style.color = `var(${n})`;
    document.body.append(d);
    const c = getComputedStyle(d).color;
    d.remove();
    return c;
  }, nombre);

for (const tema of ["claro", "oscuro"] as const) {
  test(`D-15 (${tema}): la casilla mide 1 rem con borde --border-strong y fondo --surface; marcada pasa a --primary con el visto en --on-primary`, async ({ page }) => {
    await abrir(page);
    await page.evaluate((t) => (document.documentElement.dataset.tema = t), tema);
    await page.locator("#tab-capas").click();
    const cb = page.locator("label.fila-capa input").first();
    const st = () => cb.evaluate((e) => { const s = getComputedStyle(e), a = getComputedStyle(e, "::after"); return { app: s.appearance, w: s.width, h: s.height, bw: s.borderTopWidth, bc: s.borderTopColor, bg: s.backgroundColor, visto: a.borderRightColor, content: a.content, fila: e.closest("label")!.getBoundingClientRect().height }; });
    const sin = await (async () => { if (await cb.isChecked()) await cb.uncheck(); return st(); })();
    expect(sin).toMatchObject({ app: "none", w: "16px", h: "16px", bw: "1px", bc: await token(page, "--border-strong"), bg: await token(page, "--surface") });
    expect(sin.fila).toBeGreaterThanOrEqual(24);
    await cb.check();
    const con = await st();
    expect(con.bg).toBe(await token(page, "--primary"));
    expect(con.visto).toBe(await token(page, "--on-primary"));
    expect(con.content).not.toBe("none");
  });
}

test("D-15: el filtro de la tabla usa --surface, borde --border-strong y la altura de control", async ({ page }) => {
  await abrir(page);
  await page.locator("#dock-inf-alternar").click();
  await page.locator("#tab-tabla").click();
  const r = await page.locator("#tabla-filtro").evaluate((e) => { const s = getComputedStyle(e); return { bg: s.backgroundColor, bc: s.borderTopColor, bw: s.borderTopWidth, h: e.getBoundingClientRect().height }; });
  expect(r).toMatchObject({ bg: await token(page, "--surface"), bc: await token(page, "--border-strong"), bw: "1px" });
  const control = await page.evaluate(() => { const d = document.createElement("div"); d.style.height = "var(--control-h)"; document.body.append(d); const h = d.getBoundingClientRect().height; d.remove(); return h; });
  expect(r.h).toBeGreaterThanOrEqual(control - 1);
});

test("D-15: la fila de cada casilla de capa mide al menos 24×24 px (objetivo de puntero) y una casilla sin fila de 16 px se detecta", async ({ page }) => {
  await abrir(page);
  await page.locator("#tab-capas").click();
  const filas = await page.locator("label.fila-capa").evaluateAll((ls) => ls.map((l) => { const r = l.getBoundingClientRect(); return [r.width, r.height]; }));
  for (const [w, h] of filas) expect(Math.min(w, h)).toBeGreaterThanOrEqual(24);
  const solo = await page.evaluate(() => { const c = document.createElement("input"); c.type = "checkbox"; document.body.append(c); const r = c.getBoundingClientRect(); c.remove(); return Math.min(r.width, r.height); });
  expect(solo).toBeLessThan(24); // negativo: sin fila, la casilla sola no cumple 2.5.8
});

test("D-15 negativo: con el estilo nativo de casilla (appearance: auto) la medición detecta que ya no es la casilla propia", async ({ page }) => {
  await abrir(page);
  await page.locator("#tab-capas").click();
  await page.addStyleTag({ content: 'input[type="checkbox"] { appearance: auto !important; width: auto !important; border: 0 !important; }' });
  const r = await page.locator("label.fila-capa input").first().evaluate((e) => ({ app: getComputedStyle(e).appearance, bw: getComputedStyle(e).borderTopWidth }));
  expect(r).not.toMatchObject({ app: "none", bw: "1px" });
});
