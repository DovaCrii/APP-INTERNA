// Utilidades compartidas de las pruebas del visor v2 (encargo 9).
import type { Page } from "@playwright/test";

// Línea base medida en T0 sobre el código de `main` (sin ninguna función v2), FX-L1 v1, 1280×800, render síncrono.
export const BASE_RENDER = { calls: 5, triangles: 1582, geometries: 5, textures: 1 };
export const LIENZO_BASE = { width: 760, height: 692 };

export const infoRender = (page: Page): Promise<{ calls: number; triangles: number; geometries: number; textures: number }> =>
  page.evaluate(() => (window as any).__jej.rendererInfo());

export const tab = (page: Page, nombre: string) => page.getByRole("tab", { name: nombre });

/** Color de vértice esperado (Uint8) de un token sRGB «rrggbb»: three guarda los colores de vértice en espacio lineal. */
export function vertice8(hexSrgb: string): number[] {
  const lin = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return [0, 2, 4].map((i) => Math.round(lin(parseInt(hexSrgb.slice(i, i + 2), 16) / 255) * 255));
}

export const hook = <T>(page: Page, fn: string, ...args: unknown[]): Promise<T> =>
  page.evaluate(([f, a]) => (window as any).__jej[f as string](...(a as unknown[])), [fn, args] as [string, unknown[]]) as Promise<T>;
