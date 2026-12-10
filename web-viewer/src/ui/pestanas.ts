// Pestañas ARIA (patrón WAI-ARIA APG «Tabs» con activación automática): tablist/tab/tabpanel,
// tabindex itinerante, flechas ←/→, Inicio y Fin. Los paneles inactivos llevan `hidden`.
import { el } from "./dom";
import { adjuntarTooltip } from "./tooltip";

export interface DefPestana {
  /** Identificador de la pestaña (p. ej. "capas"). */
  id: string;
  etiqueta: string;
  /** id del elemento `section` que hace de tabpanel. */
  panel: string;
}

export class Pestanas {
  private botones = new Map<string, HTMLButtonElement>();
  private actualId: string;
  private defs: DefPestana[] = [];

  constructor(
    private lista: HTMLElement,
    defs: DefPestana[],
    inicial: string,
    private alCambiar: (id: string) => void = () => {},
  ) {
    this.actualId = inicial;
    for (const d of defs) this.agregar(d, undefined, false);
    this.pintar();
  }

  /** Añade una pestaña (al final o en `indice`); su panel pasa a ser tabpanel de esta lista. */
  agregar(d: DefPestana, indice?: number, pintar = true): void {
    const panel = document.getElementById(d.panel);
    if (!panel) throw new Error(`pestañas: no existe el panel #${d.panel}`);
    const b = el("button", { type: "button", role: "tab", id: `tab-${d.id}`, "aria-controls": d.panel, "data-tab": d.id, "data-etiqueta": d.etiqueta, class: "pestana" }, el("span", { class: "trunc pestana-texto" }, d.etiqueta));
    adjuntarTooltip(b, () => this.defs.find((x) => x.id === d.id)?.etiqueta ?? d.etiqueta, false); // D-13: la etiqueta completa si la pestaña se recorta
    b.addEventListener("click", () => this.seleccionar(d.id));
    b.addEventListener("keydown", (e) => this.alTecla(e, d.id));
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", `tab-${d.id}`);
    this.botones.set(d.id, b);
    const i = indice === undefined ? this.defs.length : Math.min(indice, this.defs.length);
    this.defs.splice(i, 0, d);
    this.lista.insertBefore(b, this.lista.children[i] ?? null);
    if (pintar) this.pintar();
  }

  /** Quita una pestaña (no toca el panel); si era la activa pasa a la primera que quede. */
  quitar(id: string): DefPestana | null {
    const i = this.defs.findIndex((d) => d.id === id);
    if (i < 0) return null;
    const [d] = this.defs.splice(i, 1);
    this.botones.get(id)?.remove();
    this.botones.delete(id);
    if (this.actualId === id) this.actualId = this.defs[0]?.id ?? "";
    this.pintar();
    return d;
  }

  /** Cambia el texto de una pestaña (p. ej. «Mensajes (2)»); conserva el ancho reservado para el peso 600. */
  etiquetar(id: string, texto: string): void {
    const b = this.botones.get(id);
    const d = this.defs.find((x) => x.id === id);
    if (!b || !d || d.etiqueta === texto) return;
    d.etiqueta = texto;
    const t = b.querySelector(".pestana-texto");
    if (t) t.textContent = texto;
    else b.textContent = texto;
    b.dataset.etiqueta = texto;
  }

  tiene(id: string): boolean {
    return this.botones.has(id);
  }

  etiquetas(): Array<{ id: string; etiqueta: string }> {
    return this.defs.map((d) => ({ id: d.id, etiqueta: d.etiqueta }));
  }

  ids(): string[] {
    return this.defs.map((d) => d.id);
  }

  get actual(): string {
    return this.actualId;
  }

  seleccionar(id: string, enfocar = false): void {
    if (!this.botones.has(id)) return;
    const cambio = id !== this.actualId;
    this.actualId = id;
    this.pintar();
    if (enfocar) this.botones.get(id)!.focus();
    if (cambio) this.alCambiar(id);
  }

  private pintar(): void {
    for (const d of this.defs) {
      const activa = d.id === this.actualId;
      const b = this.botones.get(d.id)!;
      b.setAttribute("aria-selected", String(activa));
      b.tabIndex = activa ? 0 : -1;
      document.getElementById(d.panel)!.hidden = !activa;
    }
  }

  private alTecla(e: KeyboardEvent, id: string): void {
    const i = this.defs.findIndex((d) => d.id === id);
    let j = -1;
    if (e.key === "ArrowRight") j = (i + 1) % this.defs.length;
    else if (e.key === "ArrowLeft") j = (i - 1 + this.defs.length) % this.defs.length;
    else if (e.key === "Home") j = 0;
    else if (e.key === "End") j = this.defs.length - 1;
    if (j < 0) return;
    e.preventDefault();
    e.stopPropagation();
    this.seleccionar(this.defs[j].id, true);
  }
}
