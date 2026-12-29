// Color de los puntos según el modo. Solo cambia lo que se muestra: los datos no se tocan.
import * as THREE from "three";
import { colorToken } from "../ui/tokens";

export type ModoColor = "color" | "intensidad" | "altura";
export const TRAMOS_RAMPA = 5;

export function coloresRampa(): THREE.Color[] {
  return Array.from({ length: TRAMOS_RAMPA }, (_, i) => colorToken(`rampa-${i + 1}`));
}

/** Algunos LAS guardan 0..255 en un campo de 16 bits: se multiplica por 257 solo al mostrar. */
export function factorColor(maximoDeclarado: number): number {
  return maximoDeclarado > 0 && maximoDeclarado <= 255 ? 257 : 1;
}

/** `lineal` trae los colores ya en espacio lineal (así los entrega el lector): se reescala en sRGB. */
export function colorArchivo(lineal: Float32Array, factor: number): Float32Array {
  if (factor === 1) return lineal;
  const salida = new Float32Array(lineal.length);
  const c = new THREE.Color();
  for (let i = 0; i < lineal.length; i += 3) {
    c.fromArray(lineal, i).convertLinearToSRGB().multiplyScalar(factor).convertSRGBToLinear();
    c.toArray(salida, i);
  }
  return salida;
}

/** Grises según la intensidad (0..1 sobre 65535) entre el mínimo y el máximo que declara el paquete. */
export function colorIntensidad(intensidad: Float32Array, minimo: number, maximo: number): Float32Array {
  const salida = new Float32Array(intensidad.length * 3);
  const c = new THREE.Color();
  const tramo = Math.max(1, maximo - minimo);
  for (let i = 0; i < intensidad.length; i++) {
    const t = THREE.MathUtils.clamp((intensidad[i] * 65535 - minimo) / tramo, 0, 1);
    c.setRGB(t, t, t, THREE.SRGBColorSpace).toArray(salida, i * 3);
  }
  return salida;
}

export function colorAltura(z: ArrayLike<number>, zMin: number, zMax: number, rampa: readonly THREE.Color[]): Float32Array {
  const n = z.length;
  const salida = new Float32Array(n * 3);
  const tramo = zMax - zMin || 1;
  const c = new THREE.Color();
  for (let i = 0; i < n; i++) {
    const t = THREE.MathUtils.clamp((z[i] - zMin) / tramo, 0, 1) * (rampa.length - 1);
    const k = Math.min(Math.floor(t), rampa.length - 2);
    c.copy(rampa[k]).lerp(rampa[k + 1], t - k).toArray(salida, i * 3);
  }
  return salida;
}
