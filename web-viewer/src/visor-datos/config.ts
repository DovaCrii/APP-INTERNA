// Valores de presentación del visor de datos (ficha T8). Ninguno es un valor de ingeniería.
export const BLOQUE_DETALLE_PX = 1; // error en pantalla objetivo de la nube (recomendado por PotreePlugin)
export const TAMANOS_PUNTO = {
  fino: { factor: 0.6, minimoPx: 1 },
  normal: { factor: 1, minimoPx: 2 },
  grueso: { factor: 1.8, minimoPx: 4 },
} as const;
export type TamanoPunto = keyof typeof TAMANOS_PUNTO;
export const TOLERANCIA_PICK_PX = 5;
export const ARRASTRE_MAX_PX = 5; // menos que esto es un clic (ficha)
export const PUNTO_RUEDA_MS = 200;
export const MAX_RESULTADOS = 50;
/** Esperas entre reintentos ante fallas de red o 5xx; agotadas, queda el aviso con «Reintentar». Política de interfaz. */
export const REINTENTO_MS: readonly number[] = [1000, 2000, 4000, 8000, 16000, 30000];
