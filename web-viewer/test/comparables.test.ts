import { describe, expect, it } from "vitest";
import type { MarcoDoc, Paquete, VinculoDoc } from "../src/app/marcos";
import { validarComparacion } from "../src/comparar/c1";
import { comparabilidad } from "../src/comparar/marcos";
import { COMANDOS } from "../src/ui/shell/comandos";
import declarado from "../../contracts/fixtures/georref/marco_epsg_declarado_fx.json";
import validado from "../../contracts/fixtures/georref/marco_epsg_validado_fx.json";
import local from "../../contracts/fixtures/georref/marco_local_fx.json";
import pendiente from "../../contracts/fixtures/georref/marco_pendiente_fx.json";
import singeo from "../../contracts/fixtures/georref/marco_sin_georref_fx.json";
import vinculado from "../../contracts/fixtures/georref/marco_vinculado_fx.json";
import vinculo from "../../contracts/fixtures/georref/vinculo_fx.json";
import c1 from "./datos/comparacion_vinculo_kernel.json";
import oraculo from "./datos/comparables_kernel.json";

const marcos = [pendiente, singeo, local, vinculado, declarado, validado] as unknown as MarcoDoc[];
const paquete = (con: boolean): Paquete => ({ declara: true, marcos, vinculos: con ? [vinculo as unknown as VinculoDoc] : [], errores: [] });

describe("guardia de marcos: paridad con el kernel", () => {
  it("los 36 pares, con y sin vínculo", () => {
    expect(oraculo).toHaveLength(72);
    for (const o of oraculo) {
      const r = comparabilidad(o.a, o.b, paquete(o.con_vinculo));
      expect({ comparable: r.comparable, via: r.via, preliminar: r.preliminar, motivo: r.motivo }, `${o.a}/${o.b}/${o.con_vinculo}`).toEqual({ comparable: o.comparable, via: o.via, preliminar: o.preliminar, motivo: o.motivo });
    }
  });

  it("sin saber un marco no se compara", () => {
    expect(comparabilidad(null, "FX-MARCO-6", paquete(true)).comparable).toBe(false);
  });

  it("la C1 con vínculo del kernel es una comparison/1 válida", () => {
    expect(validarComparacion(c1)).toMatchObject({ ok: true });
  });
});

describe("exportación a SIG", () => {
  it("no existe un comando SIG; quien lo agregue debe usar PERMISOS[estado].exportar_sig", () => {
    expect(COMANDOS.filter((c) => /\bsig\b|geojson|shapefile/i.test(`${c.id} ${c.etiqueta}`))).toEqual([]);
  });
});
