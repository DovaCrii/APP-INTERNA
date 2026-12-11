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

/** Instantánea de lo que fija la proyección a pantalla: cámara (posición, mira, dirección, proyección) y rect del lienzo. */
export const instantaneaEscena = (page: Page) =>
  page.evaluate(() => {
    const r = document.getElementById("lienzo")!.getBoundingClientRect();
    return { camara: (window as any).__jej.estado().camara, rect: { x: r.x, y: r.y, w: r.width, h: r.height } };
  });

/**
 * R-8: espera a que la escena esté estable: matriz de cámara y rect del lienzo sin cambio durante 3 requestAnimationFrame seguidos
 * (animaciones de cámara, redimensiones por reflujo del shell). Falla con diagnóstico si no se estabiliza en 5 s. Sin reintentos.
 */
export async function esperarEscenaEstable(page: Page): Promise<void> {
  const r = await page.evaluate(
    () =>
      new Promise<{ ok: boolean; ultima: string; previa: string }>((resolve) => {
        const lee = () => {
          const rc = document.getElementById("lienzo")!.getBoundingClientRect();
          return JSON.stringify({ camara: (window as any).__jej.estado().camara, rect: [rc.x, rc.y, rc.width, rc.height] });
        };
        let previa = lee();
        let iguales = 0;
        const t0 = performance.now();
        const paso = () => {
          const ahora = lee();
          if (ahora === previa) iguales++;
          else {
            iguales = 0;
            previa = ahora;
          }
          if (iguales >= 3) return resolve({ ok: true, ultima: ahora, previa });
          if (performance.now() - t0 > 5000) return resolve({ ok: false, ultima: ahora, previa });
          requestAnimationFrame(paso);
        };
        requestAnimationFrame(paso);
      }),
  );
  expect(r.ok, `la escena no se estabilizó en 5 s (cámara o rect del lienzo siguen cambiando): ${r.ultima}`).toBe(true);
}

export const aPantalla = async (page: Page, p: number[]) => {
  await esperarEscenaEstable(page);
  return page.evaluate((q) => (window as any).__jej.aPantalla(q[0], q[1], q[2]), p) as Promise<{ x: number; y: number }>;
};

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

/** T2 (7e): segmentos `.seg` visibles de la barra de estado con el contenido cortado (scrollWidth > clientWidth + 1), o fuera del rect de la barra. Vacío = ninguno a medias. */
export async function segmentosCortados(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const barra = document.getElementById("barra-estado")!;
    const rb = barra.getBoundingClientRect();
    const malos: string[] = [];
    for (const s of barra.querySelectorAll<HTMLElement>(".seg")) {
      if (!s.getClientRects().length) continue;
      const cortes = [s, ...s.querySelectorAll<HTMLElement>(".trunc")].filter((e) => e.getClientRects().length && e.scrollWidth > e.clientWidth + 1);
      const r = s.getBoundingClientRect();
      const fuera = r.left < rb.left - 0.5 || r.right > rb.right + 0.5 || r.top < rb.top - 0.5 || r.bottom > rb.bottom + 0.5;
      if (cortes.length || fuera) malos.push(`${s.id || s.className}: «${(s.textContent ?? "").trim()}» scrollW=${s.scrollWidth} clientW=${s.clientWidth}${fuera ? " fuera-de-barra" : ""}`);
    }
    return malos;
  });
}

/** T2 (7e): líneas que ocupa la barra de estado (segmentos visibles agrupados por la altura de su centro). */
export const lineasBarraEstado = (page: Page): Promise<number> =>
  page.evaluate(() => {
    const centros: number[] = [];
    for (const s of document.querySelectorAll<HTMLElement>("#barra-estado > .seg")) {
      if (!s.getClientRects().length) continue;
      const r = s.getBoundingClientRect();
      const cy = r.top + r.height / 2;
      if (!centros.some((c) => Math.abs(c - cy) <= 4)) centros.push(cy);
    }
    return centros.length;
  });

export { expect };
