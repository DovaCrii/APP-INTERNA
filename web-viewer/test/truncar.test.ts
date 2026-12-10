// Truncado al medio de IDs/SHA (v3 T-t5). Solo valores sintéticos.
import { describe, expect, it } from "vitest";
import { truncarMedio } from "../src/ui/truncar";

const SHA = "3f786850e387550fdab836ed7e6dc881de23001b"; // sintético (40 caracteres)

describe("truncarMedio", () => {
  it("un SHA de 40 caracteres queda 8…6", () => expect(truncarMedio(SHA)).toBe("3f786850…23001b"));
  it("el resultado tiene ini + 1 + fin caracteres y conserva extremos", () => {
    const t = truncarMedio(SHA);
    expect(Array.from(t)).toHaveLength(8 + 1 + 6);
    expect(t.startsWith(SHA.slice(0, 8))).toBe(true);
    expect(t.endsWith(SHA.slice(-6))).toBe(true);
  });
  it("un ID corto (≤ 15 caracteres) no se trunca", () => {
    expect(truncarMedio("FX-L1-S01")).toBe("FX-L1-S01");
    expect(truncarMedio("123456789012345")).toBe("123456789012345");
  });
  it("el borde: 16 caracteres sí se trunca", () => expect(truncarMedio("1234567890123456")).toBe("12345678…123456"));
  it("cuenta puntos de código: no parte un par sustituto", () => {
    const t = truncarMedio("😀".repeat(20));
    expect(Array.from(t)).toHaveLength(15);
    expect(t).not.toMatch(/[\ud800-\udbff](?![\udc00-\udfff])/);
  });
  it("parámetros propios; texto vacío", () => {
    expect(truncarMedio("abcdefghijkl", 2, 2)).toBe("ab…kl");
    expect(truncarMedio("")).toBe("");
  });
  it("negativo: truncar no inventa texto (cada carácter visible está en el original, en orden)", () => {
    const t = truncarMedio(SHA).split("…");
    expect(SHA.startsWith(t[0])).toBe(true);
    expect(SHA.endsWith(t[1])).toBe(true);
  });
});
