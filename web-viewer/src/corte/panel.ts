// Panel «Caja de sección»: seis entradas numéricas E/N/EL (m), aplicar, ajustar a selección y restablecer.
import { el, reemplazar } from "../ui/dom";
import { mensajeEstado } from "../ui/estado";
import { CLAVES_CAJA, type Caja } from "./caja";

export interface EstadoCorte {
  activo: boolean;
  caja: Partial<Record<keyof Caja, string>>;
  mensaje: string;
  planos: number;
}

export interface CallbacksCorte {
  /** Aplica la caja escrita (textos); App vuelve a pintar el panel con el resultado o el error. */
  alAplicar: (texto: Record<keyof Caja, string>) => void;
  alAjustar: () => void;
  alRestablecer: () => void;
  alApagar: () => void;
}

const ETIQUETAS: Record<keyof Caja, string> = {
  e_min_m: "E mín",
  e_max_m: "E máx",
  n_min_m: "N mín",
  n_max_m: "N máx",
  el_min_m: "EL mín",
  el_max_m: "EL máx",
};

export class PanelCorte {
  private campos = new Map<keyof Caja, HTMLInputElement>();
  private msg!: HTMLElement;
  private activo!: HTMLInputElement;
  private resumen!: HTMLElement;

  constructor(
    private cont: HTMLElement,
    private cb: CallbacksCorte,
  ) {}

  render(e: EstadoCorte): void {
    this.campos.clear();
    const filas: HTMLElement[] = [];
    for (let i = 0; i < CLAVES_CAJA.length; i += 2) {
      const par = CLAVES_CAJA.slice(i, i + 2).map((k) => {
        const inp = el("input", { type: "text", inputmode: "decimal", id: `corte-${k}`, "aria-label": `${ETIQUETAS[k]} (m)`, value: e.caja[k] ?? "", autocomplete: "off" });
        this.campos.set(k, inp);
        return el("label", { class: "campo-corte" }, `${ETIQUETAS[k]} `, inp, " m");
      });
      filas.push(el("div", { class: "fila" }, ...par));
    }
    this.activo = el("input", { type: "checkbox", id: "corte-activo", "aria-label": "Corte activo" });
    this.activo.checked = e.activo;
    this.activo.addEventListener("change", () => (this.activo.checked ? this.aplicar() : this.cb.alApagar()));
    const aplicar = el("button", { type: "button", id: "corte-aplicar" }, "Aplicar");
    aplicar.addEventListener("click", () => this.aplicar());
    const ajustar = el("button", { type: "button", id: "corte-ajustar" }, "Ajustar a selección");
    ajustar.addEventListener("click", () => this.cb.alAjustar());
    const reset = el("button", { type: "button", id: "corte-reset" }, "Restablecer");
    reset.addEventListener("click", () => this.cb.alRestablecer());
    this.msg = mensajeEstado("error", e.mensaje, { id: "corte-mensaje", role: "status" });
    this.resumen = el("p", { id: "corte-resumen", class: "nota" }, e.activo ? `Corte activo: ${e.planos} planos.` : "Corte apagado: 0 planos.");
    const bloque = el(
      "section",
      { class: "bloque", "aria-label": "Caja de sección" },
      el("h3", {}, "Caja de sección (E/N/EL, m)"),
      el("label", { class: "fila" }, this.activo, " Corte activo"),
      ...filas,
      el("div", { class: "fila" }, aplicar, ajustar, reset),
      this.msg,
      this.resumen,
    );
    reemplazar(this.cont, bloque);
  }

  private aplicar(): void {
    const t = {} as Record<keyof Caja, string>;
    for (const k of CLAVES_CAJA) t[k] = this.campos.get(k)!.value;
    this.cb.alAplicar(t);
  }
}
