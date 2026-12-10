// Rejilla de propiedades (v3 T9): categorías <details> abiertas, tabla de 3 columnas nombre / valor / unidad, «sin dato» literal, ID y GUID truncados al
// medio con tooltip y botón para copiar el jej_id. La unidad sale del sufijo del nombre (_m, _mm, _pct) y nunca se inventa. Todo texto por textContent.
import type { ElementoModelo } from "../models/glb";
import { el, type Hijo } from "./dom";
import { adjuntarTooltip } from "./tooltip";
import { sinDato } from "./estado";
import { formatoEsCL } from "./formato";
import { idTruncado } from "./truncar";

const UNIDADES: Array<[RegExp, string]> = [
  [/_mm$/, "mm"],
  [/_m$/, "m"],
  [/_pct$/, "%"],
];

export function unidadDe(nombre: string): string {
  return UNIDADES.find(([re]) => re.test(nombre))?.[1] ?? "";
}

/** Texto de un valor: números en es-CL (enteros sin decimales, el resto con 3), listas separadas por coma, ausente → null. */
export function textoValor(v: unknown): string | null {
  if (v === null || v === undefined || v === "") return null;
  if (typeof v === "number") return formatoEsCL(v, Number.isInteger(v) ? 0 : 3);
  if (Array.isArray(v)) return v.length ? v.map((x) => (typeof x === "number" ? formatoEsCL(x, Number.isInteger(x) ? 0 : 3) : String(x))).join(", ") : null;
  return String(v);
}

const esNumerico = (v: unknown): boolean => typeof v === "number" || (Array.isArray(v) && v.length > 0 && v.every((x) => typeof x === "number"));

interface Fila {
  nombre: string;
  valor: unknown;
  /** Se muestra como identificador truncado al medio (jej_id, GUID, SHA). */
  id?: boolean;
}

function tabla(filas: Fila[], etiqueta: string): HTMLTableElement {
  const cuerpo = el("tbody");
  for (const f of filas) {
    const t = textoValor(f.valor);
    const celda: Hijo = t === null ? sinDato() : f.id ? idTruncado(t) : t;
    cuerpo.append(
      el(
        "tr",
        {},
        el("th", { scope: "row", class: "prop-nombre" }, f.nombre),
        el("td", { class: `prop-valor${esNumerico(f.valor) ? " num" : ""}` }, celda),
        el("td", { class: "prop-unidad" }, t === null ? "" : unidadDe(f.nombre)),
      ),
    );
  }
  return el(
    "table",
    { class: "rejilla-prop", "aria-label": etiqueta },
    el("colgroup", {}, el("col", { class: "c-nombre" }), el("col", { class: "c-valor" }), el("col", { class: "c-unidad" })),
    cuerpo,
  );
}

function categoria(titulo: string, filas: Fila[]): HTMLElement {
  return el("details", { class: "categoria", open: true, "data-categoria": titulo.toLowerCase() }, el("summary", {}, titulo), tabla(filas, titulo));
}

export interface AccionesProp {
  copiar(texto: string): Promise<boolean>;
}

/** Contenido completo del panel Propiedades para un elemento (o el estado vacío). `#prop-id` y el texto de las propiedades se conservan para las pruebas. */
export function contenidoPropiedades(e: ElementoModelo | null, seleccion: readonly string[], acc: AccionesProp): Hijo[] {
  if (!e) return [el("h2", { class: "solo-lectores" }, "Propiedades"), el("p", {}, "Haz clic en una pieza.")];
  const estado = el("span", { id: "prop-copia", class: "solo-lectores", role: "status" });
  const copiar = el("button", { type: "button", id: "prop-copiar", "aria-label": "Copiar jej_id" }, "Copiar");
  copiar.addEventListener("click", async () => {
    estado.textContent = (await acc.copiar(e.jej_id)) ? "jej_id copiado" : "No se pudo copiar";
    copiar.textContent = estado.textContent === "jej_id copiado" ? "Copiado" : "Copiar";
    setTimeout(() => (copiar.textContent = "Copiar"), 1500);
  });
  const identidad: Fila[] = [
    { nombre: "tipo", valor: e.tipo },
    { nombre: "capa", valor: e.capa },
    { nombre: "nodo GLB (etiqueta)", valor: e.nodo },
    { nombre: "ifc_guid", valor: e.ifc_guid, id: true },
  ];
  const atributos: Fila[] = Object.entries(e.props)
    .filter(([k]) => k !== "grupo")
    .map(([nombre, valor]) => ({ nombre, valor }));
  const desc = e.desc ? el("p", { class: "prop-desc", id: "prop-desc" }, e.desc) : null;
  if (desc) adjuntarTooltip(desc, e.desc, false); // la descripción se recorta a 2 líneas; el texto completo sale en el tooltip y queda en el DOM
  return [
    el("h2", { class: "solo-lectores" }, "Propiedades"),
    el("p", { class: "prop-tipo", id: "prop-tipo" }, e.tipo),
    el("p", { class: "prop-cabecera" }, el("b", { id: "prop-id" }, idTruncado(e.jej_id)), " ", copiar, estado),
    desc,
    categoria("Identidad", identidad),
    atributos.length ? categoria("Atributos", atributos) : null,
    seleccion.length > 1 ? el("p", {}, `Grupo: ${seleccion.join(", ")}`) : null,
  ];
}
