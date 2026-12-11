// Shell del visor v3 (T6): aplica la disposición (docks, divisores, modo lienzo, presentación, hojas bajo 1024 px) al DOM y recorre las 7 regiones con F6.
// El lienzo es la única fila/columna «1fr»: el shell solo escribe variables CSS en #app.
import { icono } from "../iconos";
import { adjuntarTooltip } from "../tooltip";
import { Divisor } from "./divisor";
import {
  ajustar,
  borrarLayout,
  copiarLayout,
  DEFECTO,
  FIJOS,
  guardarLayout,
  leerLayout,
  limitesAlto,
  limitesAncho,
  modoAncho,
  type Almacen,
  type Layout,
  type ModoAncho,
  type Region,
} from "./layout";
import { IDS_PANELES } from "./paneles";

const $ = (id: string) => document.getElementById(id) as HTMLElement;

export interface Visibles {
  izq: boolean;
  der: boolean;
  inf: boolean;
  modo: ModoAncho;
}

export class Shell {
  layout: Layout;
  /** El valor guardado era inválido y se volvió al defecto (se avisa en Mensajes). */
  layoutInvalido: boolean;
  lienzo = false;
  presentacion = false;
  /** Bajo 1024 px los docks son hojas superpuestas: aquí, la que está abierta. */
  hoja: "izq" | "der" | null = null;
  private divisores: Record<Region, Divisor>;
  /** Elemento que abrió la hoja: recibe el foco al cerrarla (D-1). */
  private disparador: HTMLElement | null = null;

  constructor(
    private app: HTMLElement,
    private almacen: Almacen | null,
    private alCambiar: () => void = () => {},
  ) {
    const l = leerLayout(almacen, IDS_PANELES);
    this.layout = l.layout;
    this.layoutInvalido = l.invalido;
    this.divisores = {
      izq: new Divisor({
        elemento: $("div-izq"),
        etiqueta: "Redimensionar el panel izquierdo",
        controla: "panel-izq",
        vertical: true,
        creceCon: "positivo",
        leer: () => ({ valor: this.layout.izq.ancho, ...limitesAncho("izq", this.layout, this.ventana(), this.visibles().der) }),
        fijar: (px) => this.fijarAncho("izq", px),
        alternar: () => this.alternarDock("izq"),
      }),
      der: new Divisor({
        elemento: $("div-der"),
        etiqueta: "Redimensionar el panel derecho",
        controla: "panel-der",
        vertical: true,
        creceCon: "negativo",
        leer: () => ({ valor: this.layout.der.ancho, ...limitesAncho("der", this.layout, this.ventana(), this.visibles().izq) }),
        fijar: (px) => this.fijarAncho("der", px),
        alternar: () => this.alternarDock("der"),
      }),
      inf: new Divisor({
        elemento: $("div-inf"),
        etiqueta: "Redimensionar el panel inferior",
        controla: "dock-inf",
        vertical: false,
        creceCon: "negativo",
        leer: () => {
          const lim = limitesAlto(this.ventana(), this.comoda());
          return this.layout.inf.abierto ? { valor: this.layout.inf.alto, ...lim } : { valor: FIJOS.infPlegado, min: FIJOS.infPlegado, max: lim.max };
        },
        fijar: (px) => this.fijarAlto(px),
        alternar: () => this.alternarDock("inf"),
      }),
    };
    window.addEventListener("resize", () => this.aplicar());
    window.addEventListener("jej:densidad", () => this.aplicar()); // la densidad cambia alturas de marcos (límite del dock inferior)
    window.addEventListener("keydown", (e) => this.alF6(e));
    for (const [id, nombre] of [["cabecera", "titulo"], ["cinta", "cinta"], ["panel-izq", "izq"], ["panel-der", "der"], ["dock-inf", "inf"], ["barra-estado", "estado"]] as const) {
      const r = $(id);
      r.dataset.region = nombre;
      if (!r.hasAttribute("tabindex")) r.tabIndex = -1;
    }
    $("lienzo").dataset.region = "lienzo";
    this.iniciarHojas();
    this.aplicar();
  }

  /** D-1: botón «Cerrar panel» en la cabecera de cada hoja, Esc que la cierra y medición de sus bordes reales. */
  private iniciarHojas(): void {
    for (const b of document.querySelectorAll<HTMLButtonElement>("button[data-cerrar-hoja]")) {
      // C-5: solo ícono (×) con nombre accesible y tooltip; el texto «Cerrar panel» ocupaba 115 px de la cabecera de la hoja
      b.replaceChildren(icono("cerrar"));
      b.setAttribute("aria-label", "Cerrar panel");
      b.classList.add("btn-icono");
      adjuntarTooltip(b, "Cerrar panel");
      b.addEventListener("click", () => this.cerrarHoja());
    }
    for (const id of ["panel-izq", "panel-der"] as const) {
      $(id).addEventListener("keydown", (e) => {
        if (e.key !== "Escape" || this.hoja === null || e.defaultPrevented) return;
        const t = e.target as HTMLElement;
        if (t && ["INPUT", "SELECT", "TEXTAREA"].includes(t.tagName)) return; // Esc primero suelta el campo
        e.stopPropagation();
        e.preventDefault();
        this.cerrarHoja();
      });
    }
    if (typeof ResizeObserver !== "undefined") {
      const ro = new ResizeObserver(() => this.medirHoja());
      for (const id of ["cabecera", "cinta", "dock-inf", "barra-estado"]) ro.observe($(id));
    }
  }

  /** Cierra la hoja abierta y devuelve el foco al elemento que la abrió. */
  cerrarHoja(): void {
    if (this.hoja === null) return;
    const volver = this.disparador;
    this.hoja = null;
    this.aplicar();
    const destino = volver && volver.isConnected && volver.getClientRects().length ? volver : $("lienzo");
    destino.focus();
    this.disparador = null;
  }

  /** Mide los bordes reales de #cinta (abajo) y #dock-inf (arriba): la hoja ocupa exactamente lo que queda entre ambos (±1 px). */
  medirHoja(): void {
    const app = this.app.getBoundingClientRect();
    const cinta = $("cinta").getBoundingClientRect();
    const inf = $("dock-inf");
    const infTop = inf.hidden ? $("barra-estado").getBoundingClientRect().top : inf.getBoundingClientRect().top;
    const s = this.app.style;
    s.setProperty("--hoja-top", `${Math.round(cinta.bottom - app.top)}px`);
    s.setProperty("--hoja-bottom", `${Math.round(app.bottom - infTop)}px`);
  }

  ventana() {
    return { w: window.innerWidth, h: window.innerHeight };
  }

  comoda(): boolean {
    return document.documentElement.dataset.densidad === "comoda";
  }

  /** Qué docks se ven ahora (modo lienzo y presentación los ocultan; entre 1024 y 1279 px solo uno; bajo 1024 solo la hoja abierta). */
  visibles(): Visibles {
    const modo = modoAncho(this.ventana().w);
    if (this.presentacion) return { izq: false, der: false, inf: false, modo };
    const l = this.layout;
    let izq: boolean;
    let der: boolean;
    if (this.lienzo) {
      izq = der = false;
    } else if (modo === "completo") {
      izq = l.izq.abierto;
      der = l.der.abierto;
    } else if (modo === "uno") {
      // D-3: en 1024–1279 px el dock por defecto es el derecho (Propiedades); el izquierdo solo si el derecho está plegado
      der = l.der.abierto;
      izq = l.izq.abierto && !l.der.abierto;
    } else {
      izq = this.hoja === "izq";
      der = this.hoja === "der";
    }
    return { izq, der, inf: l.inf.abierto, modo };
  }

  /** Rieles de pestañas (D-3): en los modos «uno» y «hojas» el dock lateral que no se ve deja una tira de 28 px con sus pestañas. */
  rieles(v: Visibles = this.visibles()): { izq: boolean; der: boolean } {
    if (this.presentacion || this.lienzo || v.modo === "completo") return { izq: false, der: false };
    if (v.modo === "hojas") return { izq: true, der: true };
    return { izq: !v.izq, der: !v.der };
  }

  /** Aplica la disposición al DOM: variables CSS en #app, `hidden` en docks y divisores, y atributos ARIA de los divisores. */
  aplicar(): void {
    const v = this.visibles();
    const win = this.ventana();
    const l = this.layout;
    const px = (n: number) => `${n}px`;
    const rl = this.rieles(v);
    const winL = { w: win.w - (rl.izq || rl.der ? FIJOS.riel : 0), h: win.h }; // el riel de un dock oculto también resta ancho al lienzo
    const wIzq = v.izq ? Math.min(l.izq.ancho, limitesAncho("izq", l, winL, v.der).max) : 0;
    const wDer = v.der ? Math.min(l.der.ancho, limitesAncho("der", l, winL, v.izq).max) : 0;
    const hojas = v.modo === "hojas";
    const lim = limitesAlto(win, this.comoda());
    const alto = v.inf ? Math.min(l.inf.alto, lim.max) : FIJOS.infPlegado;
    const s = this.app.style;
    s.setProperty("--w-izq", rl.izq ? "var(--w-riel)" : hojas ? "0px" : px(wIzq));
    s.setProperty("--w-der", rl.der ? "var(--w-riel)" : hojas ? "0px" : px(wDer));
    s.setProperty("--w-hoja-izq", px(Math.min(l.izq.ancho, win.w * 0.9)));
    s.setProperty("--w-hoja-der", px(Math.min(l.der.ancho, win.w * 0.9)));
    s.setProperty("--w-div-izq", v.izq && !hojas ? "var(--divisor-w)" : "0px");
    s.setProperty("--w-div-der", v.der && !hojas ? "var(--divisor-w)" : "0px");
    // plegado: sin variable (manda --h-dock-inf-plegado, en rem: crece con la raíz); abierto: píxeles del usuario
    if (this.presentacion) s.setProperty("--h-dock-inf", "0px");
    else if (v.inf) s.setProperty("--h-dock-inf", px(alto));
    else s.removeProperty("--h-dock-inf");
    this.app.dataset.modoAncho = v.modo;
    this.app.dataset.dockInf = v.inf ? "abierto" : "plegado";
    $("panel-izq").hidden = !v.izq;
    $("panel-der").hidden = !v.der;
    $("riel-izq").hidden = !rl.izq;
    $("riel-der").hidden = !rl.der;
    $("div-izq").hidden = !v.izq || hojas;
    $("div-der").hidden = !v.der || hojas;
    $("dock-inf").hidden = this.presentacion;
    for (const d of Object.values(this.divisores)) d.actualizar();
    this.medirHoja();
    this.alCambiar();
  }

  /** Registra la ubicación de los paneles que no están en su dock por defecto y la guarda (D-16). */
  fijarPaneles(movidos: Record<string, Region>): void {
    this.layout.paneles = { ...movidos };
    this.guardar();
  }

  private guardar(): void {
    guardarLayout(this.layout, this.almacen);
  }

  fijarAncho(region: "izq" | "der", px: number): void {
    const otro = region === "izq" ? this.visibles().der : this.visibles().izq;
    const { min, max } = limitesAncho(region, this.layout, this.ventana(), otro);
    this.layout[region].ancho = ajustar(px, min, max);
    this.guardar();
    this.aplicar();
  }

  fijarAlto(px: number): void {
    const { min, max } = limitesAlto(this.ventana(), this.comoda());
    if (!this.layout.inf.abierto) {
      if (px <= FIJOS.infPlegado) return;
      this.layout.inf.abierto = true;
    }
    this.layout.inf.alto = ajustar(px, min, max);
    this.guardar();
    this.aplicar();
  }

  /** Abre o pliega un dock. Entre 1024 y 1279 px abrir uno cierra el otro lateral; bajo 1024 px abre la hoja correspondiente. */
  alternarDock(region: Region, abrir?: boolean): void {
    const modo = modoAncho(this.ventana().w);
    if (region === "inf") {
      this.layout.inf.abierto = abrir ?? !this.layout.inf.abierto;
    } else if (modo === "hojas") {
      const abre = abrir ?? this.hoja !== region;
      if (abre && this.hoja !== region) {
        const a = document.activeElement;
        this.disparador = a instanceof HTMLElement && a !== document.body ? a : null;
      }
      this.hoja = abre ? region : null;
      this.guardar();
      this.aplicar();
      if (abre) this.enfocarPrimeraPestana(region);
      else this.devolverFoco();
      return;
    } else {
      const nuevo = abrir ?? !this.visibles()[region]; // en el modo «uno» un dock guardado como abierto puede no verse
      this.layout[region].abierto = nuevo;
      if (nuevo && modo === "uno") this.layout[region === "izq" ? "der" : "izq"].abierto = false;
    }
    this.guardar();
    this.aplicar();
  }

  private enfocarPrimeraPestana(region: "izq" | "der"): void {
    document.querySelector<HTMLElement>(`#tabs-${region} [role="tab"]`)?.focus();
  }

  private devolverFoco(): void {
    const volver = this.disparador;
    this.disparador = null;
    if (volver && volver.isConnected && volver.getClientRects().length) volver.focus();
  }

  fijarLienzo(on: boolean): void {
    this.lienzo = on;
    this.aplicar();
  }

  fijarPresentacion(on: boolean): void {
    this.presentacion = on;
    this.aplicar();
  }

  /** «Restablecer diseño»: vuelve al defecto de la ficha y borra lo guardado. */
  restablecer(): void {
    this.layout = copiarLayout(DEFECTO);
    this.layoutInvalido = false;
    this.lienzo = false;
    this.hoja = null;
    borrarLayout(this.almacen);
    this.aplicar();
  }

  /** Las 7 regiones en el orden de F6 (solo las que se ven). */
  regiones(): HTMLElement[] {
    const ids = ["cabecera", "cinta", "panel-izq", "lienzo", "panel-der", "dock-inf", "barra-estado"];
    return ids.map($).filter((r) => r && !r.hidden && r.getClientRects().length > 0);
  }

  /** F6 / Mayús+F6: pasa el foco a la región siguiente / anterior (cíclico). */
  private alF6(e: KeyboardEvent): void {
    if (e.key !== "F6") return;
    e.preventDefault();
    const regs = this.regiones();
    if (!regs.length) return;
    const actual = regs.findIndex((r) => r === document.activeElement || r.contains(document.activeElement));
    const j = actual < 0 ? (e.shiftKey ? regs.length - 1 : 0) : (actual + (e.shiftKey ? -1 : 1) + regs.length) % regs.length;
    regs[j].focus();
  }
}
