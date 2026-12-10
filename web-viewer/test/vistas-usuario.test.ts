// Encargo 9 T7: vistas del usuario en localStorage (almacén inyectable): contenido corrupto y cuota excedida.
import { describe, expect, it } from "vitest";
import { agregarVista, borrarVista, claveVistas, ESQUEMA_VISTAS, leerVistas, type Almacen, type VistaUsuario } from "../src/ui/vistas-usuario";

class Falso implements Almacen {
  d: Record<string, string> = {};
  escrituras = 0;
  getItem(k: string) {
    return this.d[k] ?? null;
  }
  setItem(k: string, v: string) {
    this.escrituras++;
    this.d[k] = v;
  }
}
class SinCupo extends Falso {
  setItem(): void {
    const e = new Error("quota");
    e.name = "QuotaExceededError";
    throw e;
  }
}

const NUEVA = { nombre: "Planta", pos_m: [300010.123456, 6000000.5, 120] as [number, number, number], mira_m: [300010, 6000000, 100] as [number, number, number], ortografica: true, miniatura: "data:image/png;base64,AAAA" };
const L = "FX-L1";

describe("leerVistas", () => {
  it("sin clave: lista vacía y sin aviso", () => expect(leerVistas(new Falso(), L)).toEqual({ vistas: [], aviso: "" }));
  it("sin almacén (null): lista vacía y sin aviso", () => expect(leerVistas(null, L)).toEqual({ vistas: [], aviso: "" }));
  it("ida y vuelta conserva la cámara SIN redondear (±1 mm exigido, aquí exacto)", () => {
    const a = new Falso();
    const r = agregarVista(a, L, [], NUEVA);
    expect(r.ok).toBe(true);
    const l = leerVistas(a, L);
    expect(l.aviso).toBe("");
    expect(l.vistas).toHaveLength(1);
    expect(l.vistas[0].pos_m).toEqual(NUEVA.pos_m);
    expect(l.vistas[0].mira_m).toEqual(NUEVA.mira_m);
    expect(l.vistas[0].ortografica).toBe(true);
  });
  const CORRUPTOS: Array<[string, string]> = [
    ["no es JSON", "{no json"],
    ["esquema distinto", JSON.stringify({ schema: "otra/9", vistas: [] })],
    ["vistas no es lista", JSON.stringify({ schema: ESQUEMA_VISTAS, vistas: {} })],
    ["vista sin nombre", JSON.stringify({ schema: ESQUEMA_VISTAS, vistas: [{ id: 1, nombre: "", pos_m: [0, 0, 0], mira_m: [0, 0, 0], ortografica: false, miniatura: "" }] })],
    ["posición con NaN/texto", JSON.stringify({ schema: ESQUEMA_VISTAS, vistas: [{ id: 1, nombre: "x", pos_m: [0, "a", 0], mira_m: [0, 0, 0], ortografica: false, miniatura: "" }] })],
    ["miniatura que no es PNG data URL", JSON.stringify({ schema: ESQUEMA_VISTAS, vistas: [{ id: 1, nombre: "x", pos_m: [0, 0, 0], mira_m: [0, 0, 0], ortografica: false, miniatura: "javascript:alert(1)" }] })],
    ["una buena y una mala (todo o nada)", JSON.stringify({ schema: ESQUEMA_VISTAS, vistas: [{ id: 1, nombre: "x", pos_m: [0, 0, 0], mira_m: [0, 0, 0], ortografica: false, miniatura: "" }, 5] })],
  ];
  for (const [nombre, texto] of CORRUPTOS) {
    it(`contenido corrupto (${nombre}): lista vacía + aviso, sin lanzar`, () => {
      const a = new Falso();
      a.d[claveVistas(L)] = texto;
      const l = leerVistas(a, L);
      expect(l.vistas).toEqual([]);
      expect(l.aviso).toContain("dañadas");
      expect(a.escrituras).toBe(0); // leer no borra ni reescribe
      expect(a.d[claveVistas(L)]).toBe(texto);
    });
  }
  it("getItem que lanza (almacenamiento bloqueado): aviso, sin excepción", () => {
    const l = leerVistas({ getItem: () => { throw new Error("SecurityError"); } }, L);
    expect(l.vistas).toEqual([]);
    expect(l.aviso).toContain("No se pudo leer");
  });
  it("las vistas de otra línea no se mezclan", () => {
    const a = new Falso();
    agregarVista(a, "FX-L2", [], NUEVA);
    expect(leerVistas(a, L).vistas).toEqual([]);
  });
});

describe("agregarVista / borrarVista", () => {
  it("ids crecientes, nombre recortado y nombre vacío rechazado sin escribir", () => {
    const a = new Falso();
    const r1 = agregarVista(a, L, [], { ...NUEVA, nombre: "  A  " });
    const r2 = agregarVista(a, L, r1.vistas, { ...NUEVA, nombre: "B" });
    expect(r2.vistas.map((v) => [v.id, v.nombre])).toEqual([[1, "A"], [2, "B"]]);
    const antes = a.escrituras;
    const r3 = agregarVista(a, L, r2.vistas, { ...NUEVA, nombre: "   " });
    expect(r3.ok).toBe(false);
    expect(a.escrituras).toBe(antes);
    expect(r3.vistas).toEqual(r2.vistas);
  });
  it("cuota excedida: mensaje claro y las vistas previas se conservan (en memoria y en el almacén)", () => {
    const buena = new Falso();
    const previas = agregarVista(buena, L, [], NUEVA).vistas;
    const crudoAntes = buena.d[claveVistas(L)];
    const llena = new SinCupo();
    llena.d[claveVistas(L)] = crudoAntes;
    const r = agregarVista(llena, L, previas, { ...NUEVA, nombre: "Otra" });
    expect(r.ok).toBe(false);
    if (r.ok) return;
    expect(r.mensaje).toContain("No hay espacio");
    expect(r.vistas).toEqual(previas);
    expect(llena.d[claveVistas(L)]).toBe(crudoAntes);
  });
  it("error de escritura distinto de cuota: otro mensaje, mismas previas", () => {
    const r = agregarVista({ getItem: () => null, setItem: () => { throw new Error("otro"); } }, L, [], NUEVA);
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.mensaje).toContain("No se pudo guardar");
  });
  it("sin almacén: no guarda y lo dice", () => {
    const r = agregarVista(null, L, [], NUEVA);
    expect(r.ok).toBe(false);
  });
  it("borrar quita solo la pedida y persiste; un borrado que falla conserva todo", () => {
    const a = new Falso();
    let v: VistaUsuario[] = [];
    for (const n of ["A", "B", "C"]) v = agregarVista(a, L, v, { ...NUEVA, nombre: n }).vistas;
    const r = borrarVista(a, L, v, 2);
    expect(r.ok && r.vistas.map((x) => x.nombre)).toEqual(["A", "C"]);
    expect(leerVistas(a, L).vistas.map((x) => x.nombre)).toEqual(["A", "C"]);
    const f = borrarVista(new SinCupo(), L, v, 1);
    expect(f.ok).toBe(false);
    expect(f.vistas).toEqual(v);
  });
});
