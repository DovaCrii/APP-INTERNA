// Panel «Estructura»: árbol ARIA (role=tree, filas planas con aria-level) con búsqueda y sincronía con la selección 3D.
import { el, reemplazar } from "../ui/dom";
import {
  ancestrosDe,
  construirArbol,
  filasVisibles,
  filtrarArbol,
  hojasDe,
  type CapaArbol,
  type ElementoArbol,
  type NodoArbol,
} from "./arbol";

export class PanelEstructura {
  private raiz: NodoArbol[] = [];
  private datos = new Map<string, ElementoArbol>();
  private colapsados = new Set<string>();
  private texto = "";
  private seleccion = new Set<string>();
  private foco: string | null = null;
  private lista!: HTMLElement;
  private estado!: HTMLElement;
  private buscador!: HTMLInputElement;
  private error!: HTMLElement;

  constructor(
    private contenedor: HTMLElement,
    /** Se invoca con el jej_id de la hoja activada (clic, Enter o Espacio). */
    private alElegir: (jej_id: string) => void,
  ) {}

  /** Reconstruye el panel. Con jej_id duplicado muestra un error visible (role=alert) y ningún árbol. */
  mostrar(elementos: readonly ElementoArbol[], capas: readonly CapaArbol[]): { ok: boolean; filas: number; error?: string } {
    this.datos = new Map(elementos.map((e) => [e.jej_id, e]));
    this.colapsados.clear();
    this.texto = "";
    this.foco = null;
    this.buscador = el("input", { type: "text", id: "estructura-buscar", "aria-label": "Buscar en la estructura (jej_id, tipo o descripción)", placeholder: "Buscar…", autocomplete: "off" });
    this.buscador.addEventListener("input", () => {
      this.texto = this.buscador.value;
      this.pintarLista();
    });
    this.estado = el("p", { id: "estructura-estado", role: "status" });
    this.error = el("p", { id: "estructura-error", role: "alert", class: "error-texto" });
    this.lista = el("ul", { id: "estructura-arbol", role: "tree", "aria-label": "Estructura por capa, grupo y elemento" });
    reemplazar(this.contenedor, el("h2", {}, "Estructura"), this.buscador, this.estado, this.error, this.lista);
    const r = construirArbol(elementos, capas);
    if (!r.ok) {
      this.raiz = [];
      this.buscador.disabled = true;
      this.error.textContent = `Error de datos: ${r.error}. No se muestra la estructura.`;
      this.estado.textContent = "Estructura no disponible (0 filas).";
      return { ok: false, filas: 0, error: r.error };
    }
    this.raiz = r.raiz;
    this.pintarLista();
    return { ok: true, filas: this.lista.querySelectorAll('[role="treeitem"]').length };
  }

  /** Marca como seleccionadas las hojas de `ids`, expande sus ancestros y las trae a la vista. */
  sincronizar(ids: readonly string[]): void {
    this.seleccion = new Set(ids);
    if (!this.raiz.length) return;
    for (const id of ids) for (const a of ancestrosDe(this.raiz, id)) this.colapsados.delete(a);
    if (this.texto && ids.length && !hojasDe(this.visibleRaiz()).includes(ids[0])) {
      this.texto = "";
      this.buscador.value = "";
    }
    this.pintarLista();
    const primera = this.lista.querySelector<HTMLElement>('[role="treeitem"][aria-selected="true"]');
    primera?.scrollIntoView?.({ block: "nearest" });
  }

  private visibleRaiz(): NodoArbol[] {
    return filtrarArbol(this.raiz, this.texto, this.datos);
  }

  private pintarLista(): void {
    const raiz = this.visibleRaiz();
    const filas = filasVisibles(raiz, this.colapsados, this.texto.trim() !== "");
    const hojas = hojasDe(raiz).length;
    if (!this.foco || !filas.some((f) => f.nodo.id === this.foco)) this.foco = filas[0]?.nodo.id ?? null;
    const items = filas.map((f, i) => {
      const n = f.nodo;
      const hermanos = filas.filter((x) => x.padre === f.padre);
      const sel = n.tipo === "elemento" && this.seleccion.has(n.jej_id!);
      const li = el(
        "li",
        {
          role: "treeitem",
          "data-nodo": n.id,
          "data-tipo": n.tipo,
          "aria-level": f.nivel,
          "aria-posinset": hermanos.indexOf(f) + 1,
          "aria-setsize": hermanos.length,
          "aria-expanded": f.expandido === null ? null : String(f.expandido),
          "aria-selected": String(sel),
          "aria-label": n.tipo === "elemento" ? n.etiqueta : `${n.etiqueta} (${n.hojas} elementos)`,
          tabindex: n.id === this.foco ? "0" : "-1",
          class: "arbol-fila",
          style: `padding-left: calc(var(--esp-3) * ${f.nivel - 1} + var(--esp-2))`,
        },
        f.expandido === null ? el("span", { class: "arbol-marca", "aria-hidden": "true" }, "·") : el("span", { class: "arbol-marca", "aria-hidden": "true" }, f.expandido ? "▾" : "▸"),
        el("span", { class: "arbol-texto" }, n.etiqueta),
        n.tipo === "elemento" ? el("span", { class: "arbol-meta" }, ` ${this.datos.get(n.jej_id!)?.tipo ?? ""}`) : el("span", { class: "arbol-meta" }, ` (${n.hojas})`),
      );
      li.addEventListener("click", () => this.activar(f.nodo));
      li.addEventListener("keydown", (e) => this.alTecla(e, filas, i));
      return li;
    });
    reemplazar(this.lista, ...items);
    this.estado.textContent = this.texto.trim()
      ? hojas === 0
        ? `Sin coincidencias para «${this.texto.trim()}» (0 filas).`
        : `${hojas} elementos coinciden con «${this.texto.trim()}» (${filas.length} filas).`
      : `${hojas} elementos en ${raiz.length} capas.`;
  }

  private activar(n: NodoArbol): void {
    this.foco = n.id;
    if (n.tipo === "elemento") {
      this.alElegir(n.jej_id!);
      return;
    }
    if (this.colapsados.has(n.id)) this.colapsados.delete(n.id);
    else this.colapsados.add(n.id);
    this.pintarLista();
    this.enfocar(n.id);
  }

  private enfocar(id: string): void {
    this.foco = id;
    for (const li of this.lista.querySelectorAll<HTMLElement>('[role="treeitem"]')) {
      li.tabIndex = li.dataset.nodo === id ? 0 : -1;
      if (li.dataset.nodo === id) li.focus();
    }
  }

  private alTecla(e: KeyboardEvent, filas: ReturnType<typeof filasVisibles>, i: number): void {
    const f = filas[i];
    const ir = (j: number) => {
      if (j >= 0 && j < filas.length) this.enfocar(filas[j].nodo.id);
    };
    switch (e.key) {
      case "ArrowDown": ir(i + 1); break;
      case "ArrowUp": ir(i - 1); break;
      case "Home": ir(0); break;
      case "End": ir(filas.length - 1); break;
      case "ArrowRight":
        if (f.expandido === false) this.activar(f.nodo);
        else if (f.expandido) ir(i + 1);
        break;
      case "ArrowLeft":
        if (f.expandido) this.activar(f.nodo);
        else if (f.padre) ir(filas.findIndex((x) => x.nodo.id === f.padre));
        break;
      case "Enter":
      case " ":
        this.activar(f.nodo);
        break;
      default:
        return;
    }
    e.preventDefault();
    e.stopPropagation();
  }
}
