// Lo que la página necesita de lo que se está viendo, sea nube o IFC.
import type * as THREE from "three";

export interface Toque {
  /** mm relativos al centro del paquete (mundo de la escena). */
  mundo: THREE.Vector3;
  /** X, Y, Z locales del paquete en metros. */
  local: [number, number, number];
  /** Número de elemento (solo IFC). */
  elemento?: number;
}

export interface Modelo {
  alCambiar: () => void;
  readonly cargando: boolean;
  actualizar(): void;
  cortar(planos: THREE.Plane[]): void;
  elegir(rayo: THREE.Ray, radioMm: (distancia: number) => number): Toque | null;
}
