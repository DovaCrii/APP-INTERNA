import { describe, expect, it } from "vitest";
import { aplicarDensidad, CLAVE_DENSIDAD, etiquetaDensidad, leerDensidad, normalizarDensidad, siguienteDensidad } from "../src/ui/densidad";

describe("densidad", () => {
  it("valor desconocido o ausente → compacta; solo «comoda» es cómoda", () => {
    for (const v of [null, undefined, "", "x", "COMODA", 3]) expect(normalizarDensidad(v)).toBe("compacta");
    expect(normalizarDensidad("comoda")).toBe("comoda");
  });
  it("alterna y etiqueta con tilde", () => {
    expect(siguienteDensidad("compacta")).toBe("comoda");
    expect(siguienteDensidad("comoda")).toBe("compacta");
    expect(etiquetaDensidad("comoda")).toBe("Densidad: cómoda");
  });
  it("aplicar: «comoda» fija data-densidad y «compacta» lo quita", () => {
    const raiz: { dataset: Record<string, string | undefined> } = { dataset: {} };
    aplicarDensidad("comoda", raiz);
    expect(raiz.dataset.densidad).toBe("comoda");
    aplicarDensidad("compacta", raiz);
    expect(raiz.dataset.densidad).toBeUndefined();
  });
  it("leer: almacenamiento que lanza o con basura → compacta", () => {
    expect(leerDensidad({ getItem: () => "comoda" })).toBe("comoda");
    expect(leerDensidad({ getItem: () => "otra" })).toBe("compacta");
    expect(leerDensidad({ getItem: () => { throw new Error("denegado"); } })).toBe("compacta");
    expect(leerDensidad(null)).toBe("compacta");
    expect(CLAVE_DENSIDAD).toBe("jej.densidad");
  });
});
