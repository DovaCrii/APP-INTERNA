import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import Ajv2020 from "ajv/dist/2020";
import addFormats from "ajv-formats";
import { describe, expect, it } from "vitest";
import {
  ayudaEntrada,
  cargarPaquete,
  conIdsEnteros,
  contextoGeo,
  elegirMarco,
  faltaArroba,
  fechaChile,
  filasCajetin,
  filasPermisos,
  itemsSelector,
  lineasVinculo,
  marcoDeVista,
  mensajeBajada,
  mensajeCarga,
  modoCoordenadas,
  PAQUETE_SIN_MARCOS,
  sistemaDe,
  textoBarraCoord,
  textoMarco,
  type MarcoDoc,
  type Paquete,
  type VinculoDoc,
} from "../src/app/marcos";
import { ESTADOS } from "../src/app/permisos";
import { AYUDA_ENTRADA, parsearEntrada } from "../src/sketch/entrada-numerica";
import { MarcoEscena } from "../src/geo-core/marco-escena";
import { medir } from "../src/medir/medicion";
import { formatoTecnico } from "../src/medir/multiple";
import { Boceto } from "../src/sketch/boceto";
import declarado from "../../contracts/fixtures/georref/marco_epsg_declarado_fx.json";
import validado from "../../contracts/fixtures/georref/marco_epsg_validado_fx.json";
import local from "../../contracts/fixtures/georref/marco_local_fx.json";
import pendiente from "../../contracts/fixtures/georref/marco_pendiente_fx.json";
import singeo from "../../contracts/fixtures/georref/marco_sin_georref_fx.json";
import vinculado from "../../contracts/fixtures/georref/marco_vinculado_fx.json";
import vinculo from "../../contracts/fixtures/georref/vinculo_fx.json";
import oraculo from "./datos/vinculo_kernel.json";

const M = [pendiente, singeo, local, vinculado, declarado, validado] as unknown as MarcoDoc[];
const V = [vinculo as unknown as VinculoDoc];
const paquete = (marcos: MarcoDoc[] = M, vinculos: VinculoDoc[] = V): Paquete => ({ declara: true, marcos, vinculos, errores: [] });
const geoDe = (id?: string) => ({ marco_levantamiento_id: id, crs_horizontal: { epsg: null }, crs_vertical: { descripcion: "PENDIENTE" } });
const de = (id: string) => contextoGeo(geoDe(id), paquete());
const MODELO = oraculo.casos[0].marco;

const respuesta = (status: number, cuerpo?: unknown) => ({ ok: status < 300, status, json: async () => cuerpo });
const servidor = (archivos: Record<string, unknown>, estados: Record<string, number> = {}) => async (url: string) => {
  const k = url.replace("/datos/", "");
  return estados[k] ? respuesta(estados[k]) : k in archivos ? respuesta(200, archivos[k]) : respuesta(404);
};

describe("carga del paquete", () => {
  it("404 de paquete.json: sin marcos y sin error", async () => {
    expect(await cargarPaquete("/datos", servidor({}))).toEqual(PAQUETE_SIN_MARCOS);
  });

  it("paquete sin la clave marcos: sin marcos", async () => {
    expect(await cargarPaquete("/datos", servidor({ "paquete.json": {} }))).toEqual(PAQUETE_SIN_MARCOS);
  });

  it("lee marcos y vínculos", async () => {
    const r = await cargarPaquete("/datos", servidor({ "paquete.json": { marcos: ["m.json"], vinculos: ["v.json"] }, "m.json": validado, "v.json": vinculo }));
    expect([r.declara, r.marcos.length, r.vinculos.length, r.errores]).toEqual([true, 1, 1, []]);
  });

  it("otra falla o un documento sin forma dejan «Sin declarar» con mensaje", async () => {
    const casos = [
      servidor({}, { "paquete.json": 500 }),
      servidor({ "paquete.json": [] }),
      async () => Promise.reject(new Error("red")),
      servidor({ "paquete.json": { marcos: ["m.json"] }, "m.json": { id: "x" } }),
      servidor({ "paquete.json": { marcos: ["falta.json"] } }),
    ];
    for (const b of casos) {
      const p = await cargarPaquete("/datos", b);
      expect(p.errores).toHaveLength(1);
      expect(contextoGeo(geoDe("FX-MARCO-6"), p).estado).toBe("PENDIENTE_DECLARAR");
    }
  });
});

describe("forma del vínculo (frame-link/1)", () => {
  const cargar = (v: unknown) => cargarPaquete("/datos", servidor({ "paquete.json": { marcos: ["o.json", "d.json"], vinculos: ["v.json"] }, "o.json": vinculado, "d.json": declarado, "v.json": v }));
  const { delta_h_m: _, ...sinDelta } = vinculo.parametros;

  it("acepta vinculo_fx y máximos de comprobación null", async () => {
    for (const v of [vinculo, { ...vinculo, maximos: { ...vinculo.maximos, comprobacion_2d_mm: null, comprobacion_h_mm: null } }]) {
      const p = await cargar(v);
      expect([p.vinculos.length, p.errores]).toEqual([1, []]);
      expect(contextoGeo(geoDe("FX-MARCO-4"), p).estado).toBe("VINCULADO");
    }
  });

  it.each([
    ["parámetro ausente", { parametros: sinDelta }],
    ["parámetro como texto", { parametros: { ...vinculo.parametros, rotacion_deg: "0.5" } }],
    ["escala 1000", { parametros: { ...vinculo.parametros, factor_escala: 1000 } }],
    ["puntos [null]", { puntos: [null] }],
    ["RMS ausente", { rms: {} }],
    ["máximo de comprobación como texto", { maximos: { ...vinculo.maximos, comprobacion_2d_mm: "1" } }],
    ["uso de punto inválido", { puntos: [{ uso: "OTRO" }] }],
    ["escala 0,9 (borde excluido)", { parametros: { ...vinculo.parametros, factor_escala: 0.9 } }],
    ["escala 1,1 (borde excluido)", { parametros: { ...vinculo.parametros, factor_escala: 1.1 } }],
  ])("negativo: %s deja 0 vínculos, un error de carga y «Sin declarar»", async (_n, cambio) => {
    const p = await cargar({ ...vinculo, ...cambio });
    expect([p.vinculos.length, p.errores.length]).toEqual([0, 1]);
    expect(contextoGeo(geoDe("FX-MARCO-4"), p).estado).toBe("PENDIENTE_DECLARAR");
  });
});

describe("elección del marco y estado", () => {
  it("usa marco_levantamiento_id; sin él no supone ninguno y avisa (U2 = A); desconocido es error", () => {
    expect(elegirMarco(geoDe("FX-MARCO-6"), M)).toEqual({ id: "FX-MARCO-6", aviso: null, error: null });
    expect(elegirMarco(geoDe(), M)).toEqual({ id: null, aviso: "El paquete no dice qué marco usa esta versión: se muestra «Sin declarar».", error: null });
    const sinDecir = contextoGeo(geoDe(), paquete([M[5]]));
    expect([sinDecir.estado, sinDecir.marco, sinDecir.avisos.length]).toEqual(["PENDIENTE_DECLARAR", null, 1]);
    expect(elegirMarco(geoDe("NO-EXISTE"), M).id).toBeNull();
    expect(contextoGeo(geoDe("NO-EXISTE"), paquete()).errores).toHaveLength(1);
  });

  it("muestra el estado de cada marco; sin marcos es PENDIENTE_DECLARAR (D-G4)", () => {
    expect(M.map((m) => de(m.id).estado)).toEqual([...ESTADOS]);
    expect(contextoGeo(geoDe("FX-MARCO-6"), PAQUETE_SIN_MARCOS).estado).toBe("PENDIENTE_DECLARAR");
  });

  it("VINCULADO sin vínculo confirmado o sin destino cae a PENDIENTE_DECLARAR con error", () => {
    for (const p of [paquete(M, []), paquete(M, [{ ...V[0], estado: "BORRADOR" }]), paquete(M.filter((m) => m.id !== "FX-MARCO-5"))]) {
      const c = contextoGeo(geoDe("FX-MARCO-4"), p);
      expect([c.estado, c.errores.length]).toEqual(["PENDIENTE_DECLARAR", 1]);
    }
  });
});

describe("coordenadas que se muestran", () => {
  it("sin permiso: locales; el origen del marco queda en 0,000", () => {
    const modelo = new MarcoEscena({ e0_m: 300000, n0_m: 6000000, h0_m: 100, rotacion_deg: 0, factor_escala: 1 }, [0, 0, 0]);
    for (const id of ["FX-MARCO-1", "FX-MARCO-2", "FX-MARCO-3"]) {
      const vista = new MarcoEscena(marcoDeVista(de(id), modelo.marco)!, modelo.centroMm);
      const u = vista.worldAProyectado(modelo.proyectadoAWorld([300000, 6000000, 100]));
      expect(textoBarraCoord(modoCoordenadas(de(id).estado), u)).toBe("Local · x 0,000 · y 0,000 · z 0,000 m");
    }
  });

  it("VINCULADO compone el marco como el kernel", () => {
    const r = marcoDeVista(de("FX-MARCO-4"), MODELO)!;
    for (const k of Object.keys(oraculo.casos[0].compuesto) as (keyof typeof r)[]) expect(r[k]).toBeCloseTo(oraculo.casos[0].compuesto[k], 9);
    expect(textoBarraCoord("sin-validar", [1, 2, 3])).toBe("E 1,000 · N 2,000 · EL 3,000 m (sin validar)");
  });

  it("con el marco del modelo rotado y escalado (casos[1]): vínculo como el kernel y local sin giro ni escala", () => {
    const c = oraculo.casos[1];
    const r = marcoDeVista(de("FX-MARCO-4"), c.marco)!;
    for (const k of Object.keys(c.compuesto) as (keyof typeof r)[]) expect(Math.abs(r[k] - c.compuesto[k])).toBeLessThanOrEqual(1e-9);
    const modelo = new MarcoEscena(c.marco, [0, 0, 0]);
    const vista = new MarcoEscena(marcoDeVista(de("FX-MARCO-1"), c.marco)!, modelo.centroMm);
    const u = vista.worldAProyectado(modelo.proyectadoAWorld(modelo.worldAProyectado([3000, 4000, 5000]))); // world en mm; local en m
    [3, 4, 5].forEach((v, i) => expect(Math.abs(u[i] - v)).toBeLessThanOrEqual(1e-9));
  });

  it("EPSG declarado y validado usan el marco del modelo, sin recalcular", () => {
    expect(marcoDeVista(de("FX-MARCO-5"), MODELO)).toBeNull();
    expect(marcoDeVista(de("FX-MARCO-6"), MODELO)).toBeNull();
    expect(textoBarraCoord("validado", [1, 2, 3])).toBe("E 1,000 · N 2,000 · EL 3,000 m");
    expect(textoBarraCoord("local", null)).toBe("Local · x sin dato · y sin dato · z sin dato");
  });

  it("texto técnico: validado idéntico al de siempre; local sin E ni N", () => {
    const m = [medir([300001, 6000002, 103], [300004, 6000006, 103])];
    expect(formatoTecnico(m, { modo: "validado", aVista: (p) => p })).toBe(formatoTecnico(m));
    const t = formatoTecnico(m, { modo: "local", aVista: (p) => [p[0] - 300000, p[1] - 6000000, p[2] - 100] });
    expect(t).toContain("x/y/z locales en m");
    expect(t).toContain("(x 1.000, y 2.000, z 3.000)");
    expect(t).not.toMatch(/\bE[ =]|\bN[ =]/);
  });
});

describe("barra, popover y selector", () => {
  it("sistema y datum por estado", () => {
    expect(sistemaDe(de("FX-MARCO-1"))).toEqual({ sistema: "EPSG: sin dato", datum: "Datum vertical: sin dato" });
    expect(sistemaDe(de("FX-MARCO-2")).sistema).toBe("Sistema: local");
    expect(sistemaDe(de("FX-MARCO-3")).sistema).toMatch(/^Sistema: local( · .+)?$/);
    expect(sistemaDe(de("FX-MARCO-4")).sistema).toBe(`EPSG: ${declarado.crs_horizontal.epsg}`);
    expect(sistemaDe(de("FX-MARCO-6")).sistema).toBe(`EPSG: ${validado.crs_horizontal.epsg}`);
  });

  it("segmento Marco: nombre único y corto; si no, id", () => {
    const m = { ...M[0], nombre: "Norte" };
    expect(textoMarco(m, [m])).toEqual({ texto: "Norte", mono: false });
    expect(textoMarco(m, [m, { ...m, id: "OTRO" }])).toEqual({ texto: m.id, mono: true });
    expect(textoMarco({ ...m, nombre: "x".repeat(25) }, []).mono).toBe(true);
  });

  it("selector: un marco sin vínculo con el del modelo no se activa", () => {
    const items = itemsSelector(de("FX-MARCO-4"), paquete(), "FX-MARCO-4");
    expect(items.filter((i) => !i.motivo).map((i) => i.id)).toEqual(["FX-MARCO-4", "FX-MARCO-5"]);
    expect(items[0].motivo).toBe("sin vínculo con el marco del modelo");
    expect(items[3]).toMatchObject({ marcado: true, etiqueta: expect.stringContaining("· Vinculado") });
  });

  it("cajetín, líneas del vínculo y permisos", () => {
    const c = Object.fromEntries(filasCajetin(de("FX-MARCO-1"), {}));
    expect([c["Declaró"], c["Declarado el"], c["EPSG horizontal"]]).toEqual(["sin dato", "sin dato", "sin dato"]);
    const sinMarcos = contextoGeo({}, PAQUETE_SIN_MARCOS);
    expect(Object.fromEntries(filasCajetin(sinMarcos, { crs_horizontal: { epsg: 987654 } }))["EPSG horizontal"]).toBe("987654 (de la georreferencia del modelo, no de un marco)");
    expect(lineasVinculo(de("FX-MARCO-4"))[1]).toContain("no una transformación geodésica rigurosa");
    expect(lineasVinculo(de("FX-MARCO-6"))).toEqual([]);
    expect(filasPermisos("VINCULADO").map((f) => f[1])).toEqual(["Sí, sin validar", "No", "No"]);
    expect(filasPermisos("EPSG_VALIDADO").map((f) => f[1])).toEqual(["Sí", "Sí", "Sí"]);
    expect(fechaChile("2026-12-11T12:00:00Z")).toBe("11-12-2026 09:00");
  });

  it("B3: en VINCULADO el EPSG y el datum dicen que son del marco destino; en los otros estados no", () => {
    for (const m of M) {
      const c = Object.fromEntries(filasCajetin(de(m.id), {}));
      for (const k of ["EPSG horizontal", "Datum vertical"]) expect(c[k].endsWith(" (del marco destino FX-MARCO-5)"), `${m.id} ${k}`).toBe(m.id === "FX-MARCO-4");
    }
  });

  it("ayuda de entrada por modo e id de marco sin corte", () => {
    expect(ayudaEntrada("local")).toContain("EL 99,9 · dx dy dz");
    expect(ayudaEntrada("validado")).toContain("dE dN dZ");
    expect(conIdsEnteros("A (FX-MARCO-6)", ["FX-MARCO-6"])).toEqual([{ texto: "A (", id: false }, { texto: "FX-MARCO-6", id: true }, { texto: ")", id: false }]);
  });

  it("M4: en local una terna grande sin @ se rechaza; en los otros modos no", () => {
    const falta = (t: string, modo: "local" | "sin-validar" | "validado") => faltaArroba(t, parsearEntrada(t), modo);
    const si = ["300000 6000000 100", "45000 6000000 100", "-300000 1 2"];
    for (const t of si) expect(falta(t, "local"), t).toBe(true);
    for (const t of ["@300000 6000000 100", " @ 1 2 3", "1 2 3", "100000 0 0", "5", "-1%", "EL 99,9"]) expect(falta(t, "local"), t).toBe(false);
    for (const t of si) for (const m of ["sin-validar", "validado"] as const) expect(falta(t, m), `${m} ${t}`).toBe(false);
    expect(ayudaEntrada("local")).toBe("3,5 · −1 % · EL 99,9 · dx dy dz · @x y z");
    expect(ayudaEntrada("validado")).toBe(AYUDA_ENTRADA);
  });

  it("mensajes de carga y de bajada", () => {
    expect(mensajeCarga("EPSG_VALIDADO")).toBeNull();
    expect(mensajeCarga("PENDIENTE_DECLARAR")).toBe("Georreferencia NO validada (Sin declarar): se muestran coordenadas locales.");
    expect(mensajeCarga("VINCULADO")).toBe("Georreferencia NO validada (Vinculado): E, N y EL se muestran sin validar.");
    expect(mensajeBajada("EPSG_VALIDADO", "PENDIENTE_DECLARAR")).toBe("La georreferencia bajó de Georreferencia validada a Sin declarar.");
    expect(mensajeBajada("PENDIENTE_DECLARAR", "EPSG_VALIDADO")).toBeNull();
  });
});

describe("boceto exportado en los seis estados", () => {
  const SCHEMAS = resolve(__dirname, "../../contracts/schemas");
  const leer = (n: string) => JSON.parse(readFileSync(resolve(SCHEMAS, n), "utf-8"));
  const ajv = new Ajv2020({ strict: false, allErrors: true });
  addFormats(ajv);
  ajv.addSchema(leer("common-1.schema.json"));
  const valida = ajv.compile(leer("sketch-1.schema.json"));

  it("valida sketch/1 con el marco y estado declarados", () => {
    const b = new Boceto("k", null);
    b.agregarPunto([300000, 6000000, 100], "", "plano de trabajo");
    b.agregarPunto([300010, 6000000, 100], "", "plano de trabajo");
    b.cerrar();
    for (const estado of ESTADOS) {
      const modo = modoCoordenadas(estado);
      const j = b.exportar({
        linea: "fx-l1",
        modelo: "fx-l1-v1",
        camara: { pos: [1, 2, 3], mira: [1, 2, 0], marco: modo === "local" ? "LOCAL_M" : "PROYECTADO_ENEL_M" },
        coordenadas: modo === "local" ? "Local [x, y, z] en m" : undefined,
        convertir: (p) => (modo === "local" ? [p[0] - 300000, p[1] - 6000000, p[2] - 100] : p),
        georeference_id: "FX-GEO-1",
        estado_georreferencia: estado,
        modelo_version: 1,
        fecha: "2026-12-22T00:00:00Z",
      });
      expect(valida(j), `${estado}: ${JSON.stringify(valida.errors)}`).toBe(true);
    }
    expect(b.elementos[0].puntos[0]).toEqual([300000, 6000000, 100]); // lo guardado sigue en el marco del modelo
  });
});
