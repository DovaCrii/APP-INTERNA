// Riel «qué veo» (ADR 0052): un botón por sección del panel. El panel abierto o cerrado lo decide la página.
import { el, reemplazar } from "../ui/dom";
import { icono, type NombreIcono } from "./iconos";

export interface SeccionPanel {
  /** Índice de la sección del panel. */
  clave: number;
  nombre: string;
  /** Sin ícono no lleva botón en el riel: la abre otra herramienta. */
  icono?: NombreIcono;
}

export function crearRiel(riel: HTMLElement, titulo: HTMLElement, cuerpo: HTMLElement, lista: SeccionPanel[], elegir: (clave: number) => void) {
  const secciones = new Map(lista.map((s) => [s.clave, el("div", { role: "group", id: `sec-${s.clave}`, "aria-label": s.nombre, hidden: true })]));
  const conBoton = lista.filter((s) => s.icono);
  const cuentas = new Map(conBoton.map((s) => [s.clave, el("span", { class: "cuenta", "aria-hidden": "true", hidden: true })]));
  const botones = new Map(
    conBoton.map((s) => [
      s.clave,
      el("button", { type: "button", id: `riel-${s.clave}`, "aria-controls": "panel", "aria-pressed": "false", onclick: () => elegir(s.clave) }, icono(s.icono!), el("span", {}, s.nombre), cuentas.get(s.clave)!),
    ]),
  );
  // flechas entre secciones
  const orden = [...botones.values()];
  orden.forEach((b, i) =>
    b.addEventListener("keydown", (e) => {
      const d = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
      if (!d) return;
      e.preventDefault();
      const otro = orden[(i + d + orden.length) % orden.length];
      otro.focus();
      otro.click();
    }),
  );
  reemplazar(riel, ...orden);
  reemplazar(cuerpo, ...secciones.values());

  return {
    seccion: (clave: number) => secciones.get(clave)!,
    /** Muestra la sección `clave` y marca su botón; con `abierto` falso ningún botón queda marcado. */
    mostrar(clave: number, abierto: boolean): void {
      titulo.textContent = lista.find((s) => s.clave === clave)!.nombre;
      secciones.forEach((s, k) => (s.hidden = k !== clave));
      botones.forEach((b, k) => b.setAttribute("aria-pressed", String(abierto && k === clave)));
    },
    contar(clave: number, n: number): void {
      const c = cuentas.get(clave)!;
      c.textContent = n ? String(n) : "";
      c.hidden = n === 0;
    },
  };
}
