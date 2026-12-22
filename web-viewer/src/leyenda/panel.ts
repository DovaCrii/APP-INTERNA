// Panel «Leyenda» (pestaña derecha): coloreo por atributo (selector + leyenda numérica/categórica con conteos y «sin dato»)
// y comparación C1 (encabezado con tolerancia y fuente, leyenda con símbolos y conteos, tabla vinculada, «qué no demuestra»).
// Solo renderiza un modelo de vista; el estado vive en App.
import { el, reemplazar } from "../ui/dom";
import { mensajeEstado } from "../ui/estado";
import { formatoNumero, type Clasificacion, type DefAtributo } from "../color/coloreo";
import { CATEGORIAS, NOMBRE, SIMBOLO, TOKEN, type Categoria, type ComparacionC1, type FilaC1 } from "../comparar/c1";

export interface VMColoreo {
  atributos: DefAtributo[];
  actual: string | null;
  clasif: Clasificacion | null;
}

export interface VMFilaCmp {
  fila: FilaC1;
  /** jej_id de los elementos 3D que representan esta fila (en el modelo cargado). */
  elementos3d: string[];
  seleccionada: boolean;
}

export interface VMComparacion {
  estado: "inactiva" | "activa" | "error" | "no-evaluada";
  /** Cómo se evaluó la comparación (vínculo o mismo CRS); vacío si es el mismo marco. */
  nota?: string;
  errores: string[];
  c: ComparacionC1 | null;
  /** Lado al que corresponde el modelo cargado (según el SHA del route-model) o null si no es ni A ni B. */
  lado: "A" | "B" | null;
  versionActual: number;
  filas: VMFilaCmp[];
  verSinCambio: boolean;
  /** Elementos 3D coloreados / total en el modelo cargado. */
  coloreados: number;
  totalElementos: number;
}

export interface CallbacksLeyenda {
  alElegirAtributo: (clave: string | null) => void;
  alComparar: () => void;
  alElegirFila: (idFila: string) => void;
  alVerSinCambio: (ver: boolean) => void;
  alVerLado: (lado: "A" | "B") => void;
}

const COLOR_CAT = (i: number) => `var(--cat-${i + 1})`;

/** Clase CSS del patrón de una categoría (0..7 → patron-1..8; el resto, «sin dato»): el color nunca es la única señal. */
export function claseDePatron(indice: number | "sin-dato"): string {
  return indice === "sin-dato" ? "patron-sin-dato" : `patron-${(indice % 8) + 1}`;
}

function muestra(color: string, patron?: string): HTMLElement {
  const m = el("span", { class: `muestra${patron ? " " + patron : ""}`, "aria-hidden": "true" });
  m.style.setProperty("background-color", color);
  return m;
}

function fila(color: string, texto: string, n: number | string, extra = "", patron?: string): HTMLElement {
  return el("li", { class: "leyenda-fila" }, muestra(color, patron), el("span", { class: "leyenda-texto" }, texto), el("span", { class: "leyenda-n mono" }, `n = ${n}${extra}`));
}

export class PanelLeyenda {
  constructor(
    private cont: HTMLElement,
    private cb: CallbacksLeyenda,
  ) {}

  render(col: VMColoreo, cmp: VMComparacion): void {
    const previo = document.activeElement instanceof HTMLElement && this.cont.contains(document.activeElement) ? document.activeElement.id : "";
    reemplazar(this.cont, el("h2", { class: "solo-lectores" }, "Leyenda"), this.coloreo(col), this.comparacion(cmp));
    if (previo) document.getElementById(previo)?.focus();
  }

  private coloreo(col: VMColoreo): HTMLElement {
    const sel = el("select", { id: "sel-atributo", "aria-label": "Colorear por atributo" });
    sel.appendChild(el("option", { value: "" }, "— sin coloreo —"));
    for (const a of col.atributos) {
      const o = el("option", { value: a.clave }, `${a.etiqueta}${a.unidad ? ` (${a.unidad})` : ""}`);
      if (a.clave === col.actual) o.selected = true;
      sel.appendChild(o);
    }
    sel.addEventListener("change", () => this.cb.alElegirAtributo(sel.value === "" ? null : sel.value));
    const bloque = el("section", { class: "bloque", "aria-label": "Coloreo por atributo" }, el("h3", { class: "sec-titulo" }, "Coloreo por atributo"), el("div", { class: "fila" }, el("label", {}, "Colorear por ", sel)));
    const k = col.clasif;
    if (!k) {
      bloque.appendChild(el("p", { id: "leyenda-estado" }, "Sin coloreo: cada capa conserva su color."));
      return bloque;
    }
    const unidad = k.unidad ? ` (${k.unidad})` : "";
    const titulo = k.tipo === "numerica" ? `Atributo numérico${unidad}: clases por cuantiles de los datos visibles.` : k.tipo === "categorica" ? "Atributo categórico: un color por valor." : "El atributo no existe en este modelo: todo queda «sin dato».";
    bloque.appendChild(el("p", { id: "leyenda-estado", role: "status" }, `Coloreo: ${k.clave}. ${titulo}`));
    const lista = el("ul", { class: "leyenda-lista", id: "leyenda-clases", "aria-label": `Leyenda de ${k.clave}` });
    for (const c of k.clases) lista.appendChild(fila(COLOR_CAT(c.indice), c.etiqueta, c.n, "", claseDePatron(c.indice)));
    lista.appendChild(fila("var(--cat-sin-dato)", "sin dato", k.sinDato, "", claseDePatron("sin-dato")));
    bloque.appendChild(lista);
    bloque.appendChild(el("p", { class: "nota" }, `${k.total} elementos visibles considerados.`));
    return bloque;
  }

  private comparacion(v: VMComparacion): HTMLElement {
    const boton = el("button", { type: "button", id: "btn-comparar", "aria-pressed": String(v.estado === "activa" || v.estado === "no-evaluada") }, "Comparar A/B");
    boton.addEventListener("click", () => this.cb.alComparar());
    const bloque = el("section", { class: "bloque", "aria-label": "Comparación C1" }, el("h3", { class: "sec-titulo" }, "Comparación C1 (diseño contra diseño)"), el("div", { class: "fila" }, boton));
    if (v.estado === "error") {
      bloque.appendChild(mensajeEstado("error", "Comparación rechazada (no se aplicó nada):", { id: "cmp-error", role: "alert" }));
      bloque.appendChild(el("ul", { class: "lista" }, ...v.errores.map((e) => el("li", {}, e))));
      return bloque;
    }
    if (v.estado === "no-evaluada") {
      bloque.appendChild(el("p", { id: "cmp-estado", role: "status" }, "No evaluado: marcos distintos"));
      if (v.nota) bloque.appendChild(el("p", { id: "cmp-marcos", class: "nota" }, v.nota));
      return bloque;
    }
    if (v.estado === "inactiva" || !v.c) {
      bloque.appendChild(el("p", { id: "cmp-estado" }, "Comparación apagada. «Comparar A/B» colorea el modelo según los cambios entre dos versiones de diseño."));
      return bloque;
    }
    const c = v.c;
    const tol = c.tolerancias.c1_tol_pos_mm;
    const a = c.entradas.a.etiqueta;
    const b = c.entradas.b.etiqueta;
    bloque.appendChild(
      el("p", { id: "cmp-encabezado", class: "encabezado-cmp" }, `A: ${a} ↔ B: ${b} · tolerancia de posición ${tol.valor} ${tol.unidad} (fuente: ${tol.fuente})`),
    );
    if (v.nota) bloque.appendChild(el("p", { id: "cmp-nota", class: "nota" }, v.nota));
    if (tol.fuente === "FIXTURE") bloque.appendChild(el("p", { class: "nota" }, "La tolerancia es un valor sintético FIXTURE, pendiente de validar por el usuario."));
    const lado = v.lado
      ? `Vista actual: v${v.versionActual} = lado ${v.lado}. ${v.coloreados} de ${v.totalElementos} elementos 3D coloreados.`
      : `Vista actual: v${v.versionActual} no es ni A ni B: no se colorea (todo en «sin cambio / sin comparación»).`;
    bloque.appendChild(el("p", { id: "cmp-lado", role: "status" }, lado));
    const sw = el("div", { class: "fila" });
    for (const l of ["A", "B"] as const) {
      const bt = el("button", { type: "button", "data-lado": l, "aria-pressed": String(v.lado === l) }, `Ver ${l} (${l === "A" ? a : b})`);
      bt.addEventListener("click", () => this.cb.alVerLado(l));
      sw.appendChild(bt);
    }
    bloque.appendChild(sw);

    const cuenta: Record<Categoria, number> = { AGREGADO: 0, QUITADO: 0, DESPLAZADO: 0, MODIFICADO: 0, SIN_CAMBIO: 0 };
    for (const f of c.resultados) cuenta[f.categoria]++;
    const lista = el("ul", { class: "leyenda-lista", id: "cmp-leyenda", "aria-label": "Leyenda de la comparación" });
    for (const k of CATEGORIAS) {
      const li = el("li", { class: "leyenda-fila", "data-cat": k }, muestra(`var(--${TOKEN[k]})`), el("span", { class: "simbolo", "aria-hidden": "true" }, SIMBOLO[k]), el("span", { class: "leyenda-texto" }, NOMBRE[k]), el("span", { class: "leyenda-n mono" }, `n = ${cuenta[k]}`));
      lista.appendChild(li);
    }
    bloque.appendChild(lista);

    const ver = el("input", { type: "checkbox", id: "cmp-ver-sin-cambio" });
    ver.checked = v.verSinCambio;
    ver.addEventListener("change", () => this.cb.alVerSinCambio(ver.checked));
    bloque.appendChild(el("label", { class: "fila" }, ver, ` Mostrar los ${cuenta.SIN_CAMBIO} sin cambio`));

    const filas = v.filas.filter((r) => v.verSinCambio || r.fila.categoria !== "SIN_CAMBIO");
    const tabla = el("table", { class: "props", id: "cmp-tabla" });
    tabla.appendChild(el("caption", { class: "solo-lectores" }, "Elementos comparados"));
    tabla.appendChild(el("thead", {}, el("tr", {}, ...["Cambio", "Elemento", "Detalle"].map((t) => el("th", { scope: "col" }, t)))));
    const cuerpo = el("tbody");
    for (const r of filas) {
      const f = r.fila;
      const base = f.categoria === "DESPLAZADO" ? `${formatoNumero(f.desplazamiento_mm ?? 0)} mm` : f.cambios_atributos.length ? f.cambios_atributos.join(", ") : "—";
      const detalle = r.elementos3d.length ? base : `${base} · sin pieza 3D`;
      const btn = el("button", { type: "button", "data-fila": f.elemento_id, "aria-label": `Seleccionar ${f.elemento_id} (${NOMBRE[f.categoria]})`, disabled: r.elementos3d.length === 0 }, f.elemento_id);
      btn.addEventListener("click", () => this.cb.alElegirFila(f.elemento_id));
      cuerpo.appendChild(
        el(
          "tr",
          { "data-cat": f.categoria, "aria-current": r.seleccionada ? "true" : null },
          el("td", {}, `${SIMBOLO[f.categoria]} ${NOMBRE[f.categoria]}`),
          el("td", {}, btn),
          el("td", { class: "mono" }, detalle),
        ),
      );
    }
    tabla.appendChild(cuerpo);
    bloque.appendChild(tabla);
    bloque.appendChild(el("h3", { class: "sec-titulo" }, "Qué NO demuestra esta comparación"));
    bloque.appendChild(el("ul", { class: "lista", id: "cmp-no-demuestra" }, ...c.que_no_demuestra.map((t) => el("li", {}, t))));
    return bloque;
  }
}
