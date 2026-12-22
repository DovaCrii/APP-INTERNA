// Panel «Caja de sección»: seis entradas numéricas E/N/EL (m), aplicar, ajustar a selección y restablecer.
import { el, reemplazar } from "../ui/dom";
import { adjuntarTooltip } from "../ui/tooltip";
import { comando } from "../ui/shell/comandos";
import { mensajeEstado } from "../ui/estado";
import { CLAVES_CAJA, type Caja } from "./caja";
import { ejesDe, type ModoCoord } from "../app/marcos";

export interface EstadoCorte {
  activo: boolean;
  caja: Partial<Record<keyof Caja, string>>;
  mensaje: string;
  planos: number;
  /** Motivo por el que «Ajustar a selección» no está disponible (el mismo que en la cinta, de App.estadoComando); sin valor = disponible. */
  ajustarMotivo?: string;
  /** Cómo se muestran las coordenadas (por defecto, validadas). */
  modo?: ModoCoord;
}

export interface CallbacksCorte {
  /** Aplica la caja escrita (textos); App vuelve a pintar el panel con el resultado o el error. */
  alAplicar: (texto: Record<keyof Caja, string>) => void;
  alAjustar: () => void;
  alRestablecer: () => void;
  alApagar: () => void;
}

const TITULO: Record<ModoCoord, string> = {
  local: "Caja de sección (x/y/z locales, m)",
  "sin-validar": "Caja de sección (E/N/EL, m) (sin validar)",
  validado: "Caja de sección (E/N/EL, m)",
};

function etiquetas(modo: ModoCoord): Record<keyof Caja, string> {
  const [x, y, z] = ejesDe(modo);
  return { e_min_m: `${x} mín`, e_max_m: `${x} máx`, n_min_m: `${y} mín`, n_max_m: `${y} máx`, el_min_m: `${z} mín`, el_max_m: `${z} máx` };
}

export class PanelCorte {
  private campos = new Map<keyof Caja, HTMLInputElement>();
  private msg!: HTMLElement;
  private activo!: HTMLInputElement;
  private resumen!: HTMLElement;
  private btnAjustar: HTMLButtonElement | null = null;
  private motivoAjustar: string | undefined;

  constructor(
    private cont: HTMLElement,
    private cb: CallbacksCorte,
  ) {}

  render(e: EstadoCorte): void {
    const modo = e.modo ?? "validado";
    const ETIQUETAS = etiquetas(modo);
    this.campos.clear();
    const celdas: HTMLElement[] = [];
    for (const k of CLAVES_CAJA) {
      const inp = el("input", { type: "text", inputmode: "decimal", id: `corte-${k}`, "aria-label": `${ETIQUETAS[k]} (m)`, value: e.caja[k] ?? "", autocomplete: "off" });
      this.campos.set(k, inp);
      celdas.push(el("label", { for: `corte-${k}` }, ETIQUETAS[k]), inp, el("span", { class: "corte-unidad" }, "m"));
    }
    const rejilla = el("div", { class: "corte-rejilla" }, ...celdas);
    this.activo = el("input", { type: "checkbox", id: "corte-activo", "aria-label": "Corte activo" });
    this.activo.checked = e.activo;
    this.activo.addEventListener("change", () => (this.activo.checked ? this.aplicar() : this.cb.alApagar()));
    const aplicar = el("button", { type: "button", id: "corte-aplicar" }, "Aplicar");
    aplicar.addEventListener("click", () => this.aplicar());
    const cmdAjustar = comando("corte-ajustar");
    const ajustar = el("button", { type: "button", id: "corte-ajustar" }, cmdAjustar.etiqueta);
    ajustar.addEventListener("click", () => this.cb.alAjustar()); // sin selección el clic solo explica el motivo (mensaje del panel)
    adjuntarTooltip(ajustar, () => `${cmdAjustar.ayuda}${this.motivoAjustar ? `. No disponible: ${this.motivoAjustar}` : ""}`);
    this.btnAjustar = ajustar;
    this.fijarAjuste(e.ajustarMotivo);
    const reset = el("button", { type: "button", id: "corte-reset" }, comando("corte-restablecer").etiqueta);
    reset.addEventListener("click", () => this.cb.alRestablecer());
    this.msg = mensajeEstado("error", e.mensaje, { id: "corte-mensaje", role: "status" });
    this.resumen = el("p", { id: "corte-resumen", class: "nota" }, e.activo ? `Corte activo: ${e.planos} planos.` : "Corte apagado: 0 planos.");
    const bloque = el(
      "section",
      { class: "bloque", "aria-label": "Caja de sección" },
      el("h2", { class: "solo-lectores" }, "Corte"),
      el("h3", { class: "sec-titulo" }, TITULO[modo]),
      el("label", { class: "fila" }, this.activo, " Corte activo"),
      rejilla,
      el("div", { class: "fila" }, aplicar, ajustar, reset),
      this.msg,
      this.resumen,
    );
    reemplazar(this.cont, bloque);
  }

  /** Refleja el estado de «Ajustar a selección» (mismo aria-disabled que la cinta) sin volver a pintar el panel. */
  fijarAjuste(motivo: string | undefined): void {
    this.motivoAjustar = motivo;
    if (!this.btnAjustar) return;
    if (motivo) this.btnAjustar.setAttribute("aria-disabled", "true");
    else this.btnAjustar.removeAttribute("aria-disabled");
  }

  private aplicar(): void {
    const t = {} as Record<keyof Caja, string>;
    for (const k of CLAVES_CAJA) t[k] = this.campos.get(k)!.value;
    this.cb.alAplicar(t);
  }
}
