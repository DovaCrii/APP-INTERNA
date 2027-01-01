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
// FIXTURE de interfaz (ficha R1, T1): tope de puntos dibujados a la vez (no los del archivo). Valor provisorio;
// fuente: `pointBudget` de Potree (potree/potree, rama develop, src/Potree.js, consultado 2026-12-29).
export const TOPE_PUNTOS = 1_000_000;
// FIXTURE de interfaz (ficha R1, T1): sobre el tope, el error objetivo crece √2 por paso hasta 64×;
// con la cámara quieta, sin carga ni rechazos, baja de a un paso mientras queden menos del 40 % del tope (ficha E66 T-D3).
export const DETALLE_FACTOR_PASO = Math.SQRT2;
export const DETALLE_PASOS_MAX = 12; // √2^12 = 64
export const DETALLE_HOLGURA = 0.4;
// FIXTURE de interfaz (ficha R1, T2): calidad adaptable. 50 ms es la «tarea larga» del W3C (Long Tasks,
// https://www.w3.org/TR/longtasks-1/, consultado 2026-10-20); usarlo como umbral de cuadro es criterio propio.
export const CUADRO_LENTO_MS = 50;
export const VENTANA_CUADROS = 20;
export const VENTANA_MS = 2000; // o este tiempo de movimiento…
export const VENTANA_CUADROS_MIN = 5; // …con al menos estos cuadros
export const ESPERA_TRAS_BAJAR_MS = 1000;
export const NIVELES = {
  completo: { tope: TOPE_PUNTOS, densidadMax: Infinity, soloQuieto: false },
  reposo: { tope: TOPE_PUNTOS, densidadMax: Infinity, soloQuieto: true }, // solo con relieve (ADR 0051)
  medio: { tope: 500_000, densidadMax: 1, soloQuieto: true },
  bajo: { tope: 250_000, densidadMax: 1, soloQuieto: true },
} as const;
// FIXTURE de interfaz (ADR 0051): relieve (EDL) de la nube. Suave = valores de Potree
// (potree/potree, rama develop, src/viewer/viewer.js, consultado 2026-12-29); Fuerte y la espera, criterio propio.
export const RELIEVES = { no: 0, suave: 0.4, fuerte: 0.8 } as const;
export type Relieve = keyof typeof RELIEVES;
export const RELIEVE_RADIO_PX = 1.4; // Potree, misma fuente
// FIXTURE de interfaz (revisión de V1, C1; criterio propio): el relieve no oscurece un punto bajo el 40 % de su color.
export const RELIEVE_PISO = 0.4;
export const RELIEVE_ESPERA_MS = 150; // sin mover la cámara antes de volver a mostrarlo
// Iguala el relieve en paralela al de perspectiva: 1 / (ln 2 · 1/tan(25°)), con el campo de visión de 50° de la escena.
export const RELIEVE_FACTOR_PARALELA = 0.6727;
// FIXTURE de interfaz (ficha R1, T4): prueba de rendimiento con `?diagnostico=1`.
export const DIAGNOSTICO_TOPES: ReadonlyArray<[number, string]> = [[500_000, "0,5 millones"], [1_000_000, "1 millón"], [2_000_000, "2 millones"], [4_000_000, "4 millones"]];
export const DIAGNOSTICO_GIRO_MS = 20_000; // una vuelta completa
export const DIAGNOSTICO_REPOSO_CUADROS = 30; // cuadros sin carga antes de empezar a girar
export const DIAGNOSTICO_CARGA_MS = 60_000; // plazo para que termine la carga; pasado, la corrida se anula
// FIXTURE de interfaz (ficha R1, T3): pérdida del contexto WebGL.
export const GPU_ESPERA_MS = 10_000; // tiempo visible sin recuperar antes de ofrecer salidas
export const GPU_AVISO_MS = 3500; // cuánto queda «Vista 3D recuperada.»
// FIXTURE de interfaz (brechas v4, V2b): la caja encuadrada ocupa 1/1,1 (91 %) de la dimensión que limita.
export const ENCUADRE_MARGEN = 1.1;
// FIXTURE de interfaz (ficha del viewer §2 y correcciones E59 B5, marca de agua del revisor): paso, opacidad y
// contorno; el ángulo es criterio propio. Ninguno tiene fuente externa; la opacidad la confirma el usuario al verla.
export const MARCA_AGUA_PASO_PX = 360;
export const MARCA_AGUA_PASO_ANGOSTO_PX = 240; // hasta 640 px de ancho
export const MARCA_AGUA_ANGOSTO = "(max-width: 40rem)";
export const MARCA_AGUA_OPACIDAD = 0.22;
export const MARCA_AGUA_CONTORNO_PX = 3;
export const MARCA_AGUA_ANGULO_GRADOS = -30;
// FIXTURE de interfaz (miniatura de Archivos 3D, correcciones E59 B1): 16:9, que sirve a la lista y a la vista
// grande; bajo el tope que exige el servidor (960 × 540 px y 2 MiB, `visor/miniaturas.py`).
export const MINIATURA_ANCHO_PX = 960;
export const MINIATURA_ALTO_PX = 540;
export const MINIATURA_ESPERA_MS = 1000;
export const MINIATURA_MARGEN = 0.06; // aire a cada lado del modelo, como fracción de su tamaño (E59 I3)
export const MINIATURA_RECORTE_MIN_PX = 640; // el recorte no baja de este ancho del lienzo, para no ampliar de más // carga estable antes de guardar sola la primera (D1)
// FIXTURE de interfaz (ficha E66, adenda 3): límites de la vista conjunta. El de 8.192 m por lado es política de
// interfaz para detectar un sistema mal declarado, no una tolerancia. El servidor comprueba los mismos.
export const MAXIMO_ARCHIVOS = 4;
export const MAXIMO_ARCHIVOS_TELEFONO = 2;
export const MAXIMO_IFC = 2;
export const LADO_CONJUNTO_MAX_M = 8192;
