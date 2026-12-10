import { expect, type Page } from "@playwright/test";

export interface Mensajes {
  errores: string[];
  avisos: string[];
}

/** Recoge errores de consola y de página (criterio A3: 0 errores). */
export function vigilar(page: Page): Mensajes {
  const m: Mensajes = { errores: [], avisos: [] };
  page.on("console", (c) => {
    if (c.type() === "error") m.errores.push(c.text());
    if (c.type() === "warning") m.avisos.push(c.text());
  });
  page.on("pageerror", (e) => m.errores.push(`pageerror: ${e.message}`));
  return m;
}

export async function abrir(page: Page, query = "linea=FX-L1&v=1"): Promise<Mensajes> {
  const m = vigilar(page);
  await page.goto(`/?${query}`);
  await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
  await page.waitForTimeout(150);
  return m;
}

export const estado = (page: Page) => page.evaluate(() => (window as any).__jej.estado());
export const aPantalla = (page: Page, p: number[]) =>
  page.evaluate((q) => (window as any).__jej.aPantalla(q[0], q[1], q[2]), p) as Promise<{ x: number; y: number }>;

export async function clicEn(page: Page, p: number[]) {
  const s = await aPantalla(page, p);
  await page.mouse.click(s.x, s.y);
  return s;
}

export async function tecla(page: Page, k: string) {
  await page.locator("#lienzo").focus();
  await page.keyboard.press(k);
}

export async function capturaCanvas(page: Page): Promise<Buffer> {
  return page.locator("#lienzo").screenshot();
}

export { expect };
