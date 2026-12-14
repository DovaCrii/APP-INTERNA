import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Anunciador, CATALOGO, hora, MAX_MENSAJES, pasaFiltro, RegistroMensajes, textoParaCopiar, type Mensaje } from "../src/ui/mensajes";

const m = (nivel: Mensaje["nivel"], texto = "x"): Omit<Mensaje, "t"> => ({ nivel, origen: "Prueba", texto });

describe("D-12 registro de mensajes", () => {
  it("hora en HH:MM:SS con ceros", () => {
    expect(hora(new Date(2026, 11, 10, 9, 5, 3).getTime())).toBe("09:05:03");
  });
  it("n = solo errores y advertencias sin leer; información y correcto no cuentan; marcarLeidos lo deja en 0", () => {
    const r = new RegistroMensajes();
    r.registrar(m("info"));
    r.registrar(m("ok"));
    expect(r.sinLeer).toBe(0);
    r.registrar(m("error"));
    r.registrar(m("aviso"));
    expect(r.sinLeer).toBe(2);
    r.marcarLeidos();
    expect(r.sinLeer).toBe(0);
    r.registrar(m("error"));
    expect(r.sinLeer).toBe(1);
  });
  it("tope de 500 entradas: descarta las más antiguas y ajusta los leídos", () => {
    const r = new RegistroMensajes();
    for (let i = 0; i < MAX_MENSAJES + 20; i++) r.registrar(m("info", `n${i}`));
    expect(r.todos).toHaveLength(MAX_MENSAJES);
    expect(r.todos[0].texto).toBe("n20");
    r.marcarLeidos();
    r.registrar(m("error"));
    expect(r.sinLeer).toBe(1);
  });
  it("limpiar vacía el registro y avisa a los oyentes", () => {
    const r = new RegistroMensajes();
    const f = vi.fn();
    r.alCambiar(f);
    r.registrar(m("error"));
    r.limpiar();
    expect(r.todos).toHaveLength(0);
    expect(r.sinLeer).toBe(0);
    expect(f).toHaveBeenCalledTimes(2);
  });
  it("filtros: Información incluye Correcto; Errores y Advertencias son exactos", () => {
    const lista: Mensaje[] = (["error", "aviso", "info", "ok"] as const).map((nivel) => ({ ...m(nivel), t: 0 }));
    const n = (f: Parameters<typeof pasaFiltro>[1]) => lista.filter((x) => pasaFiltro(x, f)).map((x) => x.nivel);
    expect(n("todos")).toHaveLength(4);
    expect(n("error")).toEqual(["error"]);
    expect(n("aviso")).toEqual(["aviso"]);
    expect(n("info")).toEqual(["info", "ok"]);
  });
  it("texto para copiar: una línea por mensaje con hora, nivel, origen y texto", () => {
    const t = new Date(2026, 11, 10, 1, 2, 3).getTime();
    expect(textoParaCopiar([{ t, nivel: "aviso", origen: "Diseño", texto: "hola" }])).toBe("01:02:03 · Advertencia · Diseño · hola");
  });
  it("catálogo: los textos de la ficha", () => {
    expect(CATALOGO.layoutInvalido().texto).toBe("La disposición guardada no era válida; se restableció la disposición por defecto.");
    expect(CATALOGO.cargaError("FX-L1", 1, "HTTP 404").texto).toBe("No se pudo cargar el modelo FX-L1 v1: HTTP 404.");
    expect(CATALOGO.cargaOk("FX-L1", 1, 18).texto).toBe("Modelo FX-L1 v1 cargado: 18 elementos.");
    expect(CATALOGO.entradaInvalida("abc", "3,5").texto).toBe("Entrada no válida: «abc». Formato esperado: 3,5.");
    expect(CATALOGO.corteAplicado(6).texto).toBe("Corte aplicado: 6 planos.");
    expect(CATALOGO.copiaError().texto).toBe("No se pudo copiar al portapapeles.");
  });
});

describe("D-12 anunciador: como máximo una vez por segundo", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  it("junta los avisos de una ráfaga en un solo anuncio por segundo", () => {
    const salida: string[] = [];
    const a = new Anunciador((t) => salida.push(t), 1000, () => Date.now());
    a.anunciar("uno");
    vi.advanceTimersByTime(0);
    expect(salida).toEqual(["uno"]);
    a.anunciar("dos");
    a.anunciar("tres");
    vi.advanceTimersByTime(500);
    expect(salida).toHaveLength(1); // aún dentro del segundo
    vi.advanceTimersByTime(600);
    expect(salida).toEqual(["uno", "dos tres"]);
  });
  it("negativo: sin el tope (ms = 0) cada aviso se emite por separado y no se juntan", () => {
    const salida: string[] = [];
    const a = new Anunciador((t) => salida.push(t), 0, () => Date.now());
    a.anunciar("uno");
    vi.advanceTimersByTime(0);
    a.anunciar("dos");
    vi.advanceTimersByTime(0);
    expect(salida).toEqual(["uno", "dos"]);
  });
});
