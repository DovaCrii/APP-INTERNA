// Utilidades compartidas de las pruebas del visor v2 (encargo 9).
import type { Page } from "@playwright/test";

// Línea base medida en T0 sobre el código de `main` (sin ninguna función v2), FX-L1 v1, 1280×800, render síncrono.
export const BASE_RENDER = { calls: 5, triangles: 1582, geometries: 5, textures: 1 };
export const LIENZO_BASE = { width: 760, height: 692 };

export const infoRender = (page: Page): Promise<{ calls: number; triangles: number; geometries: number; textures: number }> =>
  page.evaluate(() => (window as any).__jej.rendererInfo());

export const tab = (page: Page, nombre: string) => page.getByRole("tab", { name: nombre });
