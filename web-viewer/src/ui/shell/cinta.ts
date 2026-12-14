// Cinta del visor v3 (T7): 7 pestañas (APG Tabs, activación automática) y una banda con la barra de herramientas (APG Toolbar, tabindex itinerante).
// Todo sale del registro de comandos (comandos.ts): ícono + etiqueta, atajo en el tooltip propio (sin title nativo). Los comandos sin implementación
// no se dibujan (D6). Cuando falta ancho, los secundarios pasan a «Más ▾» (menú APG); los primarios nunca quedan solo con ícono.
import { el, reemplazar } from "../dom";
import { mensajeEstado } from "../estado";
import { icono } from "../iconos";
import { adjuntarTooltip, ocultar as ocultarTooltip } from "../tooltip";
import { COMANDOS, PESTANAS_CINTA, comando, nombreTecla, type Comando, type PestanaCinta } from "./comandos";
import { Toolbar } from "./toolbar";

export interface EstadoBoton {
  pulsado?: boolean;
  /** Etiqueta dinámica (p. ej. «Perspectiva»/«Paralela»). */
  etiqueta?: string;
  /** Si existe, el botón queda aria-disabled y el tooltip explica el motivo. */
  motivo?: string;
  /** No se dibuja (función no implementada, D6). */
  oculto?: boolean;
}

export interface PuertoCinta {
  estado(id: string): EstadoBoton;
  /** `teclado` es true cuando se activó con Enter/Espacio (el foco se queda en la cinta). */
  ejecutar(id: string, teclado: boolean): void;
}

export const TEXTO_RESULTADOS_VACIO = "Sin resultados: el motor hidráulico no está integrado al visor";

export class Cinta {
  private actualId: PestanaCinta = "vista";
  private tabs = new Map<PestanaCinta, HTMLButtonElement>();
  private toolbar: Toolbar;
  private firma = "";
  private mas: HTMLButtonElement | null = null;
  private menu: HTMLElement | null = null;
  private ocultosPorAncho: string[] = [];
  private raf = 0;
  /** R-1 (7d): en modo lienzo la banda está plegada; `desplegada` la muestra superpuesta (sin cambiar el tamaño del lienzo). */
  private plegada = false;
  private desplegada = false;
  private altSolo = false;
  private raiz: HTMLElement;

  constructor(
    private lista: HTMLElement,
    private banda: HTMLElement,
    private barra: HTMLElement,
    private puerto: PuertoCinta,
    private alClicRaton: () => void = () => {},
  ) {
    this.raiz = banda.parentElement as HTMLElement;
    lista.setAttribute("role", "tablist");
    lista.setAttribute("aria-label", "Pestañas de la cinta");
    banda.setAttribute("role", "tabpanel");
    banda.id = banda.id || "cinta-banda";
    for (const p of PESTANAS_CINTA) {
      const b = el("button", { type: "button", role: "tab", id: `cinta-tab-${p.id}`, "aria-controls": banda.id, "data-pestana": p.id, "data-etiqueta": p.etiqueta, class: "pestana tab-cinta" }, p.etiqueta);
      b.addEventListener("click", () => {
        if (this.plegada && this.desplegada && this.actualId === p.id) this.cerrarBanda(true);
        else this.seleccionar(p.id, false, this.plegada);
      });
      b.addEventListener("keydown", (e) => this.alTeclaTab(e, p.id));
      this.tabs.set(p.id, b);
      lista.appendChild(b);
    }
    this.toolbar = new Toolbar(barra, "Herramientas de la cinta");
    document.getElementById("cinta-salir-lienzo")?.addEventListener("click", () => {
      this.puerto.ejecutar("modo-lienzo", false);
      this.refrescar();
    });
    this.raiz.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this.desplegada) {
        e.preventDefault();
        e.stopPropagation();
        this.cerrarBanda(true);
      }
    });
    // F10 o Alt solo (pulsar y soltar sin otra tecla) despliegan la banda plegada y llevan el foco a la pestaña activa
    window.addEventListener("keydown", (e) => {
      this.altSolo = e.key === "Alt";
      if (e.key === "F10" && this.plegada) {
        e.preventDefault();
        this.alternarBanda();
      }
    }, true);
    window.addEventListener("keyup", (e) => {
      if (e.key === "Alt" && this.altSolo && this.plegada && !e.ctrlKey && !e.shiftKey && !e.metaKey) this.alternarBanda();
      this.altSolo = false;
    });
    document.addEventListener("pointerdown", (e) => {
      if (this.desplegada && !this.raiz.contains(e.target as Node)) this.cerrarBanda(false);
      if (this.menu && !this.menu.contains(e.target as Node) && e.target !== this.mas && !this.mas?.contains(e.target as Node)) this.cerrarMenu(false);
    });
    new ResizeObserver(() => this.programarReflujo()).observe(banda);
    window.addEventListener("resize", () => this.programarReflujo()); // también al cambiar la raíz o hojas de estilo del usuario
    void document.fonts?.ready.then(() => this.programarReflujo());
    this.seleccionar("vista");
  }

  get actual(): PestanaCinta {
    return this.actualId;
  }

  /** Pliega o restituye la banda (modo lienzo). Al plegar queda solo la fila de pestañas y el botón «Salir del modo lienzo (H)». */
  plegar(on: boolean): void {
    if (this.plegada === on) return;
    this.plegada = on;
    this.desplegada = false;
    this.raiz.dataset.plegada = String(on);
    this.raiz.dataset.desplegada = "false";
    const salir = document.getElementById("cinta-salir-lienzo");
    if (salir) salir.hidden = !on;
    this.programarReflujo();
  }

  get bandaDesplegada(): boolean {
    return this.plegada && this.desplegada;
  }

  private alternarBanda(): void {
    if (this.desplegada) this.cerrarBanda(true);
    else {
      this.abrirBanda();
      this.tabs.get(this.actualId)!.focus();
    }
  }

  private abrirBanda(): void {
    if (!this.plegada) return;
    this.desplegada = true;
    this.raiz.dataset.desplegada = "true";
    this.programarReflujo();
  }

  /** Cierra la banda superpuesta; con `devolverFoco` el foco vuelve a la pestaña activa. */
  cerrarBanda(devolverFoco: boolean): void {
    if (!this.desplegada) return;
    this.cerrarMenu(false);
    this.desplegada = false;
    this.raiz.dataset.desplegada = "false";
    ocultarTooltip();
    if (devolverFoco) this.tabs.get(this.actualId)!.focus();
  }

  seleccionar(id: PestanaCinta, enfocar = false, desplegar = false): void {
    this.actualId = id;
    if (desplegar) this.abrirBanda();
    this.cerrarMenu(false);
    ocultarTooltip();
    for (const [pid, b] of this.tabs) {
      const activa = pid === id;
      b.setAttribute("aria-selected", String(activa));
      b.tabIndex = activa ? 0 : -1;
    }
    this.banda.setAttribute("aria-labelledby", `cinta-tab-${id}`);
    this.firma = "";
    this.refrescar();
    if (enfocar) this.tabs.get(id)!.focus();
  }

  private alTeclaTab(e: KeyboardEvent, id: PestanaCinta): void {
    const ids = PESTANAS_CINTA.map((p) => p.id);
    const i = ids.indexOf(id);
    let j = -1;
    if (e.key === "ArrowRight") j = (i + 1) % ids.length;
    else if (e.key === "ArrowLeft") j = (i - 1 + ids.length) % ids.length;
    else if (e.key === "Home") j = 0;
    else if (e.key === "End") j = ids.length - 1;
    if (j < 0) return;
    e.preventDefault();
    this.seleccionar(ids[j], true);
  }

  /** Comandos que se dibujan en la pestaña actual (sin los no implementados). */
  private delActual(): Comando[] {
    return COMANDOS.filter((c) => c.pestana === this.actualId && !this.puerto.estado(c.id).oculto);
  }

  /** Repinta lo que cambió: si el conjunto de botones es el mismo solo actualiza atributos (el foco no se pierde). */
  refrescar(): void {
    const cmds = this.delActual();
    const firma = `${this.actualId}|${cmds.map((c) => c.id).join(",")}`;
    if (firma !== this.firma) {
      this.firma = firma;
      this.construir(cmds);
    }
    for (const b of this.barra.querySelectorAll<HTMLButtonElement>("button[data-cmd]")) this.pintarBoton(b);
    this.toolbar.refrescar();
    this.programarReflujo();
    if (this.menu) this.pintarMenu();
  }

  private construir(cmds: Comando[]): void {
    ocultarTooltip();
    this.mas = null;
    this.ocultosPorAncho = [];
    const vacio = this.actualId === "resultados" && !cmds.length;
    this.barra.hidden = vacio;
    this.banda.querySelector("#cinta-resultados-vacio")?.remove();
    if (vacio) {
      this.banda.append(mensajeEstado("info", TEXTO_RESULTADOS_VACIO, { id: "cinta-resultados-vacio", class: "cinta-vacia" }));
      reemplazar(this.barra);
      return;
    }
    const grupos = new Map<string, Comando[]>();
    for (const c of cmds) grupos.set(c.grupo ?? "", [...(grupos.get(c.grupo ?? "") ?? []), c]);
    reemplazar(
      this.barra,
      ...[...grupos].map(([nombre, lista]) => el("div", { class: "cinta-grupo", role: "group", "aria-label": nombre || null, "data-grupo": nombre }, ...lista.map((c) => this.crearBoton(c)))),
    );
  }

  private crearBoton(c: Comando): HTMLButtonElement {
    const b = el(
      "button",
      { type: "button", class: "btn-cinta", "data-cmd": c.id, "data-cad": c.tecla, "data-primario": c.primario ? "true" : "false", "aria-keyshortcuts": c.tecla && c.tecla.length === 1 ? c.tecla : null },
      icono(c.icono),
      el("span", { class: "cinta-etiqueta" }, c.etiqueta),
    );
    b.addEventListener("click", (ev) => {
      if (b.getAttribute("aria-disabled") === "true") return;
      const teclado = ev.detail === 0;
      if (!teclado) this.alClicRaton();
      this.puerto.ejecutar(c.id, teclado);
      this.refrescar();
      this.cerrarBanda(teclado);
    });
    adjuntarTooltip(b, () => this.textoTooltip(c));
    return b;
  }

  private textoTooltip(c: Comando): string {
    const est = this.puerto.estado(c.id);
    const atajo = c.tecla ? ` (${nombreTecla(c.tecla)})` : "";
    return `${est.etiqueta ?? c.etiqueta}${atajo}: ${c.ayuda}${est.motivo ? `. No disponible: ${est.motivo}` : ""}`;
  }

  private pintarBoton(b: HTMLButtonElement): void {
    const c = comando(b.dataset.cmd!);
    const est = this.puerto.estado(c.id);
    if (c.alternable || est.pulsado !== undefined) b.setAttribute("aria-pressed", String(!!est.pulsado));
    else b.removeAttribute("aria-pressed");
    if (est.motivo) b.setAttribute("aria-disabled", "true");
    else b.removeAttribute("aria-disabled");
    const t = b.querySelector(".cinta-etiqueta")!;
    const etiqueta = est.etiqueta ?? c.etiqueta;
    if (t.textContent !== etiqueta) t.textContent = etiqueta;
  }

  // ---------------------------------------------------------------- «Más ▾»
  private programarReflujo(): void {
    cancelAnimationFrame(this.raf);
    this.raf = requestAnimationFrame(() => this.reflujo());
  }

  /** Si la banda no cabe, los secundarios pasan a «Más ▾»; si vuelve a caber, regresan. */
  private reflujo(): void {
    if (this.barra.hidden || this.banda.clientWidth === 0) return;
    const botones = [...this.barra.querySelectorAll<HTMLButtonElement>("button[data-cmd]")];
    for (const b of botones) b.hidden = false;
    for (const g of this.barra.querySelectorAll<HTMLElement>(".cinta-grupo")) g.hidden = false;
    this.mas?.remove();
    this.mas = null;
    this.ocultosPorAncho = [];
    const desborda = () => this.barra.scrollWidth > this.barra.clientWidth + 1;
    if (desborda()) {
      this.mas = el("button", { type: "button", class: "btn-cinta", id: "cinta-mas", "aria-haspopup": "menu", "aria-expanded": "false", "aria-controls": "cinta-menu" }, icono("mas"), el("span", { class: "cinta-etiqueta" }, "Más"), icono("abajo", "icono-s"));
      this.mas.addEventListener("click", () => (this.menu ? this.cerrarMenu(true) : this.abrirMenu()));
      this.mas.addEventListener("keydown", (e) => {
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault();
          if (!this.menu) this.abrirMenu();
        }
      });
      this.barra.appendChild(this.mas);
      // primero los secundarios, de derecha a izquierda; si aún no cabe, también los primarios (último recurso)
      const orden = [...botones.filter((b) => b.dataset.primario === "false").reverse(), ...botones.filter((b) => b.dataset.primario === "true").reverse()];
      for (const b of orden) {
        if (!desborda()) break;
        b.hidden = true;
        this.ocultosPorAncho.push(b.dataset.cmd!);
      }
      for (const g of this.barra.querySelectorAll<HTMLElement>(".cinta-grupo")) g.hidden = [...g.querySelectorAll("button")].every((b) => b.hidden);
      if (!this.ocultosPorAncho.length) {
        this.mas.remove();
        this.mas = null;
      }
    }
    this.toolbar.refrescar();
  }

  private abrirMenu(): void {
    if (!this.mas) return;
    this.menu = el("div", { id: "cinta-menu", role: "menu", "aria-label": "Más herramientas" });
    this.menu.addEventListener("keydown", (e) => this.alTeclaMenu(e));
    this.banda.append(this.menu);
    this.mas.setAttribute("aria-expanded", "true");
    this.pintarMenu();
    this.menu.querySelector<HTMLElement>("button")?.focus();
  }

  private pintarMenu(): void {
    if (!this.menu) return;
    const items = this.ocultosPorAncho.map((id) => {
      const c = comando(id);
      const est = this.puerto.estado(id);
      const it = el(
        "button",
        { type: "button", role: "menuitem", class: "btn-cinta item-menu", "data-cmd-menu": id, tabindex: "-1", "aria-disabled": est.motivo ? "true" : null },
        icono(c.icono),
        el("span", { class: "cinta-etiqueta" }, est.etiqueta ?? c.etiqueta),
        est.motivo || c.tecla ? el("span", { class: "cinta-atajo" }, est.motivo ? `No disponible: ${est.motivo}` : nombreTecla(c.tecla!)) : null,
      );
      it.addEventListener("click", () => {
        if (est.motivo) return;
        this.cerrarMenu(true);
        this.puerto.ejecutar(id, true);
        this.refrescar();
        this.cerrarBanda(true);
      });
      adjuntarTooltip(it, () => this.textoTooltip(c), false); // el ítem ya muestra etiqueta, atajo y motivo; con foco, Esc cerraría primero el tooltip
      return it;
    });
    const foco = document.activeElement instanceof HTMLElement ? document.activeElement.dataset.cmdMenu : undefined;
    reemplazar(this.menu, ...items);
    if (foco) this.menu.querySelector<HTMLElement>(`[data-cmd-menu="${foco}"]`)?.focus();
    // posición bajo «Más»
    if (this.mas) {
      const r = this.mas.getBoundingClientRect();
      const b = this.banda.getBoundingClientRect();
      this.menu.style.left = `${Math.max(0, Math.min(r.left - b.left, b.width - this.menu.offsetWidth))}px`;
    }
  }

  private alTeclaMenu(e: KeyboardEvent): void {
    const items = [...(this.menu?.querySelectorAll<HTMLElement>("button") ?? [])];
    const i = items.indexOf(document.activeElement as HTMLElement);
    let j = -1;
    if (e.key === "ArrowDown") j = (i + 1) % items.length;
    else if (e.key === "ArrowUp") j = (i - 1 + items.length) % items.length;
    else if (e.key === "Home") j = 0;
    else if (e.key === "End") j = items.length - 1;
    else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      this.cerrarMenu(true);
      return;
    } else if (e.key === "Tab") {
      this.cerrarMenu(false);
      return;
    }
    if (j >= 0) {
      e.preventDefault();
      items[j].focus();
    }
  }

  private cerrarMenu(devolverFoco: boolean): void {
    if (!this.menu) return;
    this.menu.remove();
    this.menu = null;
    this.mas?.setAttribute("aria-expanded", "false");
    if (devolverFoco) this.mas?.focus();
  }
}
