import { expect, test, type Page } from "@playwright/test";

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

/** Sirve los datos de la variante `datos_locales/visor_fx/estados/<estado>/` en lugar de los por defecto (E24b). */
export async function servirEstado(page: Page, estado: string): Promise<void> {
  await page.route("**/datos/**", async (ruta) => {
    const url = new URL(ruta.request().url());
    if (url.pathname.startsWith("/datos/estados/")) return ruta.continue();
    url.pathname = url.pathname.replace("/datos/", `/datos/estados/${estado}/`);
    const r = await ruta.fetch({ url: url.toString() });
    if (r.ok()) await ruta.fulfill({ response: r });
    else await ruta.fulfill({ status: 404, body: "no existe" });
  });
}

export async function abrirEstado(page: Page, estado: string, query = "linea=FX-L1&v=1"): Promise<Mensajes> {
  await servirEstado(page, estado);
  return abrir(page, query);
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

/** T5 (7e): rects del TEXTO (Range) y del botón de cada pestaña visible de un riel, y el rect del riel. */
export const medirTextosRiel = (page: Page, riel: string) =>
  page.evaluate((sel) => {
    const rr = document.querySelector<HTMLElement>(sel)!.getBoundingClientRect();
    const bs = [...document.querySelectorAll<HTMLElement>(`${sel} button`)].filter((b) => b.getClientRects().length > 0);
    return {
      riel: { top: rr.top, bottom: rr.bottom, left: rr.left, right: rr.right },
      items: bs.map((b) => {
        const rg = document.createRange();
        rg.selectNodeContents(b);
        const t = rg.getBoundingClientRect();
        const x = b.getBoundingClientRect();
        return { n: b.textContent || b.getAttribute("aria-label"), hayTexto: (b.textContent || "").trim().length > 0, t: { top: t.top, bottom: t.bottom, left: t.left, right: t.right }, b: { top: x.top, bottom: x.bottom, left: x.left, right: x.right } };
      }),
    };
  }, riel);

/** T5 (7e): problemas de la medición de textos de un riel (vacío = el texto de cada botón queda dentro de su botón y del riel, con >= 8 px entre textos). */
export function problemasTextosRiel(m: Awaited<ReturnType<typeof medirTextosRiel>>): string[] {
  const malos: string[] = [];
  const con = m.items.filter((i) => i.hayTexto);
  for (const [i, x] of con.entries()) {
    if (x.t.top < x.b.top - 0.5 || x.t.bottom > x.b.bottom + 0.5) malos.push(`«${x.n}»: el texto desborda su botón`);
    if (x.t.top < m.riel.top - 0.5 || x.t.bottom > m.riel.bottom + 0.5 || x.t.left < m.riel.left - 0.5 || x.t.right > m.riel.right + 0.5) malos.push(`«${x.n}»: el texto sale del riel`);
    if (i > 0 && x.t.top - con[i - 1].t.bottom < 7.99) malos.push(`«${con[i - 1].n}» y «${x.n}»: menos de 8 px entre textos`);
  }
  return malos;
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

/**
 * E28: baja el ancho de 640 a 400 px en pasos de 10 hasta que se cumpla `condicion`, para que las pruebas de degradación no dependan del ancho de la
 * fuente. Devuelve el ancho hallado; falla si nunca se cumple.
 */
export async function angostarHasta(page: Page, condicion: () => Promise<boolean>): Promise<number> {
  const alto = page.viewportSize()!.height;
  for (let ancho = 640; ancho >= 400; ancho -= 10) {
    await page.setViewportSize({ width: ancho, height: alto });
    await page.waitForTimeout(150);
    if (await condicion()) {
      test.info().annotations.push({ type: "ancho de degradación", description: `${ancho} px` });
      return ancho;
    }
  }
  throw new Error("la degradación no apareció entre 640 y 400 px");
}

export { expect };
