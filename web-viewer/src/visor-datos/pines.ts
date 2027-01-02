// Pines de las notas sobre la escena (ADR 0057): un botón por nota; la forma, además del color, dice si es de esta
// versión (●) o la posición de una anterior (◌). La nota elegida de una medida dibuja además sus dos extremos.
import * as THREE from "three";
import type { Escena } from "../scene/escena";
import { el } from "../ui/dom";
import type { Terna } from "./notas-geo";

export interface Pin {
  id: string;
  /** mm de escena; dos en una medida. */
  puntos: Terna[];
  anterior: boolean;
  /** Nombre accesible completo. */
  nombre: string;
}

const SVG = "http://www.w3.org/2000/svg";

export function crearPines(capa: HTMLElement, esc: Escena, elegir: (id: string) => void) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "pines-trazo");
  /** `centro`: píxeles dentro de la capa; null si no se ve. */
  let pines: Array<Pin & { boton: HTMLButtonElement; centro: { x: number; y: number } | null }> = [];
  // los pines no reciben el puntero (la rueda y el arrastre van al visor): el clic se resuelve por distancia
  const dedos = matchMedia("(pointer: coarse), (max-width: 40rem)");
  let elegido: string | null = null;

  /** Píxeles del punto; null si queda detrás de la cámara o fuera de la escena. */
  function proyectar(p: THREE.Vector3): { x: number; y: number } | null {
    const camara = esc.camara as THREE.PerspectiveCamera;
    const v = p.applyMatrix4(camara.matrixWorldInverse);
    if (v.z > -camara.near) return null;
    v.applyMatrix4(camara.projectionMatrix);
    if (Math.abs(v.x) > 1 || Math.abs(v.y) > 1) return null;
    return { x: ((v.x + 1) / 2) * esc.canvas.clientWidth, y: ((1 - v.y) / 2) * esc.canvas.clientHeight };
  }

  function ubicar(): void {
    svg.replaceChildren();
    for (const pin of pines) {
      const [a, b = a] = pin.puntos.map((p) => new THREE.Vector3(...p));
      const medio = proyectar(a.clone().add(b).multiplyScalar(0.5));
      pin.centro = medio;
      pin.boton.hidden = !medio;
      if (medio) pin.boton.style.transform = `translate(${medio.x}px, ${medio.y}px) translate(-50%, -50%)`;
      if (pin.id !== elegido || pin.puntos.length < 2) continue;
      const [p, q] = [proyectar(a.clone()), proyectar(b.clone())];
      if (!p || !q) continue;
      const linea = document.createElementNS(SVG, "line");
      for (const [k, v] of [["x1", p.x], ["y1", p.y], ["x2", q.x], ["y2", q.y]] as const) linea.setAttribute(k, v.toFixed(1));
      linea.setAttribute("class", pin.anterior ? "anterior" : "");
      svg.append(linea);
    }
  }

  return {
    pintar(lista: Pin[], seleccionado: string | null): void {
      elegido = seleccionado;
      const activo = document.activeElement instanceof HTMLElement && capa.contains(document.activeElement) ? document.activeElement.dataset.nota : undefined;
      pines = lista.map((p) => ({
        ...p,
        centro: null,
        boton: el(
          "button",
          { type: "button", class: `pin${p.anterior ? " anterior" : ""}`, "data-nota": p.id, "aria-label": p.nombre, title: p.nombre, "aria-pressed": String(p.id === seleccionado), onclick: () => elegir(p.id) },
          el("span", { "aria-hidden": "true" }, p.anterior ? "◌" : "●"),
        ),
      }));
      capa.replaceChildren(svg, ...pines.map((p) => p.boton));
      ubicar();
      if (activo) pines.find((p) => p.id === activo)?.boton.focus();
    },
    ubicar,
    /** El pin visible más cercano al puntero, o null. */
    en(clientX: number, clientY: number, dedo = false): { id: string; nombre: string } | null {
      const caja = capa.getBoundingClientRect();
      let cerca: { id: string; nombre: string } | null = null;
      let radio = dedo || dedos.matches ? 22 : 14;
      for (const p of pines) {
        const d = p.centro ? Math.hypot(clientX - caja.left - p.centro.x, clientY - caja.top - p.centro.y) : Infinity;
        if (d <= radio) [cerca, radio] = [p, d];
      }
      return cerca;
    },
  };
}
