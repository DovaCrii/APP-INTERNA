// Panel de cuatro pestañas. Todo texto entra por `textContent` (ui/dom): los datos del paquete no son marcado.
import type { Caja } from "../corte/caja";
import { CLAVES_CAJA } from "../corte/caja";
import { el, reemplazar, tablaClaveValor } from "../ui/dom";
import { formatoEsCL, parsearEsCL } from "../ui/formato";
import { TAMANOS_PUNTO, type TamanoPunto } from "./config";
import { buscar, type Conjunto, type Elemento, type Elementos } from "./elementos";
import type { Manifiesto } from "./manifiesto";
import type { Mediciones } from "./medida";
import type { ModoColor } from "./rampa";

export function crearPestanas(lista: HTMLElement, cuerpo: HTMLElement, nombres: string[]) {
  const botones = nombres.map((n, i) => el("button", { type: "button", role: "tab", id: `tab-${i}`, "aria-controls": `sec-${i}` }, n));
  const secciones = nombres.map((_, i) => el("div", { role: "tabpanel", id: `sec-${i}`, "aria-labelledby": `tab-${i}` }));
  const ir = (i: number) => {
    botones.forEach((b, k) => {
      b.setAttribute("aria-selected", String(k === i));
      b.tabIndex = k === i ? 0 : -1;
    });
    secciones.forEach((s, k) => (s.hidden = k !== i));
  };
  botones.forEach((b, i) => {
    b.addEventListener("click", () => ir(i));
    b.addEventListener("keydown", (e) => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      const k = (i + d + botones.length) % botones.length;
      ir(k);
      botones[k].focus();
    });
  });
  reemplazar(lista, ...botones);
  reemplazar(cuerpo, ...secciones);
  ir(0);
  return { ir, secciones };
}

export interface VistaNube {
  modo: ModoColor;
  modos: ModoColor[];
  tamano: TamanoPunto;
  alturas: [number, number];
  colorear: (m: ModoColor) => void;
  dimensionar: (t: TamanoPunto) => void;
}

const NOMBRE_MODO: Record<ModoColor, string> = { color: "Color", intensidad: "Intensidad", altura: "Altura" };
const NOMBRE_TAMANO: Record<TamanoPunto, string> = { fino: "Fino", normal: "Normal", grueso: "Grueso" };

export function pintarVista(sec: HTMLElement, v: VistaNube): void {
  const leyenda = el(
    "div",
    { class: "leyenda-altura" },
    el("span", { class: "barra-rampa", "aria-hidden": "true" }),
    el("p", {}, `Altura local: de ${formatoEsCL(v.alturas[0])} m a ${formatoEsCL(v.alturas[1])} m`),
  );
  leyenda.hidden = v.modo !== "altura";
  const radios = v.modos.map((m) => {
    const r = el("input", { type: "radio", name: "modo", value: m, checked: m === v.modo });
    r.addEventListener("change", () => {
      v.colorear(m);
      leyenda.hidden = m !== "altura";
    });
    return el("label", { class: "opcion" }, r, NOMBRE_MODO[m]);
  });
  const tamanos = (Object.keys(TAMANOS_PUNTO) as TamanoPunto[]).map((t) => {
    const b = el("button", { type: "button", "aria-pressed": String(t === v.tamano) }, NOMBRE_TAMANO[t]);
    b.addEventListener("click", () => {
      v.dimensionar(t);
      tamanos.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    return b;
  });
  reemplazar(sec, el("h2", {}, "Color de los puntos"), el("fieldset", {}, el("legend", { class: "oculto" }, "Color de los puntos"), ...radios), leyenda, el("h2", {}, "Tamaño de punto"), el("div", { class: "fila" }, ...tamanos));
}

/** La pestaña se arma una vez: copiar no la rehace ni mueve el foco. */
export function crearMediciones(sec: HTMLElement, m: Mediciones, copiar: () => void) {
  const guia = el("p", { role: "status" });
  const lista = el("ol", { class: "mediciones" });
  const avisos = el("div", {});
  const btnCopiar = el("button", { type: "button", onclick: copiar }, "Copiar");
  const btnBorrar = el("button", { type: "button", onclick: () => m.borrar() }, "Borrar");
  const mensaje = el("p", { role: "status" });
  reemplazar(sec, el("h2", {}, "Mediciones (m)"), guia, lista, avisos, el("p", {}, "Las mediciones no se guardan al salir."), el("div", { class: "fila" }, btnCopiar, btnBorrar), mensaje);
  const par = (a: string, x: number, b?: string, y?: number) =>
    el("p", { class: "par" }, el("span", {}, `${a} ${formatoEsCL(x)}`), b ? el("span", {}, `${b} ${formatoEsCL(y!)}`) : null);
  return {
    pintar(textos: string[]): void {
      guia.textContent = m.pendiente ? "Elija el segundo punto." : m.lista.length ? "" : "Con «Medir» activo, elija dos puntos en la escena.";
      reemplazar(
        lista,
        ...m.lista.map((x, i) =>
          el("li", {}, el("p", {}, el("strong", {}, `M${i + 1} · ${formatoEsCL(x.L3d_m)} m`)), par("Horizontal", x.Lh_m, "ΔZ", x.dZ_m), par("ΔX", x.dE_m, "ΔY", x.dN_m)),
        ),
      );
      reemplazar(avisos, ...textos.map((a) => el("p", { class: "aviso" }, a)));
      btnCopiar.disabled = btnBorrar.disabled = !m.lista.length;
      if (!m.lista.length) mensaje.textContent = "";
    },
    mensaje(t: string): void {
      mensaje.textContent = t;
    },
  };
}

export function pintarCorte(sec: HTMLElement, inicial: Caja, aplicar: (c: Caja) => string | null, apagar: () => void): void {
  const campos = new Map<keyof Caja, HTMLInputElement>();
  const filas = (["X", "Y", "Z"] as const).map((eje, i) => {
    const [min, max] = [CLAVES_CAJA[i * 2], CLAVES_CAJA[i * 2 + 1]].map((k, j) => {
      const c = el("input", { type: "text", inputmode: "decimal", size: "9", "aria-label": `${eje} ${j ? "máximo" : "mínimo"}`, value: formatoEsCL(inicial[k]) });
      campos.set(k, c);
      return c;
    });
    return el("p", { class: "fila" }, `${eje} `, min, " a ", max);
  });
  const motivo = el("p", { role: "alert", class: "aviso" });
  motivo.hidden = true;
  const informar = (t: string | null) => {
    motivo.hidden = !t;
    motivo.textContent = t ?? "";
  };
  const enviar = () => informar(aplicar(Object.fromEntries([...campos].map(([k, c]) => [k, parsearEsCL(c.value) ?? NaN])) as unknown as Caja));
  const restablecer = () => {
    for (const [k, c] of campos) c.value = formatoEsCL(inicial[k]);
    informar(null);
    apagar();
  };
  reemplazar(
    sec,
    el("h2", {}, "Caja de corte (m locales)"),
    ...filas,
    motivo,
    el("div", { class: "fila" }, el("button", { type: "button", onclick: enviar }, "Aplicar"), el("button", { type: "button", onclick: restablecer }, "Restablecer"), el("button", { type: "button", onclick: () => apagar() }, "Apagar")),
  );
}

const PRECISION_NUBE = (m: Manifiesto) => `guardado con error máximo de ${formatoEsCL(m.nube!.resolucion.error_guardado_max_mm, 4)} mm`;

export function toleranciaMm(m: Manifiesto): number | null {
  const v = m.parametros.find((p) => p.nombre === "tolerancia_lineal" && p.unidad === "m")?.valor;
  return typeof v === "number" ? v * 1000 : null;
}

/** Devuelve la función que anota el último punto elegido. */
export function pintarInformacion(sec: HTMLElement, m: Manifiesto, version?: string): (punto: string) => void {
  const punto = el("span", {}, "sin dato");
  const marco = tablaClaveValor([["Georreferencia", "pendiente de declarar"], ["Marco", "sin dato"], ["EPSG", "sin dato"], ["Datum vertical", "sin dato"], ["Unidad", "m"]], {}, true);
  const ultimo = el("p", {}, "Último punto elegido (m locales): ", punto);
  const filas: Array<[string, string]> = [["Tipo", `${m.tipo === "NUBE" ? "Nube" : "Modelo"} ${m.origen.formato}`], ["Versión", version ?? "sin dato"], ["Original", m.origen.nombre], ["SHA-256", m.origen.sha256]];
  const extra: Node[] = [];
  if (m.nube) {
    filas.push(["Puntos", formatoEsCL(m.nube.puntos_publicados_adim, 0)], ["Precisión", PRECISION_NUBE(m)]);
  } else if (m.ifc) {
    const de = (c: string) => m.ifc!.omitidos.filter((o) => o.codigo === c);
    const fallas = de("GEOMETRIA_FALLIDA");
    const sinCaras = de("SIN_TRIANGULOS");
    const n = (lista: unknown[]) => formatoEsCL(lista.length, 0);
    filas.push(["Mostrados", formatoEsCL(m.ifc.elementos_publicados_adim, 0)], ["Con falla", n(fallas)], ["Sin caras (ejes, anotaciones)", n(sinCaras)], ["Huecos", n(de("HUECO"))], ["Espacios", n(de("ESPACIO"))]);
    const tol = toleranciaMm(m);
    if (tol !== null) extra.push(el("h2", {}, "Precisión de curvas"), el("p", {}, `Desviación pedida: hasta ${formatoEsCL(tol, tol % 1 ? 2 : 0)} mm.`));
    const listado = (titulo: string, id: string, omitidos: typeof fallas) =>
      omitidos.length
        ? [el("h2", { id, tabindex: "-1" }, titulo), el("ul", {}, ...omitidos.map((o) => el("li", { class: "mono" }, `${o.detalle ?? "sin dato"} · ${o.global_id}`)))]
        : [];
    extra.push(...listado("Elementos no mostrados", "no-mostrados", fallas), ...listado("Elementos sin caras", "sin-caras", sinCaras));
  }
  reemplazar(
    sec,
    el("h2", {}, "Información"),
    marco,
    ultimo,
    tablaClaveValor(filas, {}, true),
    m.origen.trae_crs ? el("p", { class: "aviso" }, "El archivo trae un sistema de coordenadas. No se usa hasta que una persona lo declare.") : null,
    ...extra,
    el("h2", {}, "Qué no demuestra"),
    el("ul", {}, ...m.que_no_demuestra.map((t) => el("li", {}, t))),
  );
  return (t) => (punto.textContent = t);
}

export function crearElementos(sec: HTMLElement, elementos: Elementos, elegir: (numero: number) => void, enfocar: () => void) {
  const campo = el("input", { type: "search", id: "buscar-elemento", placeholder: "Nombre, clase o GlobalId" });
  const rotuloCampo = el("label", { for: "buscar-elemento", class: "rotulo-campo" }, "Buscar elemento");
  const resultados = el("ul", { class: "resultados", "aria-label": "Resultados" });
  const cuenta = el("p", { role: "status", class: "oculto" });
  const ficha = el("div", {}, el("p", {}, "Elija un elemento en la escena o búsquelo."));
  const rotulo = (e: Elemento) => `${e.nombre ?? "sin dato"} · ${e.clase_ifc}`;
  campo.addEventListener("input", () => {
    const r = buscar(elementos.lista, campo.value);
    cuenta.textContent = campo.value.trim() ? (r.length === 1 ? "1 resultado" : `${r.length} resultados`) : "";
    reemplazar(resultados, ...r.map((e) => el("li", {}, el("button", { type: "button", onclick: () => elegir(e.numero) }, rotulo(e)))));
  });
  campo.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") resultados.querySelector("button")?.click();
  });
  reemplazar(sec, rotuloCampo, campo, cuenta, resultados, ficha);
  let turno = 0;
  const mostrar = async (numero: number | null): Promise<void> => {
    const t = ++turno;
    const e = numero === null ? undefined : elementos.porNumero(numero);
    if (!e) {
      reemplazar(ficha, el("p", {}, numero === null ? "Elija un elemento en la escena o búsquelo." : "Ese elemento no figura en la tabla."));
      return;
    }
    const props = el("div", {}, el("p", { role: "status" }, "Cargando propiedades…"));
    reemplazar(
      ficha,
      el("h2", {}, e.nombre ?? "sin dato"),
      el("button", { type: "button", onclick: enfocar }, "Enfocar"),
      el("h3", {}, "Identificación"),
      tablaClaveValor([["Clase", e.clase_ifc], ["GlobalId", e.global_id]], {}, true),
      props,
    );
    try {
      const conjuntos = await elementos.propiedades(e.numero);
      if (t === turno) reemplazar(props, ...pintarConjuntos(conjuntos));
    } catch {
      if (t === turno) reemplazar(props, el("p", { role: "alert" }, "No se pudieron cargar las propiedades."), el("button", { type: "button", onclick: () => void mostrar(numero) }, "Reintentar"));
    }
  };
  return { mostrar };
}

function pintarConjuntos(conjuntos: Conjunto[]): Node[] {
  if (!conjuntos.length) return [el("p", {}, "El archivo no trae propiedades para este elemento.")];
  const valor = (p: Conjunto["propiedades"][number]) => {
    if (p.valor === null || p.valor === "") return "sin dato";
    if (typeof p.valor === "boolean") return p.valor ? "Sí" : "No";
    if (typeof p.valor === "number") return `${String(p.valor).replace(".", ",")} ${p.unidad ?? "(unidad no declarada)"}`;
    return p.unidad ? `${p.valor} ${p.unidad}` : p.valor;
  };
  return conjuntos.flatMap((c) => [el("h3", {}, c.nombre), tablaClaveValor(c.propiedades.map((p): [string, string] => [p.nombre, valor(p)]), {}, true)]);
}
