import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import Ajv2020 from "ajv/dist/2020";
import addFormats from "ajv-formats";
import { describe, expect, it } from "vitest";
import { Boceto, calcularTramos, redondear } from "../src/sketch/boceto";
import { cercanoRayoSegmento } from "../src/sketch/snap";
import * as THREE from "three";

const SCHEMAS = resolve(__dirname, "../../contracts/schemas");
const leer = (n: string) => JSON.parse(readFileSync(resolve(SCHEMAS, n), "utf-8"));

function validador() {
  const ajv = new Ajv2020({ strict: false, allErrors: true });
  addFormats(ajv);
  ajv.addSchema(leer("common-1.schema.json"));
  return ajv.compile(leer("sketch-1.schema.json"));
}

class AlmacenFalso {
  d: Record<string, string> = {};
  getItem(k: string) {
    return this.d[k] ?? null;
  }
  setItem(k: string, v: string) {
    this.d[k] = v;
  }
}

const CTX = {
  linea: "FX-L1",
  modelo: "fx-l1-v1",
  camara: { pos: [1, 2, 3] as [number, number, number], mira: [1, 2, 0] as [number, number, number] },
  georeference_id: "FX-GEO-1",
  estado_georreferencia: "PENDIENTE" as const,
  modelo_version: 1,
  fecha: "2026-12-09T13:46:38.841Z",
};

describe("tramos del boceto (misma fórmula que server/jej_kernel/ruta.py)", () => {
  it("L, horizontal, ΔZ y pendiente redondeados a 0,001", () => {
    const t = calcularTramos([[300000, 6000000, 100], [300010, 6000000, 99.9], [300010, 6000010, 99.9]]);
    expect(t[0]).toEqual({ L_m: 10.0, horiz_m: 10.0, dZ_m: -0.1, pend_pct: -1 });
    expect(t[1].pend_pct).toBe(0);
    expect(t[1].L_m).toBe(10);
  });
  it("tramo vertical: pendiente null", () => {
    expect(calcularTramos([[1, 1, 1], [1, 1, 5]])[0].pend_pct).toBeNull();
  });
  it("redondeo y -0", () => {
    expect(redondear(-0.0004)).toBe(0);
    expect(redondear(1.00049)).toBe(1);
  });
});

describe("estado del boceto: Backspace, Enter y Esc (README §2.7)", () => {
  it("Enter con ≥2 puntos confirma y numera", () => {
    const b = new Boceto("k", new AlmacenFalso());
    b.agregarPunto([0, 0, 0], "A", "vértice");
    b.agregarPunto([10, 0, -0.1], "", "plano de trabajo");
    expect(b.cerrar()).toBe(true);
    expect(b.elementos).toHaveLength(1);
    expect(b.elementos[0].id).toBe(1);
    expect(b.activo).toBeNull();
    b.agregarPunto([0, 0, 0], "", "cara");
    b.agregarPunto([1, 0, 0], "", "cara");
    b.cerrar();
    expect(b.elementos.map((e) => e.id)).toEqual([1, 2]);
  });
  it("Enter con 1 punto no confirma", () => {
    const b = new Boceto("k", new AlmacenFalso());
    b.agregarPunto([0, 0, 0], "", "cara");
    expect(b.cerrar()).toBe(false);
    expect(b.mensaje).toContain("2 puntos");
    expect(b.elementos).toHaveLength(0);
  });
  it("Backspace deshace el último punto y descarta al quedar vacío", () => {
    const b = new Boceto("k", new AlmacenFalso());
    b.agregarPunto([0, 0, 0], "", "cara");
    b.agregarPunto([1, 0, 0], "", "cara");
    b.retroceder();
    expect(b.activo!.puntos).toHaveLength(1);
    b.retroceder();
    expect(b.activo).toBeNull();
  });
  it("Esc descarta la ruta en construcción", () => {
    const b = new Boceto("k", new AlmacenFalso());
    b.agregarPunto([0, 0, 0], "", "cara");
    b.cancelar();
    expect(b.activo).toBeNull();
    expect(b.elementos).toHaveLength(0);
  });
  it("persistencia por línea y borrado", () => {
    const alm = new AlmacenFalso();
    const b = new Boceto("jej.boceto.FX-L1", alm);
    b.agregarNota([1, 2, 3], "ojo con la válvula", "FX-L1-V1.CUERPO");
    const b2 = new Boceto("jej.boceto.FX-L1", alm);
    expect(b2.elementos).toHaveLength(1);
    expect(b2.elementos[0].texto).toBe("ojo con la válvula");
    b2.borrar(1);
    expect(new Boceto("jej.boceto.FX-L1", alm).elementos).toHaveLength(0);
    expect(new Boceto("otra", alm).elementos).toHaveLength(0);
  });
  it("almacenamiento ausente no rompe", () => {
    const b = new Boceto("k", null);
    b.agregarNota([1, 2, 3], "x", "");
    expect(b.elementos).toHaveLength(1);
  });
});

describe("exportación sketch/1", () => {
  const validar = validador();
  it("ruta y nota validan contra el esquema y conservan longitudes paralelas", () => {
    const b = new Boceto("k", new AlmacenFalso());
    b.agregarPunto([300000, 6000000, 100], "FX-L1-S01", "vértice", 110);
    b.agregarPunto([300010, 6000000, 99.9], "", "plano de trabajo", 110);
    b.cerrar();
    b.agregarNota([300005, 6000000, 100], "nota", "");
    const j: any = b.exportar(CTX);
    expect(validar(j), JSON.stringify(validar.errors)).toBe(true);
    const r = j.elementos[0];
    expect(r.piezas).toHaveLength(r.puntos.length);
    expect(r.snap).toHaveLength(r.puntos.length);
    expect(r.diametro_mm).toBe(110);
    expect(j.coordenadas).toBe("UTM [E, N, EL] en m");
    expect(j._jej.piezas_jej_id).toEqual(["FX-L1-S01"]);
  });
  it("sin _jej.modelo_version no valida", () => {
    const j: any = new Boceto("k", new AlmacenFalso()).exportar(CTX);
    delete j._jej.modelo_version;
    expect(validar(j)).toBe(false);
  });
});

describe("snap: punto del segmento más cercano al rayo", () => {
  const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
  it("proyecta sobre el segmento y recorta a los extremos", () => {
    const o = V(5, -10, 3);
    const d = V(0, 1, 0);
    const p = cercanoRayoSegmento(o, d, V(0, 0, 0), V(10, 0, 0));
    expect(p.x).toBeCloseTo(5, 12);
    expect(p.z).toBeCloseTo(0, 12);
    const q = cercanoRayoSegmento(V(50, -10, 3), d, V(0, 0, 0), V(10, 0, 0));
    expect(q.x).toBeCloseTo(10, 12);
  });
});
