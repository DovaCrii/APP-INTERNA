// Notas (ADR 0057): cálculo puro de posiciones. Valores FIXTURE.
import { describe, expect, it } from "vitest";
import { aLocalM, aMundoMm, camara, condiciones, numeroDeGlobalId, parDeMedida, trasladar, ubicar, type NotaAnclada } from "../src/visor-datos/notas-geo";

const CENTRO_MM = [16_000.5, 16_000.25, 1_500] as const;
const VIEJO = [500_000, 6_300_000, 500] as const;
const NUEVO = [499_990, 6_300_005, 500] as const;
const P: [number, number, number] = [8.123456789, 8.25, 6.5];

describe("conversiones", () => {
  it("cámara y punto van y vuelven sin redondear", () => {
    const vuelta = aLocalM(aMundoMm(P, CENTRO_MM), CENTRO_MM);
    vuelta.forEach((v, i) => expect(v).toBeCloseTo(P[i], 9));
    expect(aMundoMm([0, 0, 0], CENTRO_MM)).toEqual([-16_000.5, -16_000.25, -1_500]);
  });

  it("traslada por la diferencia de orígenes: el punto del mundo no se mueve", () => {
    const q = trasladar(P, VIEJO, NUEVO);
    for (let i = 0; i < 3; i++) expect(NUEVO[i] + q[i]).toBeCloseTo(VIEJO[i] + P[i], 6);
    // control negativo: sin traslación o con el signo invertido no coincide
    expect(q).not.toEqual(P);
    expect(trasladar(P, NUEVO, VIEJO)).not.toEqual(q);
  });
});

const nota = (extra: Partial<NotaAnclada> = {}): NotaAnclada => ({
  version: 1,
  ancla: { tipo: "PUNTO", punto_local_m: P },
  origen_local_m: VIEJO,
  mismo_sistema: true,
  ...extra,
});
const V2 = { version: 2, origen_local_m: NUEVO };

describe("ubicación al abrir otra versión", () => {
  it("en su versión queda donde se marcó", () => {
    expect(ubicar(nota(), { version: 1, origen_local_m: VIEJO }, null)).toEqual({ tipo: "actual", puntos: [P], numero: null });
  });

  it("un punto o una medida anterior se traslada solo con el mismo sistema declarado", () => {
    const u = ubicar(nota(), V2, null);
    expect(u).toEqual({ tipo: "anterior", puntos: [trasladar(P, VIEJO, NUEVO)] });
    expect(ubicar(nota({ mismo_sistema: false }), V2, null)).toEqual({ tipo: "sin_ubicar" });
    const medida = nota({ ancla: { tipo: "MEDIDA", puntos_local_m: [P, [0, 0, 0]], avisos: [] } });
    expect((ubicar(medida, V2, null) as { puntos: unknown[] }).puntos).toHaveLength(2);
  });

  const elemento = nota({ ancla: { tipo: "ELEMENTO", elementos: [{ global_id: "G1", clase_ifc: "IfcWall", nombre: null }] } });
  it("un elemento se busca por GlobalId único; el número no sirve de ancla", () => {
    expect(ubicar(elemento, V2, [{ numero: 7, global_id: "G1" }])).toEqual({ tipo: "encontrado", numero: 7 });
    expect(ubicar(elemento, V2, [{ numero: 0, global_id: "G2" }])).toEqual({ tipo: "sin_ubicar" });
    expect(ubicar(elemento, V2, [{ numero: 0, global_id: "G1" }, { numero: 1, global_id: "G1" }])).toEqual({ tipo: "sin_ubicar" });
    expect(ubicar(elemento, V2, null)).toEqual({ tipo: "sin_ubicar" });
    expect(numeroDeGlobalId([{ numero: 3, global_id: null }], "G1")).toBeNull();
  });

  it("la cámara de otra versión solo se aplica con el mismo sistema", () => {
    const vista = { posicion_local_m: P, mira_local_m: [0, 0, 0] as [number, number, number], paralela: true };
    const c = camara({ ...nota(), vista }, V2)!;
    expect(c.posicion).toEqual(trasladar(P, VIEJO, NUEVO));
    expect(camara({ ...nota({ mismo_sistema: false }), vista }, V2)).toBeNull();
    expect(camara({ ...nota(), vista }, { version: 1, origen_local_m: VIEJO })!.posicion).toEqual(P);
  });
});

describe("condiciones de una medida", () => {
  it("se guardan las de cada toma, aunque después ya no rijan", () => {
    const primera = condiciones({ cargando: true, detalleReducido: false, triangulada: false });
    const segunda = condiciones({ cargando: false, detalleReducido: true, triangulada: false });
    const par = parDeMedida({ local: P, avisos: primera }, { local: [1, 2, 3], avisos: segunda });
    expect(par.puntos).toEqual([P, [1, 2, 3]]);
    expect(par.avisos).toEqual(["CARGA_INCOMPLETA", "DETALLE_REDUCIDO"]);
    expect(parDeMedida({ local: P, avisos: [] }, { local: P, avisos: [] }).avisos).toEqual([]);
    expect(condiciones({ cargando: false, detalleReducido: false, triangulada: true })).toEqual(["SUPERFICIE_TRIANGULADA"]);
  });
});
