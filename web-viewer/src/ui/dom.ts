// Construcción de DOM segura: todo texto entra por nodos de texto (textContent), nunca por innerHTML.
// Los datos del modelo (propiedades, etiquetas, notas del usuario) son datos, no marcado.
export type Hijo = Node | string | number | null | undefined | false;
export type Atributo = string | number | boolean | null | undefined | ((ev: Event) => void);
export type Atributos = Record<string, Atributo>;

/** Crea un elemento. Los atributos con valor función se registran como eventos (`onclick` → «click»). */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, atributos: Atributos = {}, ...hijos: Hijo[]): HTMLElementTagNameMap[K] {
  const nodo = document.createElement(tag);
  for (const [k, v] of Object.entries(atributos)) {
    if (v === null || v === undefined || v === false) continue;
    if (typeof v === "function") nodo.addEventListener(k.replace(/^on/, ""), v);
    else if (k === "class") nodo.className = String(v);
    else nodo.setAttribute(k, v === true ? "" : String(v));
  }
  agregar(nodo, ...hijos);
  return nodo;
}

export function agregar(padre: Node, ...hijos: Hijo[]): void {
  for (const h of hijos) {
    if (h === null || h === undefined || h === false) continue;
    padre.appendChild(typeof h === "object" ? h : document.createTextNode(String(h)));
  }
}

/** Reemplaza todo el contenido de `padre` por `hijos`. */
export function reemplazar(padre: Element, ...hijos: Hijo[]): void {
  padre.replaceChildren();
  agregar(padre, ...hijos);
}

/** Tabla de dos columnas (clave, valor) con textContent. `mono` marca la columna de valores con la clase `.mono`. */
export function tablaClaveValor(filas: Array<[string, string]>, atributos: Atributos = {}, mono = false): HTMLTableElement {
  const t = el("table", { class: "props", ...atributos });
  const cuerpo = el("tbody");
  for (const [k, v] of filas) cuerpo.appendChild(el("tr", {}, el("td", {}, k), el("td", mono ? { class: "mono" } : {}, v)));
  t.appendChild(cuerpo);
  return t;
}

/** Escapa texto para usarlo dentro de una plantilla HTML heredada (solo donde aún se usa innerHTML). */
export function escaparHtml(s: string): string {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}
