// Encargo 9 T5: rótulos y formato técnico de la medición múltiple (lógica pura; medir() no se toca).
import { describe, expect, it } from "vitest";
import { medir } from "../src/medir/medicion";
import { formatoTecnico, rotuloCorto, rotuloMedicion } from "../src/medir/multiple";

// Oráculo a mano: A=(300000,6000000,100) → B=(300008,6000006,99.5): dE=8, dN=6, Lh=10, dZ=-0.5, L3D=sqrt(100.25), pend=-5 %.
const A: [number, number, number] = [300000, 6000000, 100];
const B: [number, number, number] = [300008, 6000006, 99.5];

describe("medicion múltiple", () => {
  it("rótulos M1..Mn desde el índice", () => {
    expect([0, 1, 9].map(rotuloMedicion)).toEqual(["M1", "M2", "M10"]);
  });
  it("rótulo corto con 3 decimales", () => {
    expect(rotuloCorto(1, medir(A, B))).toBe("M2 · 10.012 m");
  });
  it("formato técnico exacto de una medición", () => {
    expect(formatoTecnico([medir(A, B)])).toBe(
      [
        "Mediciones (1) · E/N/EL en m, ejes proyectados",
        "M1: L3D=10.012 m; Lh=10.000 m; dE=8.000 m; dN=6.000 m; dZ=-0.500 m; pend=-5.00 %",
        "    A=(E 300000.000, N 6000000.000, EL 100.000) m; B=(E 300008.000, N 6000006.000, EL 99.500) m",
      ].join("\n"),
    );
  });
  it("varias mediciones: una línea M<i> por medición y el conteo en la cabecera", () => {
    const t = formatoTecnico([medir(A, B), medir(B, A), medir(A, A)]);
    expect(t.split("\n")[0]).toBe("Mediciones (3) · E/N/EL en m, ejes proyectados");
    expect(t.match(/^M\d+:/gm)).toEqual(["M1:", "M2:", "M3:"]);
    expect(t).toContain("M2: L3D=10.012 m; Lh=10.000 m; dE=-8.000 m; dN=-6.000 m; dZ=0.500 m; pend=5.00 %");
  });
  it("tramo vertical: pendiente sin dato («—»), no NaN ni Infinity", () => {
    const t = formatoTecnico([medir(A, [A[0], A[1], A[2] + 1])]);
    expect(t).toContain("pend=—");
    expect(t).not.toMatch(/NaN|Infinity/);
  });
  it("lista vacía: solo la cabecera con 0", () => {
    expect(formatoTecnico([])).toBe("Mediciones (0) · E/N/EL en m, ejes proyectados");
  });
  it("medir() sigue dando los valores de siempre (regresión de la función no modificada)", () => {
    const m = medir(A, B);
    expect([m.L3d_m, m.Lh_m, m.dE_m, m.dN_m, m.dZ_m, m.pend_pct]).toEqual([Math.sqrt(100.25), 10, 8, 6, -0.5, -5]);
  });
});
