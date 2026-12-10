// Encargo 9 T8: línea de versiones con el reloj de diseño y su procedencia, o «sin dato». Nunca una fecha inventada.
import { describe, expect, it } from "vitest";
import { itemVersion } from "../src/ui/versiones";

const DISENO = { valor: "2026-12-09T00:00:00Z", procedencia: "FIXTURE", fuente: "fixture sintético" };

describe("itemVersion", () => {
  it("v1 con reloj de diseño FIXTURE: fecha y procedencia declaradas", () => {
    const i = itemVersion(1, { version: 1, titulo: "FX-L1 v1", relojes: { diseno: DISENO } });
    expect(i).toMatchObject({ version: 1, fecha: "2026-12-09", procedencia: "FIXTURE", copiaDe: null });
    expect(i.texto).toBe("v1 · diseño 2026-12-09 · FIXTURE");
  });
  it("v3 es copia FIXTURE de v1: lo dice en el texto y guarda de cuál", () => {
    const i = itemVersion(3, { version: 3, titulo: "FX-L1 v3 (copia FIXTURE de v1 para probar el caché)", relojes: { diseno: DISENO } });
    expect(i.copiaDe).toBe(1);
    expect(i.texto).toBe("v3 · copia FIXTURE de v1 · diseño 2026-12-09 · FIXTURE");
  });
  const SIN_DATO: Array<[string, Parameters<typeof itemVersion>[1]]> = [
    ["config nula", null],
    ["sin relojes", { version: 1 }],
    ["reloj sin valor", { version: 1, relojes: { diseno: { valor: null, procedencia: "NO_APLICA", fuente: "" } } }],
    ["valor no ISO", { version: 1, relojes: { diseno: { valor: "ayer", procedencia: "DECLARADA" } } }],
    ["fecha sin hora/zona", { version: 1, relojes: { diseno: { valor: "2026-12-09", procedencia: "DECLARADA" } } }],
    ["valor numérico", { version: 1, relojes: { diseno: { valor: 20261209 as unknown as string, procedencia: "DECLARADA" } } }],
  ];
  for (const [nombre, cfg] of SIN_DATO) {
    it(`${nombre}: «sin dato», jamás una fecha inventada`, () => {
      const i = itemVersion(2, cfg);
      expect(i.fecha).toBe("sin dato");
      expect(i.procedencia).toBe("sin dato");
      expect(i.texto).toBe("v2 · fecha de diseño: sin dato");
      expect(i.texto).not.toMatch(/\d{4}-\d{2}-\d{2}/);
    });
  }
  it("fecha válida pero sin procedencia declarada: la fecha se muestra y la procedencia es «sin dato»", () => {
    const i = itemVersion(1, { version: 1, relojes: { diseno: { valor: DISENO.valor } } });
    expect(i.fecha).toBe("2026-12-09");
    expect(i.procedencia).toBe("sin dato");
  });
  it("NO_APLICA con valor se trata como sin procedencia", () => {
    expect(itemVersion(1, { version: 1, relojes: { diseno: { valor: DISENO.valor, procedencia: "NO_APLICA" } } }).procedencia).toBe("sin dato");
  });
});
