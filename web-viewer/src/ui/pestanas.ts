// Pestañas ARIA (patrón WAI-ARIA APG «Tabs» con activación automática): tablist/tab/tabpanel,
// tabindex itinerante, flechas ←/→, Inicio y Fin. Los paneles inactivos llevan `hidden`.
import { el } from "./dom";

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

  constructor(
    private lista: HTMLElement,
    private defs: DefPestana[],
    inicial: string,
    private alCambiar: (id: string) => void = () => {},
  ) {
    this.actualId = inicial;
    for (const d of defs) {
      const panel = document.getElementById(d.panel);
      if (!panel) throw new Error(`pestañas: no existe el panel #${d.panel}`);
      const b = el("button", { type: "button", role: "tab", id: `tab-${d.id}`, "aria-controls": d.panel, "data-tab": d.id, "data-etiqueta": d.etiqueta, class: "pestana" }, d.etiqueta);
      b.addEventListener("click", () => this.seleccionar(d.id));
      b.addEventListener("keydown", (e) => this.alTecla(e, d.id));
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", `tab-${d.id}`);
      this.botones.set(d.id, b);
      lista.appendChild(b);
    }
    this.pintar();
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
