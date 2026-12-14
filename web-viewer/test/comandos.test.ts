// Registro único de comandos (T4): IDs únicos, 0 atajos duplicados por modo, íconos existentes, ayuda y despacho derivados del registro.
import { describe, expect, it } from "vitest";
import { ICONOS } from "../src/ui/iconos";
import {
  atajosDeModo,
  atajosDuplicados,
  COMANDOS,
  comando,
  comandoDeTecla,
  idsDuplicados,
  lineasAyuda,
  MODOS,
  requiereModelo,
  PESTANAS_CINTA,
  textoTooltip,
  type Comando,
} from "../src/ui/shell/comandos";

describe("registro de comandos", () => {
  it("IDs únicos y atajos de una sola tecla", () => {
    expect(idsDuplicados()).toEqual([]);
    for (const c of COMANDOS) if (c.tecla) expect(c.tecla.length === 1 || ["Tab", "Backspace", "Enter", "Escape"].includes(c.tecla), c.id).toBe(true);
  });
  it("0 atajos duplicados por modo", () => expect(atajosDuplicados()).toEqual([]));
  it("control negativo: un registro con la misma tecla en el mismo modo se detecta; en modos distintos no", () => {
    const base: Comando = { id: "a", etiqueta: "A", icono: "snap", ayuda: "x", tecla: "K" };
    expect(atajosDuplicados([base, { ...base, id: "b" }]).length).toBeGreaterThan(0);
    expect(atajosDuplicados([{ ...base, modos: ["nav"] }, { ...base, id: "b", modos: ["boceto"] }])).toEqual([]);
    expect(idsDuplicados([base, base])).toEqual(["a"]);
  });
  it("cada comando usa un ícono que existe y tiene etiqueta y ayuda", () => {
    for (const c of COMANDOS) {
      expect(ICONOS[c.icono], c.id).toBeDefined();
      expect(c.etiqueta.length, c.id).toBeGreaterThan(1);
      expect(c.ayuda.length, c.id).toBeGreaterThan(5);
    }
  });
  it("las pestañas de la cinta son las 7 de la ficha y las de herramientas tienen comandos", () => {
    expect(PESTANAS_CINTA.map((p) => p.etiqueta)).toEqual(["Vista", "Modelo", "Corte", "Medir", "Boceto", "Comparar", "Resultados"]);
    for (const p of PESTANAS_CINTA.filter((x) => x.id !== "resultados")) expect(COMANDOS.some((c) => c.pestana === p.id), p.id).toBe(true);
    expect(COMANDOS.some((c) => c.pestana === "resultados")).toBe(false); // sin motor hidráulico no hay herramientas (D6)
  });
  it("despacho: las teclas de v2 siguen llevando al mismo comando", () => {
    const esperado: Record<string, string> = { Z: "zoom-ext", F: "enfocar", "1": "vista-planta", "2": "vista-frontal", "3": "vista-lateral", "0": "vista-iso", P: "proyeccion", M: "medir", D: "boceto", X: "xray", H: "modo-lienzo", T: "presentacion", "?": "ayuda", Escape: "esc" };
    for (const [t, id] of Object.entries(esperado)) expect(comandoDeTecla(t, "nav")?.id, t).toBe(id);
    expect(comandoDeTecla("M", "medir")?.id).toBe("medir");
  });
  it("en boceto, H y Z son del boceto (plano H, eje Z) y no de la vista; el resto de la vista sigue activo", () => {
    expect(comandoDeTecla("H", "boceto")?.id).toBe("plano-h");
    expect(comandoDeTecla("Z", "boceto")?.id).toBe("rest-z");
    expect(comandoDeTecla("X", "boceto")?.id).toBe("xray");
    expect(comandoDeTecla("A", "nav")).toBeNull();
    expect(comandoDeTecla("Enter", "nav")).toBeNull();
    expect(comandoDeTecla("Tab", "boceto")?.id).toBe("bo-entrada");
  });
  it("en presentación solo siguen activas Z F 1 2 3 0 P X T y Esc (igual que v2)", () => {
    const activas = MODOS.length && ["Z", "F", "1", "2", "3", "0", "P", "X", "T", "Escape", "M", "D", "H", "?"].filter((t) => comandoDeTecla(t, "nav", true));
    expect(activas).toEqual(["Z", "F", "1", "2", "3", "0", "P", "X", "T", "Escape"]);
  });
  it("la ayuda sale del registro: toda tecla del registro aparece y el botón de ayuda también", () => {
    const l = lineasAyuda();
    const teclas = [...l.general, ...l.boceto].map((x) => x.tecla);
    for (const c of COMANDOS.filter((x) => x.tecla)) expect(teclas, c.id).toContain(c.tecla === "Escape" ? "Esc" : c.tecla);
    expect(l.boceto.map((x) => x.tecla).sort()).toEqual(["A", "Backspace", "E", "Enter", "H", "N", "O", "Q", "Tab", "V", "Z"].sort());
  });
  it("tooltip: etiqueta, descripción y atajo del mismo registro", () => {
    expect(textoTooltip(comando("xray"))).toEqual({ titulo: "Rayos X", detalle: "Hace translúcido el modelo para ver el interior", atajo: "X" });
    expect(textoTooltip(comando("abrir-arbol")).atajo).toBe("");
    expect(() => comando("no-existe")).toThrow();
  });
  it("hay atajos por modo", () => {
    for (const m of MODOS) expect(atajosDeModo(m).length).toBeGreaterThan(8);
  });
});

// R-10 (7e): golden de los comandos que requieren un modelo cargado (31 de 50); los otros 19 quedan exentos.
describe("requiereModelo (R-10, 7e)", () => {
  const REQUIEREN = [
    "zoom-ext", "enfocar", "vista-planta", "vista-frontal", "vista-lateral", "vista-iso", "xray", "guardar-vista",
    "corte-alternar", "corte-ajustar", "corte-restablecer", "corte-editar", "medir", "med-borrar", "boceto", "herr-ruta", "herr-nota",
    "plano-a", "plano-h", "plano-v", "snap-ciclo", "rest-e", "rest-n", "rest-z", "rest-orto", "rest-perp",
    "bo-entrada", "bo-deshacer", "bo-cerrar", "bo-limpiar", "comparar",
  ];
  const EXENTOS = [
    "proyeccion", "presentacion", "modo-lienzo", "ayuda", "restablecer-diseno", "abrir-arbol", "abrir-capas", "abrir-vistas", "abrir-propiedades",
    "abrir-tabla", "abrir-leyenda", "med-copiar", "bo-exportar", "cmp-ver-a", "cmp-ver-b", "dock-izq", "dock-inf", "dock-der", "esc",
  ];
  it("la lista filtrada es exactamente la de la ficha (31) y el registro tiene 50 comandos", () => {
    expect(COMANDOS.length).toBe(50);
    expect(REQUIEREN.length).toBe(31);
    expect(EXENTOS.length).toBe(19);
    expect(COMANDOS.filter((c) => c.requiereModelo).map((c) => c.id).sort()).toEqual([...REQUIEREN].sort());
    expect(COMANDOS.filter((c) => !c.requiereModelo).map((c) => c.id).sort()).toEqual([...EXENTOS].sort());
  });
  it("el helper requiereModelo(id) coincide con el campo y un id desconocido da false", () => {
    for (const id of REQUIEREN) expect(requiereModelo(id), id).toBe(true);
    for (const id of EXENTOS) expect(requiereModelo(id), id).toBe(false);
    expect(requiereModelo("no-existe")).toBe(false);
  });
});
