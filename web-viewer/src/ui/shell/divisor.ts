// Divisor redimensionable accesible (T6): role=separator enfocable con aria-valuenow/min/max/controls, flechas, Inicio/Fin y Enter (APG «Window Splitter»),
// más arrastre con el puntero. El estado vive en el shell: el divisor solo pide «fijar(px)» y «alternar()».
import { ajustar, teclaDivisor } from "./layout";

export interface OpcionesDivisor {
  elemento: HTMLElement;
  etiqueta: string;
  /** id del dock que controla (aria-controls). */
  controla: string;
  /** true: separa izquierda/derecha y se mueve en X; false: es horizontal y se mueve en Y. */
  vertical: boolean;
  /** Sentido del puntero que agranda el dock: «positivo» = hacia la derecha/abajo. */
  creceCon: "positivo" | "negativo";
  leer: () => { valor: number; min: number; max: number };
  fijar: (px: number) => void;
  /** Enter y doble clic: plegar o restaurar el dock. */
  alternar: () => void;
}

export class Divisor {
  constructor(private o: OpcionesDivisor) {
    const e = o.elemento;
    e.setAttribute("role", "separator");
    e.setAttribute("tabindex", "0");
    e.setAttribute("aria-orientation", o.vertical ? "vertical" : "horizontal");
    e.setAttribute("aria-label", o.etiqueta);
    e.setAttribute("aria-controls", o.controla);
    e.classList.add("divisor");
    e.addEventListener("keydown", (ev) => this.alTecla(ev));
    e.addEventListener("pointerdown", (ev) => this.alBajar(ev));
    e.addEventListener("dblclick", () => o.alternar());
    this.actualizar();
  }

  /** Refleja los valores actuales en los atributos ARIA. */
  actualizar(): void {
    const { valor, min, max } = this.o.leer();
    const e = this.o.elemento;
    e.setAttribute("aria-valuenow", String(Math.round(valor)));
    e.setAttribute("aria-valuemin", String(Math.round(min)));
    e.setAttribute("aria-valuemax", String(Math.round(max)));
  }

  private alTecla(ev: KeyboardEvent): void {
    if (ev.key === "Enter") {
      ev.preventDefault();
      this.o.alternar();
      return;
    }
    const { valor, min, max } = this.o.leer();
    const nuevo = teclaDivisor(ev.key, valor, min, max, this.o.vertical, this.o.creceCon, ev.shiftKey);
    if (nuevo === null) return;
    ev.preventDefault();
    ev.stopPropagation();
    this.o.fijar(nuevo);
    this.actualizar();
  }

  private alBajar(ev: PointerEvent): void {
    if (ev.button !== 0) return;
    const e = this.o.elemento;
    ev.preventDefault();
    e.focus();
    e.setPointerCapture(ev.pointerId);
    const ini = this.o.vertical ? ev.clientX : ev.clientY;
    const { valor: valor0 } = this.o.leer();
    const signo = this.o.creceCon === "positivo" ? 1 : -1;
    e.dataset.arrastrando = "true";
    const mover = (m: PointerEvent) => {
      const { min, max } = this.o.leer();
      const delta = ((this.o.vertical ? m.clientX : m.clientY) - ini) * signo;
      this.o.fijar(ajustar(valor0 + delta, min, max));
      this.actualizar();
    };
    const soltar = (u: PointerEvent) => {
      e.removeEventListener("pointermove", mover);
      e.removeEventListener("pointerup", soltar);
      e.removeEventListener("pointercancel", soltar);
      delete e.dataset.arrastrando;
      if (e.hasPointerCapture(u.pointerId)) e.releasePointerCapture(u.pointerId);
    };
    e.addEventListener("pointermove", mover);
    e.addEventListener("pointerup", soltar);
    e.addEventListener("pointercancel", soltar);
  }
}
