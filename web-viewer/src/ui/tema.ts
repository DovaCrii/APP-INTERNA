// Selector de tema de la interfaz (auto → claro → oscuro). Solo afecta a la UI; el lienzo 3D tiene su propio color (--lienzo).
export type Tema = "auto" | "claro" | "oscuro";
export const CLAVE_TEMA = "jej.tema";
const ORDEN: readonly Tema[] = ["auto", "claro", "oscuro"];

interface RaizTema {
  dataset: Record<string, string | undefined>;
}
interface Almacen {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
}

/** Valor desconocido o ausente → "auto". */
export function normalizarTema(v: unknown): Tema {
  return ORDEN.includes(v as Tema) ? (v as Tema) : "auto";
}

export function siguienteTema(t: Tema): Tema {
  return ORDEN[(ORDEN.indexOf(normalizarTema(t)) + 1) % ORDEN.length];
}

/** "auto" quita el atributo (manda prefers-color-scheme); "claro"/"oscuro" lo fijan. */
export function aplicarTema(t: Tema, raiz: RaizTema = document.documentElement): void {
  const tema = normalizarTema(t);
  if (tema === "auto") delete raiz.dataset.tema;
  else raiz.dataset.tema = tema;
}

export function etiquetaTema(t: Tema): string {
  return `Tema: ${t === "auto" ? "automático" : t}`;
}

export function leerTema(almacen: Pick<Almacen, "getItem"> | null = almacenLocal()): Tema {
  try {
    return normalizarTema(almacen?.getItem(CLAVE_TEMA));
  } catch {
    return "auto";
  }
}

export function guardarTema(t: Tema, almacen: Pick<Almacen, "setItem"> | null = almacenLocal()): void {
  try {
    almacen?.setItem(CLAVE_TEMA, t);
  } catch {
    /* almacenamiento no disponible: el tema vale solo para esta sesión */
  }
}

function almacenLocal(): Almacen | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

/** Aplica el tema guardado y conecta el botón que lo alterna. */
export function iniciarTema(boton: HTMLButtonElement): void {
  let actual = leerTema();
  const pintar = () => {
    aplicarTema(actual);
    boton.textContent = etiquetaTema(actual);
  };
  pintar();
  boton.addEventListener("click", () => {
    actual = siguienteTema(actual);
    guardarTema(actual);
    pintar();
  });
}
