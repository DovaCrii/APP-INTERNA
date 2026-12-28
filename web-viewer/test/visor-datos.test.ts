// E42-T8: funciones puras de la página del visor de datos.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { buscar, Elementos } from "../src/visor-datos/elementos";
import { clasificar, resolverBase } from "../src/visor-datos/fuente";
import { leerManifiesto } from "../src/visor-datos/manifiesto";
import { factorColor } from "../src/visor-datos/rampa";

const PAGINA = "https://interno.example/visor/";
const fx = (n: string) => JSON.parse(readFileSync(resolve(import.meta.dirname, `../../contracts/fixtures/visor_paquete/${n}.json`), "utf-8"));

describe("origen de los datos", () => {
  it("acepta data-base del mismo origen terminado en «/»", () => {
    expect(resolverBase("/archivos/7/", "", PAGINA, false)).toBe("https://interno.example/archivos/7/");
  });
  it("control negativo: otro origen, sin «/» final, con consulta o ausente", () => {
    for (const b of ["https://otro.example/a/", "//otro.example/a/", "/a", "/a/?x=/", "javascript:alert(1)/", undefined]) expect(resolverBase(b, "", PAGINA, false), String(b)).toBeNull();
  });
  it("?paquete= solo en desarrollo y solo con nombre simple", () => {
    expect(resolverBase("", "?paquete=fx-nube", PAGINA, true)).toBe("https://interno.example/paquetes/fx-nube/");
    expect(resolverBase("", "?paquete=fx-nube", PAGINA, false)).toBeNull();
    for (const p of ["../x", "a/b", "a%2Fb", ""]) expect(resolverBase("", `?paquete=${p}`, PAGINA, true), p).toBeNull();
  });
  it("clasifica los códigos del servidor", () => {
    expect([401, 404, 409, 500, 302].map(clasificar)).toEqual(["sesion", "no-disponible", "verificacion", "conexion", "lectura"]);
  });
});

describe("manifiesto", () => {
  it("lee los fixtures del contrato", () => {
    for (const n of ["nube_laz_fx", "nube_e57_fx", "ifc_fx"]) expect(leerManifiesto(fx(n)).id).toBeTruthy();
  });
  it("control negativo: esquema, ruta fuera del paquete o entrada ausente", () => {
    for (const cambio of [{ schema: "x" }, { entrada: "../a" }, { archivos: [{ ruta: "/etc/a", tamano_bytes: 1, sha256: "" }] }, { nube: undefined }])
      expect(() => leerManifiesto({ ...fx("nube_laz_fx"), ...cambio })).toThrow("manifiesto no válido");
  });
});

it("el buscador corta en 50 resultados y mira nombre, clase y GlobalId", () => {
  const lista = Array.from({ length: 80 }, (_, i) => ({ numero: i, global_id: `G${i}`, clase_ifc: "IfcBeam", nombre: i ? null : "Viga Á" }));
  expect(buscar(lista, "ifcbeam")).toHaveLength(50);
  expect(buscar(lista, "viga á")).toHaveLength(1);
  expect(buscar(lista, "g79")[0].numero).toBe(79);
  expect(buscar(lista, "  ")).toEqual([]);
});

it("el color de 8 bits se escala solo al mostrar", () => {
  expect([0, 255, 256, 65535].map(factorColor)).toEqual([1, 257, 1, 1]);
});

it("control negativo: un número de elemento inexistente no devuelve otro", async () => {
  const fuente = { json: async () => ({ elementos: [{ numero: 0, global_id: "G0", clase_ifc: "IfcBeam", nombre: null }] }) };
  const e = await Elementos.abrir(fuente as never, 4);
  expect(e.porNumero(0)?.global_id).toBe("G0");
  expect(e.porNumero(7)).toBeUndefined();
});
