// Panel «Tabla» del dock inferior (v3 T10): tabla de elementos con orden por columna (aria-sort), filtro con conteo «n de N», estado vacío y sincronía
// fila ↔ selección 3D. Reconstruye solo el cuerpo al filtrar u ordenar. Todo texto por textContent.
import { el, reemplazar } from "../ui/dom";
import { idTruncado } from "../ui/truncar";
import { COLUMNAS, filtrar, ordenar, siguienteSentido, type ClaveOrden, type FilaTabla, type Sentido } from "./orden";

export class PanelTabla {
  private filas: FilaTabla[] = [];
  private texto = "";
  private clave: ClaveOrden = "jej_id";
  private sentido: Sentido = "none";
  private seleccion = new Set<string>();
  private cuerpo!: HTMLElement;
  private conteo!: HTMLElement;
  private cabeceras = new Map<ClaveOrden, HTMLElement>();
  private filtro!: HTMLInputElement;

  constructor(
    private contenedor: HTMLElement,
    /** Se invoca con el jej_id de la fila elegida (clic o Enter en su botón). */
    private alElegir: (jej_id: string) => void,
  ) {}

  mostrar(filas: readonly FilaTabla[]): void {
    this.filas = filas.map((f) => ({ jej_id: f.jej_id, tipo: f.tipo, capa: f.capa, desc: f.desc ?? "" }));
    this.texto = "";
    this.clave = "jej_id";
    this.sentido = "none";
    this.filtro = el("input", { type: "search", id: "tabla-filtro", "aria-label": "Filtrar elementos (jej_id, tipo, capa o descripción)", placeholder: "Filtrar…", autocomplete: "off" });
    this.filtro.addEventListener("input", () => {
      this.texto = this.filtro.value;
      this.pintarCuerpo();
    });
    this.conteo = el("p", { id: "tabla-conteo", role: "status", class: "tabla-conteo" });
    this.cuerpo = el("tbody");
    this.cabeceras.clear();
    const tr = el("tr", {});
    for (const c of COLUMNAS) {
      const boton = el("button", { type: "button", class: "orden-col", "data-orden": c.clave }, c.titulo);
      boton.addEventListener("click", () => this.ordenarPor(c.clave));
      const th = el("th", { scope: "col", "aria-sort": "none" }, boton);
      this.cabeceras.set(c.clave, th);
      tr.append(th);
    }
    const tabla = el("table", { id: "tabla-elementos", class: "tabla-datos" }, el("caption", { class: "solo-lectores" }, "Elementos del modelo"), el("thead", {}, tr), this.cuerpo);
    reemplazar(this.contenedor, el("h2", { class: "solo-lectores" }, "Tabla"), el("div", { class: "fila tabla-barra" }, this.filtro, this.conteo), el("div", { class: "tabla-scroll" }, tabla));
    this.pintarCuerpo();
  }

  private ordenarPor(clave: ClaveOrden): void {
    this.sentido = clave === this.clave ? siguienteSentido(this.sentido) : "ascending";
    this.clave = clave;
    this.pintarCuerpo();
  }

  /** Marca las filas de la selección 3D (aria-current). */
  sincronizar(ids: readonly string[]): void {
    this.seleccion = new Set(ids);
    this.marcar();
  }

  private marcar(): void {
    if (!this.cuerpo) return;
    for (const tr of this.cuerpo.querySelectorAll<HTMLElement>("tr[data-id]")) {
      if (this.seleccion.has(tr.dataset.id!)) tr.setAttribute("aria-current", "true");
      else tr.removeAttribute("aria-current");
    }
  }

  private pintarCuerpo(): void {
    if (!this.cuerpo) return;
    for (const [k, th] of this.cabeceras) th.setAttribute("aria-sort", k === this.clave ? this.sentido : "none");
    const visibles = ordenar(filtrar(this.filas, this.texto), this.clave, this.sentido);
    this.conteo.textContent = `${visibles.length} de ${this.filas.length}`;
    if (!visibles.length) {
      const limpiar = el("button", { type: "button", id: "tabla-limpiar" }, "Quitar filtro");
      limpiar.addEventListener("click", () => {
        this.filtro.value = "";
        this.texto = "";
        this.pintarCuerpo();
        this.filtro.focus();
      });
      reemplazar(this.cuerpo, el("tr", { class: "tabla-vacia" }, el("td", { colspan: COLUMNAS.length }, `Ningún elemento coincide con «${this.texto.trim()}» (0 de ${this.filas.length}). `, limpiar)));
      return;
    }
    reemplazar(
      this.cuerpo,
      ...visibles.map((f) => {
        const boton = el("button", { type: "button", class: "enlace-fila", "data-elegir": f.jej_id }, idTruncado(f.jej_id));
        boton.addEventListener("click", () => this.alElegir(f.jej_id));
        const fila = el("tr", { "data-id": f.jej_id }, el("td", {}, boton), el("td", {}, f.tipo), el("td", {}, f.capa), el("td", {}, f.desc));
        fila.addEventListener("click", (ev) => {
          if (ev.target === fila || (ev.target as HTMLElement).tagName === "TD") this.alElegir(f.jej_id);
        });
        return fila;
      }),
    );
    this.marcar();
  }
}
