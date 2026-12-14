// Pestañas ARIA (patrón WAI-ARIA APG «Tabs» con activación automática): tablist/tab/tabpanel,
// tabindex itinerante, flechas ←/→, Inicio y Fin. Los paneles inactivos llevan `hidden`.
import { el } from "./dom";
import { icono } from "./iconos";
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
  private ro: ResizeObserver | null = null;
  private ajustando = false;

  constructor(
    private lista: HTMLElement,
    defs: DefPestana[],
    inicial: string,
    private alCambiar: (id: string) => void = () => {},
    /** Se llama cuando cambia el conjunto de pestañas ocultas por falta de ancho. */
    private alAjustar: () => void = () => {},
    /** `desborda`: predicado externo; mientras devuelva true se siguen ocultando pestañas (no activas, desde el final). */
    private opciones?: { desborda?: () => boolean },
  ) {
    this.actualId = inicial;
    for (const d of defs) this.agregar(d, undefined, false);
    this.pintar();
    // C-5: la lista decide qué pestañas caben con >= 4 caracteres; las demás pasan al menú «⋯» del dock
    if (typeof ResizeObserver !== "undefined") {
      // el ajuste cambia la visibilidad de botones observados: se difiere a un frame (y se une si llegan varios avisos) para no provocar «ResizeObserver loop»
      let pendiente = false;
      this.ro = new ResizeObserver(() => {
        if (pendiente) return;
        pendiente = true;
        requestAnimationFrame(() => {
          pendiente = false;
          this.ajustar();
        });
      });
      this.ro.observe(lista);
    }
  }

  /** Pestañas que no caben (con >= 4 caracteres visibles) y están fuera de la tira: se ofrecen en el menú «⋯» con su nombre completo. */
  ocultas(): DefPestana[] {
    return this.defs.filter((d) => this.botones.get(d.id)?.hidden);
  }

  /** Oculta, desde el final y sin tocar la activa, las pestañas necesarias para que ninguna `.pestana-texto` visible quede truncada con menos de 4 caracteres. */
  ajustar(): void {
    if (this.ajustando) return;
    this.ajustando = true;
    try {
      const antes = this.ocultas().map((d) => d.id).join();
      for (const b of this.botones.values()) b.hidden = false;
      if (this.lista.clientWidth > 0) {
        let c: CanvasRenderingContext2D | null = null;
        const pocos = (): boolean =>
          [...this.botones.values()].some((b) => {
            const t = b.querySelector<HTMLElement>(".pestana-texto");
            if (b.hidden || !t) return false;
            if (t.scrollWidth <= t.clientWidth) return false; // completa: sin elipsis
            c ??= document.createElement("canvas").getContext("2d");
            if (!c) return false;
            const s = getComputedStyle(t);
            c.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
            return t.clientWidth < 4 * c.measureText("0").width;
          });
        // candidatas: no activas desde el final; las que llevan ícono de error son las últimas en salir
        const inactivas = this.defs.filter((d) => d.id !== this.actualId).map((d) => d.id).reverse();
        const conError = (id: string): boolean => !!this.botones.get(id)?.querySelector(".pestana-icono-error");
        const candidatas = [...inactivas.filter((id) => !conError(id)), ...inactivas.filter(conError)];
        // el predicado externo (p. ej. cabecera del dock inferior sin ancho) se evalúa tras cada ocultación
        const falta = (): boolean => pocos() || (this.opciones?.desborda?.() ?? false);
        for (const id of candidatas) {
          if (!falta()) break;
          this.botones.get(id)!.hidden = true;
        }
      }
      if (this.ocultas().map((d) => d.id).join() !== antes) this.alAjustar();
    } finally {
      this.ajustando = false;
    }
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
    if (pintar) {
      this.pintar();
      this.ajustar();
    }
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
    this.ajustar();
    return d;
  }

  /** Cambia el texto de una pestaña (p. ej. «Mensajes (2)»); conserva el ancho reservado para el peso 600. Con `conError` antepone un ícono de error (R-5). */
  etiquetar(id: string, texto: string, conError = false): void {
    const b = this.botones.get(id);
    const d = this.defs.find((x) => x.id === id);
    if (!b || !d) return;
    const hayIcono = !!b.querySelector(".pestana-icono-error");
    if (d.etiqueta === texto && hayIcono === conError) return;
    d.etiqueta = texto;
    const t = b.querySelector(".pestana-texto");
    if (t) t.textContent = texto;
    else b.textContent = texto;
    b.dataset.etiqueta = texto;
    if (conError && !hayIcono) b.prepend(icono("error", "pestana-icono-error"));
    else if (!conError && hayIcono) b.querySelector(".pestana-icono-error")?.remove();
    // T1 (7e): nombre accesible explícito; el ícono es decorativo
    if (conError) b.setAttribute("aria-label", `${texto}, con errores sin leer`);
    else b.removeAttribute("aria-label");
    this.ajustar();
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
    this.ajustar(); // la activa nunca queda oculta: si estaba en el menú, desplaza a otra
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
    const vis = this.defs.filter((d) => !this.botones.get(d.id)?.hidden); // las pestañas del menú «⋯» no entran en el recorrido con flechas
    const i = vis.findIndex((d) => d.id === id);
    let j = -1;
    if (e.key === "ArrowRight") j = (i + 1) % vis.length;
    else if (e.key === "ArrowLeft") j = (i - 1 + vis.length) % vis.length;
    else if (e.key === "Home") j = 0;
    else if (e.key === "End") j = vis.length - 1;
    if (j < 0) return;
    e.preventDefault();
    e.stopPropagation();
    this.seleccionar(vis[j].id, true);
  }
}
