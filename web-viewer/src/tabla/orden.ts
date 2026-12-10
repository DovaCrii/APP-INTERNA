// Tabla de elementos (v3 T10): orden y filtro puros (sin DOM). Orden natural es-CL (E2 < E10) y filtro sin distinguir mayúsculas ni tildes.
export interface FilaTabla {
  jej_id: string;
  tipo: string;
  capa: string;
  desc: string;
}

export type ClaveOrden = "jej_id" | "tipo" | "capa" | "desc";
export type Sentido = "ascending" | "descending" | "none";
export const COLUMNAS: ReadonlyArray<{ clave: ClaveOrden; titulo: string }> = [
  { clave: "jej_id", titulo: "jej_id" },
  { clave: "tipo", titulo: "Tipo" },
  { clave: "capa", titulo: "Capa" },
  { clave: "desc", titulo: "Descripción" },
];

const comparador = new Intl.Collator("es-CL", { numeric: true, sensitivity: "base" });

export const normalizar = (s: string): string => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Filas que contienen todas las palabras del filtro en alguna columna; con filtro vacío, todas. */
export function filtrar(filas: readonly FilaTabla[], texto: string): FilaTabla[] {
  const palabras = normalizar(texto).split(/\s+/).filter(Boolean);
  if (!palabras.length) return [...filas];
  return filas.filter((f) => {
    const pajar = normalizar(`${f.jej_id} ${f.tipo} ${f.capa} ${f.desc}`);
    return palabras.every((p) => pajar.includes(p));
  });
}

/** Ordena por una columna (estable); «none» conserva el orden de entrada. */
export function ordenar(filas: readonly FilaTabla[], clave: ClaveOrden, sentido: Sentido): FilaTabla[] {
  const copia = filas.map((f, i) => ({ f, i }));
  if (sentido === "none") return copia.map((x) => x.f);
  const signo = sentido === "ascending" ? 1 : -1;
  copia.sort((a, b) => signo * comparador.compare(a.f[clave], b.f[clave]) || a.i - b.i);
  return copia.map((x) => x.f);
}

/** Siguiente sentido al pulsar una cabecera: ninguno → ascendente → descendente → ninguno. */
export function siguienteSentido(s: Sentido): Sentido {
  return s === "none" ? "ascending" : s === "ascending" ? "descending" : "none";
}
