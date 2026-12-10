// Encargo 9 T2: árbol de estructura por jej_id (lógica pura).
import { describe, expect, it } from "vitest";
import { ancestrosDe, construirArbol, filasVisibles, filtrarArbol, hojasDe, type ElementoArbol } from "../src/estructura/arbol";

const CAPAS = [
  { k: "hdpe", label: "HDPE (FIXTURE)" },
  { k: "valvula", label: "Válvula (FIXTURE)" },
  { k: "actuador", label: "Actuador (FIXTURE)" },
  { k: "soporte", label: "Soporte (FIXTURE)" },
  { k: "terreno", label: "Terreno plano (FIXTURE)" },
];

/** Misma forma que el manifiesto FX-L1: 18 elementos; la válvula V1 es un grupo que cruza dos capas. */
function fx(): ElementoArbol[] {
  const e = (jej_id: string, capa: string, tipo: string, grupo: string | null = null): ElementoArbol => ({ jej_id, capa, tipo, grupo, desc: `${tipo} ${jej_id} [FIXTURE]` });
  return [
    e("FX-L1-N04.CODO", "hdpe", "CODO"),
    e("FX-L1-N06.CODO", "hdpe", "CODO"),
    ...Array.from({ length: 11 }, (_, i) => e(`FX-L1-S${String(i + 1).padStart(2, "0")}`, "hdpe", "TUBO")),
    e("FX-L1-SP1", "soporte", "SOPORTE"),
    e("FX-L1-SP2", "soporte", "SOPORTE"),
    e("FX-L1-TERRENO", "terreno", "TERRENO"),
    e("FX-L1-V1.ACTUADOR", "actuador", "VALVULA_ACTUADOR", "FX-L1-V1"),
    e("FX-L1-V1.CUERPO", "valvula", "VALVULA_CUERPO", "FX-L1-V1"),
  ];
}

const datos = (els: ElementoArbol[]) => new Map(els.map((x) => [x.jej_id, x]));

describe("construirArbol", () => {
  it("capa → grupo → elemento con 18 hojas y el orden de las capas de la escena", () => {
    const r = construirArbol(fx(), CAPAS);
    expect(r.ok).toBe(true);
    if (!r.ok) return;
    expect(r.hojas).toBe(18);
    expect(hojasDe(r.raiz)).toHaveLength(18);
    expect(r.raiz.map((n) => n.id)).toEqual(["capa:hdpe", "capa:valvula", "capa:actuador", "capa:soporte", "capa:terreno"]);
    expect(r.raiz.map((n) => n.hojas)).toEqual([13, 1, 1, 2, 1]);
    const valvula = r.raiz[1];
    expect(valvula.hijos).toHaveLength(1);
    expect(valvula.hijos[0].tipo).toBe("grupo");
    expect(valvula.hijos[0].etiqueta).toBe("FX-L1-V1");
    expect(valvula.hijos[0].hijos.map((h) => h.jej_id)).toEqual(["FX-L1-V1.CUERPO"]);
    // la hoja del terreno cuelga directo de su capa (sin grupo)
    expect(r.raiz[4].hijos[0].tipo).toBe("elemento");
  });

  it("jej_id duplicado = error con la lista de ids y ningún árbol parcial", () => {
    const els = fx();
    els.push({ ...els[3] }); // S02 repetido
    els.push({ ...els[0] }); // CODO repetido
    const r = construirArbol(els, CAPAS);
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.duplicados).toEqual(["FX-L1-N04.CODO", "FX-L1-S02"]);
    expect(r.error).toContain("jej_id duplicado");
    expect("raiz" in r).toBe(false);
  });

  it("una capa que no está en la configuración igual aparece (con su clave como etiqueta)", () => {
    const r = construirArbol([{ jej_id: "A-1", capa: "rara", grupo: null, tipo: "T" }], CAPAS);
    expect(r.ok && r.raiz[0].etiqueta).toBe("rara");
  });
});

describe("filtrarArbol", () => {
  const els = fx();
  const r = construirArbol(els, CAPAS);
  const raiz = r.ok ? r.raiz : [];
  it("«zzz» no deja ninguna fila", () => {
    const f = filtrarArbol(raiz, "zzz", datos(els));
    expect(f).toEqual([]);
    expect(filasVisibles(f, new Set(), true)).toHaveLength(0);
  });
  it("«S0» deja los tubos S01..S09 y solo su capa", () => {
    const f = filtrarArbol(raiz, "S0", datos(els));
    expect(hojasDe(f)).toEqual(["FX-L1-S01", "FX-L1-S02", "FX-L1-S03", "FX-L1-S04", "FX-L1-S05", "FX-L1-S06", "FX-L1-S07", "FX-L1-S08", "FX-L1-S09"]);
    expect(f).toHaveLength(1);
  });
  it("no distingue mayúsculas ni tildes y busca en tipo y en etiqueta de capa", () => {
    expect(hojasDe(filtrarArbol(raiz, "codo", datos(els)))).toHaveLength(2);
    // «valvula» coincide con la etiqueta de la capa «Válvula» (CUERPO) y con el tipo VALVULA_ACTUADOR
    expect(hojasDe(filtrarArbol(raiz, "VÁLVULA", datos(els))).sort()).toEqual(["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]);
    expect(hojasDe(filtrarArbol(raiz, "valvula", datos(els))).sort()).toEqual(["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]);
    // «cuerpo» solo coincide con el tipo VALVULA_CUERPO
    expect(hojasDe(filtrarArbol(raiz, "cuerpo", datos(els)))).toEqual(["FX-L1-V1.CUERPO"]);
  });
  it("coincidir con un grupo conserva sus hojas; texto vacío = árbol completo", () => {
    expect(hojasDe(filtrarArbol(raiz, "FX-L1-V1", datos(els))).sort()).toEqual(["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]);
    expect(hojasDe(filtrarArbol(raiz, "   ", datos(els)))).toHaveLength(18);
  });
});

describe("filasVisibles y ancestrosDe", () => {
  const r = construirArbol(fx(), CAPAS);
  const raiz = r.ok ? r.raiz : [];
  it("expandido: 5 capas + 2 grupos + 18 hojas = 25 filas; colapsar una capa oculta sus hijos", () => {
    expect(filasVisibles(raiz, new Set())).toHaveLength(25);
    expect(filasVisibles(raiz, new Set(["capa:hdpe"]))).toHaveLength(25 - 13);
  });
  it("niveles 1, 2 y 3 y expansión forzada ignora lo colapsado", () => {
    const filas = filasVisibles(raiz, new Set(["capa:valvula"]), true);
    expect(filas).toHaveLength(25);
    expect(Math.max(...filas.map((f) => f.nivel))).toBe(3);
  });
  it("ancestros de una hoja agrupada: su capa y su grupo", () => {
    expect(ancestrosDe(raiz, "FX-L1-V1.CUERPO")).toEqual(["capa:valvula", "grupo:valvula:FX-L1-V1"]);
    expect(ancestrosDe(raiz, "no-existe")).toEqual([]);
  });
});
