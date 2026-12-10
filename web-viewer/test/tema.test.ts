import { describe, expect, it } from "vitest";
import { aplicarTema, CLAVE_TEMA, etiquetaTema, guardarTema, leerTema, normalizarTema, siguienteTema } from "../src/ui/tema";

const raiz = () => ({ dataset: {} as Record<string, string | undefined> });
const almacen = (inicial?: string) => {
  const m = new Map<string, string>(inicial === undefined ? [] : [[CLAVE_TEMA, inicial]]);
  return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v), m };
};

describe("tema", () => {
  it("siguienteTema recorre auto → claro → oscuro → auto", () => {
    expect(siguienteTema("auto")).toBe("claro");
    expect(siguienteTema("claro")).toBe("oscuro");
    expect(siguienteTema("oscuro")).toBe("auto");
  });
  it("aplicarTema fija y quita data-tema", () => {
    const r = raiz();
    aplicarTema("oscuro", r);
    expect(r.dataset.tema).toBe("oscuro");
    aplicarTema("claro", r);
    expect(r.dataset.tema).toBe("claro");
    aplicarTema("auto", r);
    expect(r.dataset.tema).toBeUndefined();
  });
  it("control negativo: un valor inválido guardado o aplicado equivale a auto", () => {
    expect(normalizarTema("rosado")).toBe("auto");
    expect(normalizarTema(null)).toBe("auto");
    expect(leerTema(almacen("rosado"))).toBe("auto");
    expect(leerTema(almacen())).toBe("auto");
    const r = raiz();
    aplicarTema("rosado" as never, r);
    expect(r.dataset.tema).toBeUndefined();
    expect(siguienteTema("rosado" as never)).toBe("claro");
  });
  it("persistencia: guardar y volver a leer", () => {
    const a = almacen();
    guardarTema("oscuro", a);
    expect(a.m.get(CLAVE_TEMA)).toBe("oscuro");
    expect(leerTema(a)).toBe("oscuro");
  });
  it("un almacenamiento que lanza error no rompe", () => {
    const roto = { getItem: () => { throw new Error("bloqueado"); }, setItem: () => { throw new Error("bloqueado"); } };
    expect(leerTema(roto)).toBe("auto");
    expect(() => guardarTema("claro", roto)).not.toThrow();
  });
  it("etiquetas en español", () => {
    expect([etiquetaTema("auto"), etiquetaTema("claro"), etiquetaTema("oscuro")]).toEqual(["Tema: automático", "Tema: claro", "Tema: oscuro"]);
  });
});
