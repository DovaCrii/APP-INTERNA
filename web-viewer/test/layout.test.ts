// Disposición del visor v3 (T6): defecto de la ficha, límites, validación, persistencia y teclado de los divisores.
import { describe, expect, it } from "vitest";
import { ajustar, borrarLayout, CLAVE_LAYOUT, DEFECTO, guardarLayout, leerLayout, limitesAlto, limitesAncho, modoAncho, teclaDivisor, tienePanelesDuplicados, validarLayout, type Layout } from "../src/ui/shell/layout";

const memoria = (inicial?: string) => {
  let v: string | null = inicial ?? null;
  return { getItem: () => v, setItem: (_: string, x: string) => (v = x), removeItem: () => (v = null), get valor() { return v; } };
};
const copia = (l: Layout = DEFECTO): Layout => JSON.parse(JSON.stringify(l));

describe("layout: defecto y validación", () => {
  it("defecto de la ficha: 260 / 320 / inferior plegado con 220", () => {
    expect(DEFECTO).toEqual({ v: 2, paneles: {}, izq: { ancho: 260, abierto: true }, der: { ancho: 320, abierto: true }, inf: { alto: 220, abierto: false } });
    expect(CLAVE_LAYOUT).toBe("jej.layout/2");
  });
  it("acepta el defecto y valores en los límites", () => {
    expect(validarLayout(DEFECTO)).toEqual(DEFECTO);
    const l = copia();
    l.izq.ancho = 200;
    l.der.ancho = 520;
    l.inf.alto = 120;
    expect(validarLayout(l)).toEqual(l);
  });
  it("negativos: versión, tipos y rangos inválidos se rechazan", () => {
    const malos: unknown[] = [null, "x", 3, {}, { ...DEFECTO, v: 1 }, { ...DEFECTO, v: 3 }, { ...DEFECTO, paneles: undefined }, { ...DEFECTO, paneles: [] }, { ...DEFECTO, paneles: { medicion: "arriba" } }];
    const a = copia();
    a.izq.ancho = 199;
    const b = copia();
    b.izq.ancho = 481;
    const c = copia();
    c.der.ancho = 259;
    const d = copia();
    d.der.ancho = 521;
    const e = copia();
    e.inf.alto = 119;
    const f = copia() as any;
    f.izq.ancho = "260";
    const g = copia() as any;
    g.inf.abierto = 1;
    const h = copia();
    h.izq.ancho = NaN;
    for (const m of [...malos, a, b, c, d, e, f, g, h]) expect(validarLayout(m), JSON.stringify(m)).toBeNull();
  });
});

describe("layout: persistencia", () => {
  it("sin dato → defecto sin aviso; guardar y leer es ida y vuelta", () => {
    const m = memoria();
    expect(leerLayout(m)).toEqual({ layout: DEFECTO, invalido: false });
    const l = copia();
    l.izq.ancho = 300;
    l.inf = { alto: 180, abierto: true };
    guardarLayout(l, m);
    expect(leerLayout(m)).toEqual({ layout: l, invalido: false });
    expect(JSON.parse(m.valor!).v).toBe(2);
  });
  it("JSON dañado o inválido → defecto con aviso (invalido = true)", () => {
    for (const txt of ["{", "[]", JSON.stringify({ v: 2 }), JSON.stringify({ ...DEFECTO, izq: { ancho: 9999, abierto: true } })]) {
      expect(leerLayout(memoria(txt)), txt).toEqual({ layout: DEFECTO, invalido: true });
    }
  });
  it("sin almacenamiento disponible no falla", () => {
    expect(leerLayout(null).layout).toEqual(DEFECTO);
    expect(() => guardarLayout(DEFECTO, null)).not.toThrow();
    const roto = { getItem: () => { throw new Error("x"); }, setItem: () => { throw new Error("x"); } };
    expect(leerLayout(roto).layout).toEqual(DEFECTO);
    expect(() => guardarLayout(DEFECTO, roto)).not.toThrow();
  });
  it("la copia del defecto no se comparte (mutar no altera DEFECTO)", () => {
    const l = leerLayout(memoria()).layout;
    l.izq.ancho = 400;
    expect(DEFECTO.izq.ancho).toBe(260);
  });
});

describe("layout: límites", () => {
  it("modo por ancho de ventana: ≥1280 completo, 1024–1279 uno, <1024 hojas", () => {
    expect([1920, 1280, 1279, 1024, 1023, 640].map(modoAncho)).toEqual(["completo", "completo", "uno", "uno", "hojas", "hojas"]);
  });
  it("a 1280×800 los dos docks llegan a su máximo de la ficha y el lienzo conserva ≥320", () => {
    expect(limitesAncho("izq", DEFECTO, { w: 1280, h: 800 })).toEqual({ min: 200, max: 480 });
    expect(limitesAncho("der", DEFECTO, { w: 1280, h: 800 })).toEqual({ min: 260, max: 520 });
    const l = copia();
    l.izq.ancho = 480;
    l.der.ancho = 520;
    // 1280 − 480 − 4 − 4 − 320 = 472 ≥ 320 → el derecho cabe entero
    expect(limitesAncho("der", l, { w: 1280, h: 800 }).max).toBe(472);
  });
  it("en ventanas estrechas el máximo se recorta para dejar 320 px al lienzo (nunca bajo el mínimo del dock)", () => {
    expect(limitesAncho("izq", DEFECTO, { w: 900, h: 700 }, false).max).toBe(480);
    expect(limitesAncho("izq", DEFECTO, { w: 900, h: 700 }, true).max).toBe(252); // 900 − (320+4) − 4 − 320
    expect(limitesAncho("izq", DEFECTO, { w: 600, h: 700 }, true).min).toBe(200);
    expect(limitesAncho("izq", DEFECTO, { w: 600, h: 700 }, true).max).toBe(200);
  });
  it("alto del dock inferior: mínimo 120, máximo el 50 % del alto y 240 px de lienzo", () => {
    expect(limitesAlto({ w: 1280, h: 800 })).toEqual({ min: 120, max: 400 });
    expect(limitesAlto({ w: 1280, h: 1080 })).toEqual({ min: 120, max: 540 });
    expect(limitesAlto({ w: 1280, h: 600 }).max).toBe(232); // 600 − 128 − 240
    expect(limitesAlto({ w: 1280, h: 600 }, true).max).toBe(216); // la banda cómoda de 56 px quita 16 más
  });
  it("ajustar recorta y redondea", () => {
    expect([ajustar(100, 200, 480), ajustar(900, 200, 480), ajustar(300.4, 200, 480)]).toEqual([200, 480, 300]);
  });
});

describe("layout: teclado del divisor (APG Window Splitter)", () => {
  it("vertical que crece hacia la derecha: → +16, ← −16, Mayús ±64, Inicio mínimo, Fin máximo", () => {
    expect(teclaDivisor("ArrowRight", 260, 200, 480, true, "positivo")).toBe(276);
    expect(teclaDivisor("ArrowLeft", 260, 200, 480, true, "positivo")).toBe(244);
    expect(teclaDivisor("ArrowRight", 260, 200, 480, true, "positivo", true)).toBe(324);
    expect(teclaDivisor("Home", 260, 200, 480, true, "positivo")).toBe(200);
    expect(teclaDivisor("End", 260, 200, 480, true, "positivo")).toBe(480);
  });
  it("el derecho crece hacia la izquierda y el inferior hacia arriba", () => {
    expect(teclaDivisor("ArrowLeft", 320, 260, 520, true, "negativo")).toBe(336);
    expect(teclaDivisor("ArrowRight", 320, 260, 520, true, "negativo")).toBe(304);
    expect(teclaDivisor("ArrowUp", 220, 120, 400, false, "negativo")).toBe(236);
    expect(teclaDivisor("ArrowDown", 220, 120, 400, false, "negativo")).toBe(204);
  });
  it("nunca sale de [min, max] y las teclas ajenas devuelven null", () => {
    expect(teclaDivisor("ArrowLeft", 200, 200, 480, true, "positivo")).toBe(200);
    expect(teclaDivisor("ArrowRight", 480, 200, 480, true, "positivo")).toBe(480);
    expect(teclaDivisor("ArrowUp", 260, 200, 480, true, "positivo")).toBeNull(); // eje equivocado
    expect(teclaDivisor("a", 260, 200, 480, true, "positivo")).toBeNull();
  });
});

describe("layout/2: paneles y migración desde /1 (D-16)", () => {
  const IDS = ["medicion", "capas", "boceto"];
  const v1 = { v: 1, izq: { ancho: 300, abierto: true }, der: { ancho: 400, abierto: false }, inf: { alto: 180, abierto: true } };
  const memV1 = (txt: string) => ({ getItem: (k: string) => (k === "jej.layout/1" ? txt : null) });
  it("acepta paneles con IDs conocidos y regiones válidas", () => {
    const l = { ...copia(), paneles: { medicion: "inf" as const, capas: "der" as const } };
    expect(validarLayout(l, IDS)).toEqual(l);
  });
  it("un ID desconocido invalida todo (con lista de IDs); sin lista no se comprueba", () => {
    const l = { ...copia(), paneles: { fantasma: "inf" as const } };
    expect(validarLayout(l, IDS)).toBeNull();
    expect(validarLayout(l)).not.toBeNull();
  });
  it("una región que no existe invalida", () => {
    expect(validarLayout({ ...copia(), paneles: { medicion: "centro" } }, IDS)).toBeNull();
  });
  it("migra /1 a /2 conservando los tamaños y sin aviso", () => {
    const r = leerLayout(memV1(JSON.stringify(v1)), IDS);
    expect(r).toEqual({ layout: { v: 2, paneles: {}, izq: v1.izq, der: v1.der, inf: v1.inf }, invalido: false });
  });
  it("un /1 dañado o fuera de rango → defecto con aviso; /2 manda sobre /1", () => {
    expect(leerLayout(memV1("{"), IDS)).toEqual({ layout: DEFECTO, invalido: true });
    expect(leerLayout(memV1(JSON.stringify({ ...v1, izq: { ancho: 50, abierto: true } })), IDS)).toEqual({ layout: DEFECTO, invalido: true });
    const ambos = { getItem: (k: string) => (k === "jej.layout/2" ? JSON.stringify({ ...DEFECTO, paneles: { boceto: "inf" } }) : JSON.stringify(v1)) };
    expect(leerLayout(ambos, IDS).layout.paneles).toEqual({ boceto: "inf" });
  });
  it("ID duplicado en el texto guardado → defecto con aviso (JSON.parse lo ocultaría)", () => {
    const txt = JSON.stringify({ ...DEFECTO, paneles: {} }).replace('"paneles":{}', '"paneles":{"medicion":"inf","medicion":"der"}');
    expect(tienePanelesDuplicados(txt)).toBe(true);
    expect(leerLayout({ getItem: (k: string) => (k === "jej.layout/2" ? txt : null) }, IDS)).toEqual({ layout: DEFECTO, invalido: true });
  });
  it("control negativo: sin repetidos no hay duplicados", () => {
    expect(tienePanelesDuplicados(JSON.stringify({ ...DEFECTO, paneles: { medicion: "inf", capas: "der" } }))).toBe(false);
    expect(tienePanelesDuplicados(JSON.stringify(DEFECTO))).toBe(false);
  });
  it("guardar y leer conserva los paneles movidos; borrar quita /2 y /1", () => {
    const m = memoria();
    const l = { ...copia(), paneles: { medicion: "inf" as const } };
    guardarLayout(l, m);
    expect(leerLayout(m, IDS).layout.paneles).toEqual({ medicion: "inf" });
    borrarLayout(m);
    expect(m.valor).toBeNull();
  });
});
