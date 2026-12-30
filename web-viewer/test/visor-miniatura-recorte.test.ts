// E59 I3: recorte 16:9 de la miniatura alrededor del modelo (medidas en píxeles de lienzo, FIXTURE).
import { describe, expect, it } from "vitest";
import { recorte, type Rect } from "../src/visor-datos/miniatura";

const lienzo = { width: 1440, height: 800 };
const libre: Rect = { x: 120, y: 12, w: 1280, h: 620 };
const centro = (r: Rect) => [r.x + r.w / 2, r.y + r.h / 2];

describe("recorte de la miniatura", () => {
  it("centra el modelo y le deja 6 % a cada lado", () => {
    const modelo = { x: 500, y: 200, w: 800, h: 300 };
    const r = recorte(libre, modelo, lienzo);
    expect(r.w).toBeCloseTo(800 * 1.12);
    expect(r.w / r.h).toBeCloseTo(16 / 9);
    expect(centro(r)).toEqual([900, 350]);
  });
  it("no baja de 640 px de ancho", () => {
    expect(recorte(libre, { x: 600, y: 300, w: 50, h: 40 }, lienzo).w).toBe(640);
  });
  it("si la zona libre ya es menor que 640, no amplía el recorte", () => {
    const chica = { x: 10, y: 100, w: 370, h: 400 };
    const tope = recorte(chica, null, lienzo).w;
    expect(recorte(chica, { x: 100, y: 200, w: 30, h: 30 }, { width: 390, height: 700 }).w).toBeLessThanOrEqual(tope);
  });
  it("nunca es mayor que el de la zona libre, ni se sale del lienzo", () => {
    const tope = recorte(libre, null, lienzo);
    const r = recorte(libre, { x: 0, y: 0, w: 1440, h: 800 }, lienzo);
    expect(r.w).toBe(tope.w);
    const borde = recorte(libre, { x: 1300, y: 700, w: 140, h: 100 }, lienzo);
    expect([borde.x + borde.w, borde.y + borde.h]).toEqual([1440, 800]);
  });
});
