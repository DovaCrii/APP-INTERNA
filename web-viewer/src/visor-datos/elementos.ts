// Tablas `viewer-ifc-elements-1`: índice de elementos y propiedades por bloque.
import { MAX_RESULTADOS } from "./config";
import type { Fuente } from "./fuente";

// Pendiente: `Elemento` y `Conjunto` se mantienen a mano; aún no se generan desde `viewer-ifc-elements-1`.
export interface Elemento {
  numero: number;
  global_id: string;
  clase_ifc: string;
  nombre: string | null;
  /** Solo en la vista conjunta: de qué archivo es. */
  archivo?: string;
}

export interface Conjunto {
  nombre: string;
  propiedades: Array<{ nombre: string; valor: number | string | boolean | null; unidad: string | null }>;
}

export function buscar(elementos: readonly Elemento[], texto: string): Elemento[] {
  const q = texto.trim().toLocaleLowerCase("es");
  if (!q) return [];
  const salida: Elemento[] = [];
  for (const e of elementos) {
    if (`${e.nombre ?? ""}\n${e.clase_ifc}\n${e.global_id}`.toLocaleLowerCase("es").includes(q)) salida.push(e);
    if (salida.length === MAX_RESULTADOS) break;
  }
  return salida;
}

/** Lo que el buscador y la ficha usan: un archivo o el índice de varios. */
export interface IndiceElementos {
  readonly lista: readonly Elemento[];
  porNumero(n: number): Elemento | undefined;
  propiedades(numero: number): Promise<Conjunto[]>;
}

export class Elementos implements IndiceElementos {
  private bloques = new Map<number, Array<{ numero: number; conjuntos: Conjunto[] }>>();

  private constructor(
    private fuente: Fuente,
    private porBloque: number,
    readonly lista: Elemento[],
  ) {}

  static async abrir(fuente: Fuente, porBloque: number): Promise<Elementos> {
    const tabla = (await fuente.json("elementos.json")) as { elementos: Elemento[] };
    return new Elementos(fuente, porBloque, tabla.elementos);
  }

  porNumero(n: number): Elemento | undefined {
    return this.lista[n]?.numero === n ? this.lista[n] : this.lista.find((e) => e.numero === n);
  }

  /** Lanza si el bloque no se puede leer; un nuevo intento lo vuelve a pedir. */
  async propiedades(numero: number): Promise<Conjunto[]> {
    const b = Math.floor(numero / this.porBloque);
    let filas = this.bloques.get(b);
    if (!filas) {
      const r = await this.fuente.pedir(`propiedades/${b}.json`);
      filas = ((await r.json()) as { elementos: NonNullable<typeof filas> }).elementos;
      this.bloques.set(b, filas);
    }
    return filas.find((f) => f.numero === numero)?.conjuntos ?? [];
  }
}
