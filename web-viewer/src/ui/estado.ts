// Estados del visor v3 (T-t3): siempre ícono + palabra, nunca solo color. Error, Advertencia, Correcto, Información y FIXTURE (neutro,
// borde discontinuo, ícono matraz) más el literal «sin dato» (nunca vacío ni «—» solo). Todo texto entra por textContent (dom.ts).
import { el, reemplazar, type Atributos, type Hijo } from "./dom";
import { SIN_DATO } from "./formato";
import { icono, type NombreIcono } from "./iconos";

export type TipoEstado = "error" | "aviso" | "ok" | "info" | "fixture";

export const PALABRA: Record<TipoEstado, string> = { error: "Error", aviso: "Advertencia", ok: "Correcto", info: "Información", fixture: "FIXTURE" };
const ICONO: Record<TipoEstado, NombreIcono> = { error: "error", aviso: "aviso", ok: "ok", info: "info", fixture: "fixture" };

export { SIN_DATO } from "./formato";

export interface OpcionesEstado {
  /** Palabra visible; por defecto la del tipo. Con "" el propio texto ya la contiene (p. ej. «Georreferencia NO validada»). */
  palabra?: string;
  /** Clases extra (compatibilidad con selectores existentes). */
  clase?: string;
}

function contenido(tipo: TipoEstado, texto: Hijo, o: OpcionesEstado): Hijo[] {
  const palabra = o.palabra ?? PALABRA[tipo];
  return [icono(ICONO[tipo]), palabra ? el("span", { class: "estado-palabra" }, palabra) : null, texto === undefined || texto === null || texto === "" ? null : texto];
}

/** Insignia en línea (barra de estado, tablas): ícono + palabra + texto opcional. */
export function insignia(tipo: TipoEstado, texto: Hijo = "", atributos: Atributos = {}, o: OpcionesEstado = {}): HTMLElement {
  return el("span", { ...atributos, class: `estado estado-${tipo}${o.clase ? ` ${o.clase}` : ""}` }, ...contenido(tipo, texto, o).flatMap((h, i) => (i ? [" ", h] : [h])));
}

/** Rellena un párrafo existente como mensaje de estado; con texto vacío lo deja vacío (CSS lo oculta con :empty). */
export function rellenarMensaje(nodo: HTMLElement, tipo: TipoEstado, texto: string, o: OpcionesEstado = {}): void {
  nodo.className = `estado-msg estado-${tipo}${o.clase ? ` ${o.clase}` : ""}`;
  if (!texto) nodo.replaceChildren();
  else reemplazar(nodo, ...contenido(tipo, texto, o).flatMap((h, i) => (i ? [" ", h] : [h])));
}

/** Mensaje en bloque (párrafo) con ícono + palabra + texto; vacío si no hay texto. */
export function mensajeEstado(tipo: TipoEstado, texto: string, atributos: Atributos = {}, o: OpcionesEstado = {}): HTMLParagraphElement {
  const p = el("p", atributos);
  rellenarMensaje(p, tipo, texto, o);
  return p;
}

/** Valor ausente: el literal «sin dato», nunca vacío ni un guion solo. */
export function sinDato(atributos: Atributos = {}): HTMLElement {
  return el("span", { ...atributos, class: "sin-dato" }, SIN_DATO);
}
