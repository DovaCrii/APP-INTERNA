// Cámara (CadNav del visor), rayo bajo el puntero y teclas con el foco en la escena.
import * as THREE from "three";
import { CadNav } from "../nav/cadnav";
import type { BBox, PresetVista } from "../nav/vistas";
import type { Escena } from "../scene/escena";
import { PUNTO_RUEDA_MS, TOLERANCIA_PICK_PX } from "./config";
import type { Modelo, Toque } from "./modelo";

export function rayoEn(esc: Escena, ndc: THREE.Vector2): { rayo: THREE.Ray; radioMm: (distancia: number) => number } {
  const rc = new THREE.Raycaster();
  rc.setFromCamera(ndc, esc.camara);
  // en paralela el rayo nace en el plano de la cámara y lo de atrás también se dibuja: parte desde `near`
  if (esc.camara === esc.orto) rc.ray.origin.addScaledVector(rc.ray.direction, Math.min(0, esc.orto.near));
  const alto = Math.max(1, esc.canvas.clientHeight);
  const radioMm =
    esc.camara === esc.orto
      ? () => (TOLERANCIA_PICK_PX * (esc.orto.top - esc.orto.bottom)) / alto
      : (d: number) => (TOLERANCIA_PICK_PX * 2 * d * Math.tan(THREE.MathUtils.degToRad(esc.persp.fov) / 2)) / alto;
  return { rayo: rc.ray, radioMm };
}

export function ndcDe(canvas: HTMLCanvasElement, x: number, y: number): THREE.Vector2 {
  const r = canvas.getBoundingClientRect();
  return new THREE.Vector2(((x - r.left) / r.width) * 2 - 1, -(((y - r.top) / r.height) * 2 - 1));
}

export function tocar(esc: Escena, modelo: Modelo, x: number, y: number): Toque | null {
  const { rayo, radioMm } = rayoEn(esc, ndcDe(esc.canvas, x, y));
  return modelo.elegir(rayo, radioMm);
}

/** En paralela, `near` y `far` rodean el modelo (su diagonal de margen), aunque quede detrás de la cámara. */
function ajustarProfundidad(esc: Escena, caja: BBox, diagonal: number): void {
  if (esc.camara !== esc.orto) return;
  const centro = new THREE.Vector3(...caja.min).add(new THREE.Vector3(...caja.max)).multiplyScalar(0.5);
  const fondo = centro.sub(esc.orto.position).dot(esc.orto.getWorldDirection(new THREE.Vector3()));
  const margen = Math.max(diagonal, 1);
  esc.orto.near = fondo - margen;
  esc.orto.far = fondo + margen;
  esc.orto.updateProjectionMatrix();
}

export function crearNav(esc: Escena, modelo: Modelo, caja: BBox): CadNav {
  const nav = new CadNav(esc, esc.canvas);
  const diagonal = Math.hypot(...caja.max.map((v, i) => v - caja.min[i]));
  nav.maxDistancia = Math.max(nav.maxDistancia, diagonal * 3);
  let ultimo: { t: number; p: THREE.Vector3 | null } = { t: -Infinity, p: null };
  nav.hooks = {
    puntoBajoCursor: (ndc) => {
      const ahora = performance.now();
      if (ahora - ultimo.t > PUNTO_RUEDA_MS) {
        const { rayo, radioMm } = rayoEn(esc, ndc);
        ultimo = { t: ahora, p: modelo.elegir(rayo, radioMm)?.mundo ?? null };
      }
      return ultimo.p?.clone() ?? null;
    },
    piezaBajoCursor: () => null,
    bboxModelo: () => caja,
    bboxSeleccion: () => null,
    cambio: () => {
      ajustarProfundidad(esc, caja, diagonal);
      modelo.actualizar();
    },
  };
  return nav;
}

/** Devuelve true si la tecla era de navegación. */
export function teclaDeNavegacion(
  nav: CadNav,
  vista: { encuadrar: (b: BBox) => void; preset: (p: PresetVista) => void },
  caja: BBox,
  e: KeyboardEvent,
): boolean {
  const paso = 30;
  const flechas: Record<string, [number, number]> = { ArrowLeft: [-paso, 0], ArrowRight: [paso, 0], ArrowUp: [0, -paso], ArrowDown: [0, paso] };
  const k = e.key.toLowerCase();
  if (flechas[e.key]) nav[e.shiftKey ? "panear" : "orbitar"](...flechas[e.key]);
  else if (e.key === "+" || e.key === "-") nav.zoom(e.key === "+" ? 0.8 : 1.25, new THREE.Vector2(0, 0));
  else if (k === "z") vista.encuadrar(caja);
  else if (k === "1" || k === "2" || k === "3" || k === "0") vista.preset(k);
  else if (k === "p") nav.alternarProyeccion();
  else return false;
  return true;
}
