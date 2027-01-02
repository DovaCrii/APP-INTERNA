// Cálculo puro de las notas (ADR 0057): sin DOM ni three. Posiciones en X, Y, Z locales del paquete (m, float64);
// no son E/N/EL validados. La escena trabaja en mm respecto de `centro` (el que resta al dibujar).
import type { NotaVisor } from "./nota.gen";

export type Terna = [number, number, number];
export type Ancla = NotaVisor["ancla"];
export type Aviso = NonNullable<Ancla["avisos"]>[number];

export const aLocalM = (mundoMm: readonly number[], centroMm: readonly number[]): Terna => [
  (mundoMm[0] + centroMm[0]) / 1000,
  (mundoMm[1] + centroMm[1]) / 1000,
  (mundoMm[2] + centroMm[2]) / 1000,
];

export const aMundoMm = (localM: readonly number[], centroMm: readonly number[]): Terna => [
  localM[0] * 1000 - centroMm[0],
  localM[1] * 1000 - centroMm[1],
  localM[2] * 1000 - centroMm[2],
];

/** De los locales de una versión a los de otra: solo la diferencia de orígenes. Sin rotación, escala ni ajuste. */
export const trasladar = (p: readonly number[], origenViejo: readonly number[], origenNuevo: readonly number[]): Terna => [
  p[0] + (origenViejo[0] - origenNuevo[0]),
  p[1] + (origenViejo[1] - origenNuevo[1]),
  p[2] + (origenViejo[2] - origenNuevo[2]),
];

export interface NotaAnclada {
  version: number;
  ancla: Ancla;
  origen_local_m: readonly number[];
  /** Las dos versiones están declaradas en el sistema del proyecto (lo decide el servidor). */
  mismo_sistema: boolean;
}

export interface VersionAbierta {
  version: number;
  origen_local_m: readonly number[];
}

export type Ubicacion =
  /** En su versión: pin (o pines de la medida) y, en un modelo, el elemento. */
  | { tipo: "actual"; puntos: Terna[]; numero: number | null }
  /** El GlobalId aparece una sola vez en la versión abierta: solo se resalta. */
  | { tipo: "encontrado"; numero: number }
  /** Punto o medida de una versión anterior, en el mismo sistema: posición punteada. */
  | { tipo: "anterior"; puntos: Terna[] }
  | { tipo: "sin_ubicar" };

/** El número de un elemento solo vale dentro de su paquete: se busca por GlobalId, que debe ser único. */
export function numeroDeGlobalId(elementos: ReadonlyArray<{ numero: number; global_id: string | null }>, globalId: string): number | null {
  const iguales = elementos.filter((e) => e.global_id === globalId);
  return iguales.length === 1 ? iguales[0].numero : null;
}

const puntosDe = (a: Ancla): Terna[] => (a.puntos_local_m ? [...a.puntos_local_m] : a.punto_local_m ? [a.punto_local_m] : []);

export function ubicar(nota: NotaAnclada, abierta: VersionAbierta, elementos: ReadonlyArray<{ numero: number; global_id: string | null }> | null): Ubicacion {
  const actual = nota.version === abierta.version;
  if (nota.ancla.tipo === "ELEMENTO") {
    const numero = numeroDeGlobalId(elementos ?? [], nota.ancla.elementos![0].global_id);
    if (numero === null) return { tipo: "sin_ubicar" };
    return actual ? { tipo: "actual", puntos: puntosDe(nota.ancla), numero } : { tipo: "encontrado", numero };
  }
  if (actual) return { tipo: "actual", puntos: puntosDe(nota.ancla), numero: null };
  if (!nota.mismo_sistema) return { tipo: "sin_ubicar" };
  return { tipo: "anterior", puntos: puntosDe(nota.ancla).map((p) => trasladar(p, nota.origen_local_m, abierta.origen_local_m)) };
}

/** La cámara guardada en los locales de la versión abierta; null si no se puede llevar sin engañar. */
export function camara(nota: NotaAnclada & { vista: NotaVisor["vista"] }, abierta: VersionAbierta): { posicion: Terna; mira: Terna; paralela: boolean } | null {
  const { vista } = nota;
  if (nota.version !== abierta.version && !nota.mismo_sistema) return null;
  const llevar = (p: Terna) => (nota.version === abierta.version ? p : trasladar(p, nota.origen_local_m, abierta.origen_local_m));
  return { posicion: llevar(vista.posicion_local_m), mira: llevar(vista.mira_local_m), paralela: vista.paralela };
}

/** Condiciones al tomar un punto de una medida, en el orden del contrato. */
export function condiciones(v: { cargando: boolean; detalleReducido: boolean; triangulada: boolean }): Aviso[] {
  return [
    ...(v.cargando ? (["CARGA_INCOMPLETA"] as const) : []),
    ...(v.detalleReducido ? (["DETALLE_REDUCIDO"] as const) : []),
    ...(v.triangulada ? (["SUPERFICIE_TRIANGULADA"] as const) : []),
  ];
}

const ORDEN: Aviso[] = ["CARGA_INCOMPLETA", "DETALLE_REDUCIDO", "SUPERFICIE_TRIANGULADA"];

/** Lo que una nota guarda de una medida: los dos puntos locales y las condiciones de CUALQUIERA de las dos tomas. */
export function parDeMedida(a: { local: Terna; avisos: Aviso[] }, b: { local: Terna; avisos: Aviso[] }): { puntos: [Terna, Terna]; avisos: Aviso[] } {
  return { puntos: [[...a.local], [...b.local]], avisos: ORDEN.filter((x) => a.avisos.includes(x) || b.avisos.includes(x)) };
}
