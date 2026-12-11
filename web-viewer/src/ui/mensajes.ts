// Mensajes de la sesión (v3 D-12): registro en memoria (máx. 500 entradas [S]) y panel «Mensajes (n)» del dock inferior.
// n = errores y advertencias sin leer, siempre en texto. Una región aria-live="polite" anuncia solo errores y advertencias nuevos, como máximo una vez por segundo.
// Todo texto entra por textContent (dom.ts); los mensajes de la ficha 7b (catálogo) se arman en `CATALOGO`.
import { el, reemplazar } from "./dom";
import { insignia, PALABRA, type TipoEstado } from "./estado";

export type Nivel = TipoEstado & ("error" | "aviso" | "ok" | "info");
export const MAX_MENSAJES = 500; // [S] valor de interfaz, no de ingeniería
export const MS_ANUNCIO = 1000;

export interface Mensaje {
  /** Epoch ms. */
  t: number;
  nivel: Nivel;
  origen: string;
  texto: string;
  /** false: no pasa por la región aria-live (ya lo anuncia otro elemento, p. ej. el role=alert de la carga). */
  anunciar?: boolean;
}

export type FiltroMensajes = "todos" | "error" | "aviso" | "info";
export const FILTROS: ReadonlyArray<{ id: FiltroMensajes; etiqueta: string }> = [
  { id: "todos", etiqueta: "Todos" },
  { id: "error", etiqueta: "Errores" },
  { id: "aviso", etiqueta: "Advertencias" },
  { id: "info", etiqueta: "Información" },
];

/** Catálogo cerrado de mensajes (ficha 7b D-12). */
export const CATALOGO = {
  layoutInvalido: () => ({ nivel: "aviso" as const, origen: "Diseño", texto: "La disposición guardada no era válida; se restableció la disposición por defecto." }),
  cargaError: (linea: string, n: number, detalle: string) => ({ nivel: "error" as const, origen: "Carga", texto: `No se pudo cargar el modelo ${linea} v${n}: ${detalle}.` }),
  cargaOk: (linea: string, n: number, elementos: number) => ({ nivel: "info" as const, origen: "Carga", texto: `Modelo ${linea} v${n} cargado: ${elementos} elementos.` }),
  georef: () => ({ nivel: "aviso" as const, origen: "Georreferencia", texto: "Georreferencia NO validada: E, N y EL provienen del archivo de georreferencia del modelo y no han sido validadas." }),
  comparacionError: (detalle: string) => ({ nivel: "error" as const, origen: "Comparación", texto: `No se pudo leer la comparación: ${detalle}.` }),
  entradaInvalida: (texto: string, ayuda: string) => ({ nivel: "error" as const, origen: "Línea de comandos", texto: `Entrada no válida: «${texto}». Formato esperado: ${ayuda}.` }),
  copiado: () => ({ nivel: "ok" as const, origen: "Portapapeles", texto: "Copiado en formato técnico (punto decimal, sin separador de miles)." }),
  copiaError: () => ({ nivel: "error" as const, origen: "Portapapeles", texto: "No se pudo copiar al portapapeles." }),
  corteAplicado: (k: number) => ({ nivel: "info" as const, origen: "Corte", texto: `Corte aplicado: ${k} planos.` }),
} as const;

export const hora = (t: number): string => {
  const d = new Date(t);
  const dos = (n: number) => String(n).padStart(2, "0");
  return `${dos(d.getHours())}:${dos(d.getMinutes())}:${dos(d.getSeconds())}`;
};

/** ¿Pasa la entrada el filtro? «Información» agrupa Información y Correcto. */
export const pasaFiltro = (m: Mensaje, f: FiltroMensajes): boolean => f === "todos" || (f === "info" ? m.nivel === "info" || m.nivel === "ok" : m.nivel === f);

export const requiereAtencion = (m: Pick<Mensaje, "nivel">): boolean => m.nivel === "error" || m.nivel === "aviso";

/** Texto para copiar: una línea por mensaje «HH:MM:SS · Nivel · Origen · Mensaje». */
export function textoParaCopiar(lista: readonly Mensaje[]): string {
  return lista.map((m) => `${hora(m.t)} · ${PALABRA[m.nivel]} · ${m.origen} · ${m.texto}`).join("\n");
}

/** Registro en memoria con tope; calcula los «sin leer» y los avisos a anunciar. Sin DOM. */
export class RegistroMensajes {
  private lista: Mensaje[] = [];
  private leidos = 0; // cantidad de entradas ya leídas desde el inicio de `lista` (se ajusta al recortar)
  private escuchas = new Set<() => void>();

  constructor(private reloj: () => number = () => Date.now()) {}

  get todos(): readonly Mensaje[] {
    return this.lista;
  }

  registrar(m: Omit<Mensaje, "t">): Mensaje {
    const e: Mensaje = { ...m, t: this.reloj() };
    this.lista.push(e);
    if (this.lista.length > MAX_MENSAJES) {
      const sobra = this.lista.length - MAX_MENSAJES;
      this.lista.splice(0, sobra);
      this.leidos = Math.max(0, this.leidos - sobra);
    }
    this.avisar();
    return e;
  }

  /** Errores y advertencias aún no leídos. */
  get sinLeer(): number {
    return this.lista.slice(this.leidos).filter(requiereAtencion).length;
  }

  /** Errores aún no leídos (R-5: la pestaña «Mensajes (n)» muestra un ícono de error mientras haya alguno). */
  get erroresSinLeer(): number {
    return this.lista.slice(this.leidos).filter((m) => m.nivel === "error").length;
  }

  marcarLeidos(): void {
    if (this.leidos === this.lista.length) return;
    this.leidos = this.lista.length;
    this.avisar();
  }

  limpiar(): void {
    this.lista = [];
    this.leidos = 0;
    this.avisar();
  }

  alCambiar(f: () => void): () => void {
    this.escuchas.add(f);
    return () => this.escuchas.delete(f);
  }

  private avisar(): void {
    for (const f of this.escuchas) f();
  }
}

/** Anunciador con tope: junta los textos nuevos y los entrega como máximo una vez por `ms`. Sin DOM (el temporizador es inyectable). */
export class Anunciador {
  private cola: string[] = [];
  private ultimo = -Infinity;
  private pendiente: ReturnType<typeof setTimeout> | undefined;

  constructor(
    private emitir: (texto: string) => void,
    private ms = MS_ANUNCIO,
    private ahora: () => number = () => Date.now(),
  ) {}

  anunciar(texto: string): void {
    this.cola.push(texto);
    this.programar();
  }

  private programar(): void {
    if (this.pendiente !== undefined) return;
    const espera = Math.max(0, this.ultimo + this.ms - this.ahora());
    this.pendiente = setTimeout(() => {
      this.pendiente = undefined;
      this.ultimo = this.ahora();
      const t = this.cola.splice(0).join(" ");
      if (t) this.emitir(t);
    }, espera);
  }
}

/** Panel del dock inferior. Se vuelve a pintar solo al cambiar el registro, el filtro o la visibilidad. */
export class PanelMensajes {
  private filtro: FiltroMensajes = "todos";
  private vivo: HTMLElement;
  private anunciador: Anunciador;
  private vistas = 0;

  constructor(
    private cont: HTMLElement,
    private reg: RegistroMensajes,
    private copiar: (texto: string) => Promise<boolean>,
    private etiquetarPestana: (texto: string, conError: boolean) => void,
    vivo?: HTMLElement,
  ) {
    this.vivo = vivo ?? el("div", { id: "mensajes-vivo", class: "solo-lectores", role: "status", "aria-live": "polite" });
    if (!this.vivo.isConnected) cont.parentElement?.append(this.vivo);
    this.anunciador = new Anunciador((t) => (this.vivo.textContent = t));
    this.vistas = reg.todos.length;
    reg.alCambiar(() => this.alCambiarRegistro());
    this.pintar();
  }

  private alCambiarRegistro(): void {
    const nuevos = this.reg.todos.slice(this.vistas).filter(requiereAtencion);
    this.vistas = this.reg.todos.length;
    for (const m of nuevos.filter((x) => x.anunciar !== false)) this.anunciador.anunciar(`${PALABRA[m.nivel]}: ${m.texto}`);
    this.pintar();
  }

  private visibles(): Mensaje[] {
    return this.reg.todos.filter((m) => pasaFiltro(m, this.filtro));
  }

  pintar(): void {
    // R-5 (7d): «Mensajes (n)» cuenta TODAS las entradas (= filas con el filtro «Todos»); los errores sin leer se señalan con un ícono de error
    this.etiquetarPestana(`Mensajes (${this.reg.todos.length})`, this.reg.erroresSinLeer > 0);
    const previo = document.activeElement instanceof HTMLElement && this.cont.contains(document.activeElement) ? document.activeElement.id : "";
    const total = this.reg.todos.length;
    const lista = this.visibles();
    const sel = el("select", { id: "mensajes-filtro", "aria-label": "Filtrar mensajes por nivel" }, ...FILTROS.map((f) => el("option", { value: f.id, selected: f.id === this.filtro }, f.etiqueta)));
    sel.addEventListener("change", () => {
      this.filtro = sel.value as FiltroMensajes;
      this.pintar();
    });
    const btnCopiar = el("button", { type: "button", id: "mensajes-copiar" }, "Copiar mensajes");
    btnCopiar.addEventListener("click", async () => {
      await this.copiar(textoParaCopiar(this.visibles()));
    });
    const btnLimpiar = el("button", { type: "button", id: "mensajes-limpiar" }, "Limpiar");
    btnLimpiar.addEventListener("click", () => this.reg.limpiar());
    const barra = el(
      "div",
      { class: "fila tabla-barra" },
      el("label", {}, "Nivel ", sel),
      el("p", { id: "mensajes-conteo", class: "tabla-conteo" }, `${lista.length} de ${total} mensajes`),
      btnCopiar,
      btnLimpiar,
    );
    let cuerpo: HTMLElement;
    if (!total) {
      cuerpo = el("p", { id: "mensajes-vacio", class: "nota" }, "Sin mensajes en esta sesión.");
    } else {
      const tr = el("tr", {}, ...["Hora", "Nivel", "Origen", "Mensaje"].map((t) => el("th", { scope: "col" }, t)));
      const filas = lista.map((m) => el("tr", { "data-nivel": m.nivel }, el("td", { class: "mono" }, hora(m.t)), el("td", {}, insignia(m.nivel)), el("td", {}, m.origen), el("td", { class: "msg-texto" }, m.texto)));
      cuerpo = el("div", { class: "tabla-scroll" }, el("table", { id: "mensajes-tabla", class: "tabla-datos" }, el("caption", { class: "solo-lectores" }, "Mensajes de la sesión"), el("thead", {}, tr), el("tbody", {}, ...filas)));
    }
    reemplazar(this.cont, el("h2", { class: "solo-lectores" }, "Mensajes"), barra, cuerpo);
    if (previo) document.getElementById(previo)?.focus();
  }
}
