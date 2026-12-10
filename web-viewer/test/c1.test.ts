// Encargo 9 T6: validación estricta de la comparación C1 (manual, sin ajv en el build) cruzada con el esquema del contrato.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import Ajv2020 from "ajv/dist/2020";
import addFormats from "ajv-formats";
import { describe, expect, it } from "vitest";
import { categoriasPorElemento, conteos, elementosDe, ladoDeModelo, representa, validarComparacion, type ComparacionC1 } from "../src/comparar/c1";

const RAIZ = resolve(import.meta.dirname, "../../contracts");
const leer = (p: string) => JSON.parse(readFileSync(resolve(RAIZ, p), "utf-8"));
const ESP = leer("fixtures/linea_fx/c1_esperado_v1_v2.json");

const ajv = new Ajv2020({ strict: false, allErrors: true });
addFormats(ajv);
ajv.addSchema(leer("schemas/common-1.schema.json"));
const valida = ajv.compile(leer("schemas/comparison-1.schema.json"));

const SHA_A = "a".repeat(64);
const SHA_B = "b".repeat(64);

/** Comparación completa armada solo con datos del fixture esperado (sin depender de datos_locales). */
function construir(): ComparacionC1 {
  const fila = (id: string, clase: string, categoria: string, d: number | null, cambios: string[] = []) => ({ elemento_id: id, clase_elemento: clase, categoria, desplazamiento_mm: d, cambios_atributos: cambios });
  const resultados = [
    ...ESP.AGREGADO.map((r: any[]) => fila(r[0], r[1], "AGREGADO", r[2])),
    ...ESP.QUITADO.map((r: any[]) => fila(r[0], r[1], "QUITADO", r[2])),
    ...ESP.DESPLAZADO.map((r: any[]) => fila(r[0], r[1], "DESPLAZADO", r[2])),
    ...ESP.MODIFICADO.map((r: any[]) => fila(r[0], r[1], "MODIFICADO", r[2], r[3])),
    ...ESP.SIN_CAMBIO_ids.map((id: string) => fila(id, id.includes("-S0") || id.includes("-S1") ? "TRAMO" : id.includes("-SP") ? "SOPORTE" : "NODO", "SIN_CAMBIO", 0)),
  ];
  return {
    schema: "jej.comparison/1",
    tipo: "C1",
    entradas: { a: { etiqueta: "v1", route_sha256: SHA_A }, b: { etiqueta: "v2", route_sha256: SHA_B } },
    tolerancias: { c1_tol_pos_mm: { valor: 10, unidad: "mm", fuente: "FIXTURE" } },
    resultados,
    resumen: ESP.resumen,
    que_no_demuestra: ["C1 compara dos versiones de diseño entre sí; no dice nada sobre lo construido ni sobre la exactitud del levantamiento."],
    relojes: {
      diseno: { valor: "2026-12-09T00:00:00Z", procedencia: "FIXTURE", fuente: "fixture sintético" },
      captura: { valor: null, procedencia: "NO_APLICA", fuente: "" },
      planificacion: { valor: null, procedencia: "NO_APLICA", fuente: "" },
      ejecucion: { valor: null, procedencia: "NO_APLICA", fuente: "" },
    },
  } as ComparacionC1;
}
const clonar = <T,>(x: T): T => JSON.parse(JSON.stringify(x));

describe("validarComparacion", () => {
  it("acepta la comparación del fixture (y el esquema del contrato también)", () => {
    const c = construir();
    expect(valida(c), JSON.stringify(valida.errors)).toBe(true);
    const v = validarComparacion(c);
    expect(v.ok, v.ok ? "" : v.errores.join("; ")).toBe(true);
    expect(c.resultados).toHaveLength(27);
  });

  // Mutantes: cada uno debe ser rechazado ENTERO por el validador manual y por ajv (coinciden en el veredicto).
  const MUTANTES: Array<[string, (c: any) => void, RegExp]> = [
    ["sin «que_no_demuestra»", (c) => delete c.que_no_demuestra, /que_no_demuestra/],
    ["«que_no_demuestra» vacío", (c) => (c.que_no_demuestra = []), /que_no_demuestra/],
    ["«que_no_demuestra» con texto vacío", (c) => (c.que_no_demuestra = [""]), /que_no_demuestra/],
    ["tolerancia sin fuente", (c) => delete c.tolerancias.c1_tol_pos_mm.fuente, /fuente/],
    ["tolerancia con fuente vacía", (c) => (c.tolerancias.c1_tol_pos_mm.fuente = ""), /fuente/],
    ["tolerancia negativa", (c) => (c.tolerancias.c1_tol_pos_mm.valor = -1), /valor/],
    ["tolerancia en unidad distinta de mm", (c) => (c.tolerancias.c1_tol_pos_mm.unidad = "m"), /unidad/],
    ["sin tolerancias", (c) => delete c.tolerancias, /tolerancias/],
    ["categoría desconocida", (c) => (c.resultados[0].categoria = "MOVIDO"), /categoria/],
    ["propiedad extra en una fila", (c) => (c.resultados[0].extra = 1), /no permitida/],
    ["propiedad extra en la raíz", (c) => (c.extra = 1), /no permitida/],
    ["resumen que no coincide con las filas", (c) => (c.resumen.agregado = 5), /resumen/],
    ["sha de entrada inválido", (c) => (c.entradas.a.route_sha256 = "xyz"), /entradas/],
    ["sin relojes", (c) => delete c.relojes, /relojes/],
    ["schema equivocado", (c) => (c.schema = "jej.comparison/2"), /schema/],
    ["desplazamiento negativo", (c) => (c.resultados[0].desplazamiento_mm = -2), /desplazamiento/],
  ];
  for (const [nombre, mutar, patron] of MUTANTES) {
    it(`rechaza: ${nombre}`, () => {
      const c: any = clonar(construir());
      mutar(c);
      const v = validarComparacion(c);
      expect(v.ok).toBe(false);
      if (!v.ok) expect(v.errores.join(" | ")).toMatch(patron);
    });
  }

  it("veredicto del validador manual = veredicto de ajv en válido y en cada mutante (excepto los que el esquema no cubre, listados)", () => {
    // El validador manual es más estricto en coherencia resumen↔filas y en etiqueta vacía; el esquema JSON no puede expresarlo.
    const SOLO_MANUAL = new Set(["resumen que no coincide con las filas"]);
    for (const [nombre, mutar] of MUTANTES) {
      const c: any = clonar(construir());
      mutar(c);
      const manual = validarComparacion(c).ok;
      const esquema = valida(c);
      expect(manual, nombre).toBe(false);
      if (!SOLO_MANUAL.has(nombre)) expect(esquema, `ajv debería rechazar «${nombre}»`).toBe(false);
    }
  });

  it("no objetos y basura: rechazados sin lanzar excepción", () => {
    for (const x of [null, undefined, 3, "x", [], [1]]) expect(validarComparacion(x).ok).toBe(false);
  });
});

describe("vínculo con los elementos 3D", () => {
  const el = (jej_id: string, grupo: string | null = null, nodo?: string) => ({ jej_id, grupo, props: nodo ? { nodo } : {} });
  const elementos = [el("FX-L1-S04"), el("FX-L1-N05.CODO", null, "FX-L1-N05"), el("FX-L1-V1.CUERPO", "FX-L1-V1"), el("FX-L1-V1.ACTUADOR", "FX-L1-V1"), el("FX-L1-SP2"), el("FX-L1-SP1")];
  it("representa: por id, grupo, nodo o prefijo con punto", () => {
    expect(representa(elementos[0], "FX-L1-S04")).toBe(true);
    expect(representa(elementos[1], "FX-L1-N05")).toBe(true);
    expect(representa(elementos[2], "FX-L1-V1")).toBe(true);
    expect(representa(elementos[4], "FX-L1-S0")).toBe(false); // no basta un prefijo sin punto
  });
  it("elementosDe devuelve todas las piezas del grupo (válvula = cuerpo + actuador)", () => {
    expect(elementosDe("FX-L1-V1", elementos).sort()).toEqual(["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]);
  });
  it("categorías por elemento: v1 conoce a SP1 (quitado) y v2 a SP3 (agregado); gana la categoría más grave", () => {
    const m = categoriasPorElemento(construir(), elementos);
    expect(m.get("FX-L1-SP1")).toBe("QUITADO");
    expect(m.get("FX-L1-SP2")).toBe("SIN_CAMBIO");
    expect(m.get("FX-L1-S04")).toBe("DESPLAZADO");
    expect(m.get("FX-L1-N05.CODO")).toBe("DESPLAZADO");
    expect(m.get("FX-L1-V1.CUERPO")).toBe("MODIFICADO");
    expect(m.has("FX-L1-SP3")).toBe(false);
  });
  it("ladoDeModelo por route_sha256 del manifiesto; desconocido o nulo = null", () => {
    const c = construir();
    expect(ladoDeModelo(c, SHA_A)).toBe("A");
    expect(ladoDeModelo(c, SHA_B)).toBe("B");
    expect(ladoDeModelo(c, "c".repeat(64))).toBeNull();
    expect(ladoDeModelo(c, null)).toBeNull();
  });
  it("conteos: 1 agregado, 1 quitado, 3 desplazados, 1 modificado, 21 sin cambio", () => {
    expect(conteos(construir())).toEqual({ AGREGADO: 1, QUITADO: 1, DESPLAZADO: 3, MODIFICADO: 1, SIN_CAMBIO: 21 });
  });
});
