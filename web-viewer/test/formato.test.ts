// Formato es-CL (v3 T-t4) con controles negativos. Solo valores sintéticos.
import { describe, expect, it } from "vitest";
import { conUnidad, formatoEsCL, parsearEsCL, SIN_DATO, textoCopia } from "../src/ui/formato";

describe("formatoEsCL", () => {
  it("489573.2143 → «489.573,214»", () => expect(formatoEsCL(489573.2143)).toBe("489.573,214"));
  it("cero conserva decimales: «0,000»", () => expect(formatoEsCL(0)).toBe("0,000"));
  it("agrupa desde 1.000 y no agrupa bajo 1.000", () => {
    expect(formatoEsCL(999.9994)).toBe("999,999");
    expect(formatoEsCL(1000)).toBe("1.000,000");
    expect(formatoEsCL(6300000.5, 1)).toBe("6.300.000,5");
  });
  it("sin decimales no deja coma", () => expect(formatoEsCL(12345.6, 0)).toBe("12.346"));
  it("negativos con el signo menos U+2212", () => {
    expect(formatoEsCL(-1.5, 2)).toBe("−1,50");
    expect(formatoEsCL(-1.5, 2)).not.toContain("-");
  });
  it("un negativo que redondea a cero no lleva signo", () => {
    expect(formatoEsCL(-0.0004)).toBe("0,000");
    expect(formatoEsCL(-0)).toBe("0,000");
  });
  it("null, undefined, NaN e infinitos → «sin dato»", () => {
    for (const v of [null, undefined, NaN, Infinity, -Infinity]) expect(formatoEsCL(v)).toBe(SIN_DATO);
  });
  it("conUnidad: «10,000 m»; ausente no deja unidad huérfana", () => {
    expect(conUnidad(10, "m")).toBe("10,000 m");
    expect(conUnidad(-1, "%", 2)).toBe("−1,00 %");
    expect(conUnidad(null, "m")).toBe(SIN_DATO);
  });
});

describe("parsearEsCL", () => {
  it("lee lo que escribe formatoEsCL, con «−» o «-»", () => {
    expect(parsearEsCL("489.573,214")).toBe(489573.214);
    expect(parsearEsCL("−1,50")).toBe(-1.5);
    expect(parsearEsCL("-1,50")).toBe(-1.5);
    expect(parsearEsCL("1234,5")).toBe(1234.5);
    expect(parsearEsCL("0,000")).toBe(0);
  });
  it("ida y vuelta en 1000 valores sintéticos: error ≤ 0,5·10^-d", () => {
    let s = 12345; // LCG determinista
    const alea = () => (s = (s * 1103515245 + 12345) % 2147483648) / 2147483648;
    for (let i = 0; i < 1000; i++) {
      const d = i % 4;
      const v = (alea() - 0.5) * 2 * 10 ** (1 + (i % 7));
      const t = formatoEsCL(v, d);
      const p = parsearEsCL(t);
      expect(p, t).not.toBeNull();
      expect(Math.abs(p! - v), `${v} → ${t}`).toBeLessThanOrEqual(0.5 * 10 ** -d + 1e-9);
    }
  });
  it("negativos del parser: «sin dato», vacío, punto decimal, miles mal agrupados y basura → null", () => {
    for (const t of ["sin dato", "", "  ", "1.5", "1,2,3", "12.34,5", "1.2345,6", "abc", "1e3", "--1", "1 000,5", "NaN"]) expect(parsearEsCL(t), t).toBeNull();
    expect(parsearEsCL(null)).toBeNull();
    expect(parsearEsCL(undefined)).toBeNull();
  });
  it("control: un número con punto decimal NO se acepta como es-CL (1.500 son mil quinientos)", () => expect(parsearEsCL("1.500")).toBe(1500));
});

describe("textoCopia", () => {
  it("punto decimal, sin miles, signo ASCII", () => {
    expect(textoCopia(489573.2143)).toBe("489573.214");
    expect(textoCopia(-1.5, 2)).toBe("-1.50");
  });
  it("no copia «-0.000» ni «sin dato»", () => {
    expect(textoCopia(-0.0004)).toBe("0.000");
    expect(textoCopia(null)).toBe("");
    expect(textoCopia(NaN)).toBe("");
  });
  it("lo copiado nunca contiene separador de miles ni coma", () => expect(textoCopia(6300000.123)).not.toMatch(/[,−]|\.\d{3}\./));
});
