// E66 T-D3: reglas de la vista conjunta, sin navegador.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Vector3 } from "three";
import {
  aComun, cajaComun, centroEnArchivo, Conjunto, direccionJuntos, distanciaCajas, evaluarRechazo, IndiceConjunto, ladoExcesivo, leerConjunto, repartirLimite, separados, unirCajas,
  type Capa, type CapaNube, type CajaM, nombreConjunto, textosSeparados } from "../src/visor-datos/conjunto";

const paquete = (origen: [number, number, number]) => ({ origen_local_m: origen, caja_local_m: { min: [0, 0, 0] as [number, number, number], max: [32, 32, 8] as [number, number, number] } });
const A = paquete([500_000, 6_300_000, 500]);
const B = paquete([500_200, 6_300_150, 503]);

describe("coordenadas", () => {
  it("el primero fija el origen; los demás se corren por la diferencia de orígenes, sin rotar ni escalar", () => {
    expect(centroEnArchivo(A, A)).toEqual([16_000, 16_000, 4_000]);
    expect(centroEnArchivo(A, B)).toEqual([-184_000, -134_000, 1_000]);
    expect(aComun(A, B, [8.25, 8.5, 6])).toEqual([208.25, 158.5, 9]);
    expect(cajaComun(A, B)).toEqual({ min: [200, 150, 3], max: [232, 182, 11] });
  });
  it("cajas: distancia, separadas, unión y límite de 8.192 m por lado", () => {
    const caja = (x: number): CajaM => ({ min: [x, 0, 0], max: [x + 32, 32, 8] });
    expect(distanciaCajas(caja(0), caja(32))).toBe(0);
    expect(distanciaCajas(caja(0), caja(100))).toBe(68);
    expect(separados([caja(0), caja(20)])).toEqual([]);
    expect(separados([caja(0), caja(20), caja(100)])).toEqual([{ indice: 2, m: 48 }]);
    expect(unirCajas([caja(0), caja(100)])).toEqual({ min: [0, 0, 0], max: [132, 32, 8] });
    expect(ladoExcesivo(unirCajas([caja(0), caja(8160)]))).toBe(false);
    expect(ladoExcesivo(unirCajas([caja(0), caja(8161)]))).toBe(true);
  });
});

describe("lo que entrega la página", () => {
  const archivo = { id: 1, version: 2, nombre: "FIXTURE", tipo: "NUBE", base: "/d/1/" };
  it("lee la forma esperada y rechaza lo demás", () => {
    const d = leerConjunto(JSON.stringify({ juntos: "/visor/juntos/", archivos: [archivo] }));
    expect(d).toMatchObject({ agregables: [], noCombinables: [] });
    for (const malo of [null, "", "{", "{}", JSON.stringify({ juntos: "/j/", archivos: [] }), JSON.stringify({ juntos: "/j/", archivos: [{ ...archivo, base: "" }] })]) expect(leerConjunto(malo)).toBeNull();
  });
  it("arma la dirección con cada archivo y su versión", () => {
    expect(direccionJuntos("/p/visor/juntos/", [{ id: 3, version: 1 }, { id: 7, version: 4 }])).toBe("/p/visor/juntos/?v=3:1&v=7:4");
  });
  it("límite: cantidad total y hasta dos modelos, en el orden pedido", () => {
    const t = (x: string) => [...x].map((c, i) => ({ tipo: c === "I" ? ("IFC" as const) : ("NUBE" as const), i }));
    expect(repartirLimite(t("IIINN"), 4).dentro.map((a) => a.i)).toEqual([0, 1, 3, 4]);
    expect(repartirLimite(t("NNN"), 2).fuera.map((a) => a.i)).toEqual([2]);
  });
});

describe("aviso de memoria", () => {
  const quieta = { cambio: false, cargando: false, nube: true, ifc: false };
  it("no al primer valor: pide una actualización más y avisa si persiste", () => {
    const uno = evaluarRechazo({ confirmar: false, aviso: null }, quieta);
    expect(uno).toEqual({ estado: { confirmar: true, aviso: null }, pedir: true });
    expect(evaluarRechazo(uno.estado, quieta).estado.aviso).toBe("nube");
  });
  it("el del modelo tiene prioridad y todo se quita cuando vuelve a 0", () => {
    expect(evaluarRechazo({ confirmar: true, aviso: "nube" }, { ...quieta, ifc: true }).estado.aviso).toBe("ifc");
    expect(evaluarRechazo({ confirmar: true, aviso: "ifc" }, { ...quieta, nube: false }).estado.aviso).toBeNull();
  });
});

describe("reparto entre capas", () => {
  let cola: Array<() => void> = [];
  beforeEach(() => {
    cola = [];
    vi.stubGlobal("requestAnimationFrame", (f: () => void) => cola.push(f));
  });
  afterEach(() => vi.unstubAllGlobals());
  const correr = () => {
    for (let i = 0; i < 100 && cola.length; i++) cola.shift()!();
  };
  /** Nube simulada: cada paso divide sus puntos por 2. */
  const falsa = (total: number) => {
    let paso = 0;
    const n = {
      delegar: null, alCambiar: () => {}, cargando: false, rechazadas: 0, visible: true,
      get hayDatos() { return true; },
      get puntosCargados() { return total / 2 ** paso; },
      actualizar() {}, refrescar() {}, cortar() {}, elegir: () => null,
      mostrar(si: boolean) { n.visible = si; },
      fijarPaso(p: number) { paso = p; },
    }; // fmt: skip
    return n as unknown as CapaNube;
  };
  const lienzo = { camara: { matrixWorld: { elements: [1] }, projectionMatrix: { elements: [1] } } as never, canvas: { clientWidth: 1, clientHeight: 1 }, pedirRender() {} };

  it("un solo paso para todas, con la suma; una oculta no reserva nada", () => {
    const c = new Conjunto(lienzo);
    const [a, b] = [falsa(800), falsa(800)];
    for (const modelo of [a, b]) c.agregar({ tipo: "NUBE", modelo, visible: true, nombre: "n", m: paquete([0, 0, 0]) } as unknown as Capa);
    c.fijarTope(550);
    correr();
    expect(c.puntosCargados).toBe(400);
    expect(c.detalle).toEqual({ paso: 2, piso: 2 });
    c.mostrar(1, false);
    correr();
    expect(c.puntosCargados).toBe(400);
    expect(c.detalle.paso).toBe(1);
    expect(a.puntosCargados).toBe(400);
    c.mostrar(1, true);
    correr();
    expect(c.puntosCargados).toBeLessThanOrEqual(550);
  });
});

describe("elementos de varios modelos", () => {
  const indice = (nombres: string[]) => ({
    lista: nombres.map((nombre, numero) => ({ numero, global_id: nombre, clase_ifc: "IfcWall", nombre })),
    porNumero: () => undefined,
    propiedades: async (n: number) => [{ nombre: `${nombres[n]}`, propiedades: [] }],
  });
  it("los números se repiten entre archivos: cada uno sabe su capa y su número", async () => {
    const i = new IndiceConjunto();
    i.agregar(0, "uno", indice(["a", "b"]));
    i.agregar(2, "dos", indice(["c"]));
    expect(i.lista.map((e) => [e.numero, e.archivo])).toEqual([[0, "uno"], [1, "uno"], [2, "dos"]]);
    expect(i.numeroDe(2, 0)).toBe(2);
    expect(i.de(2)).toEqual({ capa: 2, numero: 0 });
    expect((await i.propiedades(2))[0].nombre).toBe("c");
  });
  it("un toque: gana la capa visible más cercana a la cámara y trae sus coordenadas comunes", () => {
    const toque = (z: number) => ({ delegar: null, cortar() {}, elegir: () => ({ mundo: new Vector3(0, 0, z), local: [1, 1, 1] as [number, number, number] }), mostrar() {} });
    const c = new Conjunto({ camara: null as never, canvas: { clientWidth: 1, clientHeight: 1 }, pedirRender() {} });
    c.agregar({ tipo: "NUBE", modelo: toque(0), visible: true, nombre: "a", m: A } as unknown as Capa);
    c.agregar({ tipo: "NUBE", modelo: toque(5), visible: true, nombre: "b", m: B } as unknown as Capa);
    const rayo = { origin: new Vector3(0, 0, 10), direction: new Vector3(0, 0, -1) };
    expect(c.elegir(rayo as never, () => 1)).toMatchObject({ capa: 1, local: [1, 1, 1], comun: [201, 151, 4] });
    c.capas[1].visible = false;
    expect(c.elegir(rayo as never, () => 1)).toMatchObject({ capa: 0, comun: [1, 1, 1] });
  });
});

describe("textos del conjunto", () => {
  const caja = (x: number) => ({ min: [x, 0, 0] as [number, number, number], max: [x + 1, 1, 1] as [number, number, number] });
  it("dos archivos separados: un solo aviso; bajo 10 m, con decimales", () => {
    expect(textosSeparados(["A", "B"], [caja(0), caja(1.3)])).toEqual(["A y B no se tocan: están a 0,30 m. Si deberían coincidir, revise el sistema declarado."]);
    expect(textosSeparados(["A", "B"], [caja(0), caja(280)])).toEqual(["A y B no se tocan: están a 279 m. Si deberían coincidir, revise el sistema declarado."]);
    expect(textosSeparados(["A", "B"], [caja(0), caja(1)])).toEqual([]);
  });
  it("con tres, se nombra solo al que no toca", () => {
    expect(textosSeparados(["A", "B", "C"], [caja(0), caja(1), caja(50)])).toEqual(["C no toca a los demás: está a 48 m. Si deberían coincidir, revise el sistema declarado."]);
  });
  it("el título dice cuántos se ven de los pedidos", () => {
    expect(nombreConjunto(2, 4)).toBe("2 de 4 archivos");
    expect(nombreConjunto(2, 2)).toBe("2 archivos");
  });
});
