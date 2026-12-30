// Cámara (CadNav del visor), rayo bajo el puntero y teclas con el foco en la escena.
import * as THREE from "three";
import { CadNav } from "../nav/cadnav";
import type { BBox, PresetVista } from "../nav/vistas";
import type { Escena } from "../scene/escena";
import { ENCUADRE_MARGEN, PUNTO_RUEDA_MS, TOLERANCIA_PICK_PX } from "./config";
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

/** Parte de la escena donde debe caber el encuadre, en coordenadas normalizadas (−1 a 1, Y hacia arriba). */
export interface Zona {
  x: [number, number];
  y: [number, number];
}

const ESCENA_ENTERA: Zona = { x: [-1, 1], y: [-1, 1] };

/**
 * Encuadra las 8 esquinas de la caja en la proyección activa, sin cambiar la dirección de la vista.
 * Devuelve el punto de mira y la distancia; la dimensión que limita ocupa 1 / ENCUADRE_MARGEN de la zona.
 */
export function encuadreDeCaja(b: BBox, dir: THREE.Vector3, arriba: THREE.Vector3, fovVertical: number, aspecto: number, paralela: boolean, zona: Zona = ESCENA_ENTERA): { mira: THREE.Vector3; distancia: number } {
  const z = dir.clone().normalize();
  const x = arriba.clone().cross(z);
  if (x.lengthSq() < 1e-12) x.set(1, 0, 0);
  x.normalize();
  const y = z.clone().cross(x);
  const centro = new THREE.Vector3(...b.min).add(new THREE.Vector3(...b.max)).multiplyScalar(0.5);
  const esquinas = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => {
    const p = new THREE.Vector3(i & 1 ? b.max[0] : b.min[0], i & 2 ? b.max[1] : b.min[1], i & 4 ? b.max[2] : b.min[2]).sub(centro);
    return [p.dot(x), p.dot(y), p.dot(z)];
  });
  const tanV = Math.tan(fovVertical / 2);
  // por eje: centro y semiancho de la zona (con margen), en tangentes del ángulo de visión
  const ejes = [zona.x, zona.y].map(([lo, hi], eje) => {
    const tan = eje === 0 ? tanV * aspecto : tanV;
    return { medio: ((lo + hi) / 2) * tan, semi: (((hi - lo) / 2) * tan) / ENCUADRE_MARGEN };
  });
  // cada esquina debe cumplir |lado − corrimiento − medio · profundidad| <= semi · profundidad; en paralela la profundidad es la distancia
  const limites = ejes.map(({ medio, semi }, eje) => {
    const fondo = (e: number[]) => (paralela ? 0 : e[2]);
    return {
      mayor: Math.max(...esquinas.map((e) => e[eje] + fondo(e) * (medio + semi))),
      menor: Math.min(...esquinas.map((e) => e[eje] + fondo(e) * (medio - semi))),
    };
  });
  const distancia = Math.max(1, ...limites.map((l, eje) => (l.mayor - l.menor) / (2 * ejes[eje].semi)));
  const corre = limites.map((l, eje) => (l.mayor + l.menor) / 2 - ejes[eje].medio * distancia);
  const mira = centro.addScaledVector(x, corre[0]).addScaledVector(y, corre[1]);
  return { mira, distancia };
}

/** `zonas`: alternativas libres de docks; se usa la que deja el modelo más grande. */
export function crearNav(esc: Escena, modelo: Modelo, caja: BBox, zonas: () => Zona[] = () => []): CadNav {
  const nav = new CadNav(esc, esc.canvas);
  const diagonal = Math.hypot(...caja.max.map((v, i) => v - caja.min[i]));
  nav.maxDistancia = Math.max(nav.maxDistancia, diagonal * 3);
  // reemplaza el encuadre por esfera de CadNav (que comparte el visor LAB): lo usan el botón, Z y el doble clic central
  nav.encuadrar = (b: BBox) => {
    // sin tamaño no hay aspecto y la cámara quedaría en NaN; queda igual y el cambio de tamaño la encuadra
    if (!esc.canvas.clientWidth || !esc.canvas.clientHeight) return;
    const dir = nav.pos.clone().sub(nav.target).normalize();
    const opciones = zonas();
    const encuadres = (opciones.length ? opciones : [ESCENA_ENTERA]).map((zona) => encuadreDeCaja(b, dir, nav.upv, THREE.MathUtils.degToRad(esc.persp.fov), esc.aspecto, nav.esOrtografica, zona));
    const { mira, distancia } = encuadres.reduce((a, c) => (c.distancia < a.distancia ? c : a));
    nav.target.copy(mira);
    nav.pos.copy(mira).addScaledVector(dir, distancia);
    nav.aplicar();
  };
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

// FIXTURE de interfaz (maqueta v5): al abrir se mira con 24° de elevación y 35° de giro desde el frente.
const APERTURA_ELEVACION = THREE.MathUtils.degToRad(24);
const APERTURA_GIRO = THREE.MathUtils.degToRad(35);

/** Dirección de apertura (desde el punto de mira hacia la cámara); se conserva la distancia. */
export function mirarDeApertura(nav: CadNav): void {
  const distancia = nav.pos.distanceTo(nav.target);
  const dir = new THREE.Vector3(Math.cos(APERTURA_ELEVACION) * Math.sin(APERTURA_GIRO), -Math.cos(APERTURA_ELEVACION) * Math.cos(APERTURA_GIRO), Math.sin(APERTURA_ELEVACION));
  nav.pos.copy(nav.target).addScaledVector(dir, distancia);
  nav.aplicar();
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
