// Utilidades compartidas de las pruebas del visor v2 (encargo 9).
import type { Page } from "@playwright/test";

// Línea base medida en T0 sobre el código de `main` (sin ninguna función v2), FX-L1 v1, 1280×800, render síncrono.
export const BASE_RENDER = { calls: 5, triangles: 1582, geometries: 5, textures: 1 };
// v3: 692×644 (v2 y main: 760×692). El render (calls/triángulos/geometrías) no depende del tamaño del lienzo.
export const LIENZO_BASE = { width: 692, height: 644 };

export const infoRender = (page: Page): Promise<{ calls: number; triangles: number; geometries: number; textures: number }> =>
  page.evaluate(() => (window as any).__jej.rendererInfo());

/** Pestaña de los docks (izquierdo o derecho); la cinta tiene las suyas (#cinta-tab-*) y comparte nombres como «Boceto». */
export const tab = (page: Page, nombre: string) => page.locator("#tabs-izq, #tabs-der, #tabs-inf").getByRole("tab", { name: nombre });

/** Color de vértice esperado (Uint8) de un token sRGB «rrggbb»: three guarda los colores de vértice en espacio lineal. */
export function vertice8(hexSrgb: string): number[] {
  const lin = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return [0, 2, 4].map((i) => Math.round(lin(parseInt(hexSrgb.slice(i, i + 2), 16) / 255) * 255));
}

export const hook = <T>(page: Page, fn: string, ...args: unknown[]): Promise<T> =>
  page.evaluate(([f, a]) => (window as any).__jej[f as string](...(a as unknown[])), [fn, args] as [string, unknown[]]) as Promise<T>;
