// Disposición del visor v3 (T6): tamaños de los docks, límites, validación y persistencia en localStorage["jej.layout/1"].
// Lógica pura (sin DOM) para poder probarla en Vitest; shell.ts la aplica al DOM.

export const CLAVE_LAYOUT = "jej.layout/1";

export type Region = "izq" | "der" | "inf";

export interface Layout {
  v: 1;
  izq: { ancho: number; abierto: boolean };
  der: { ancho: number; abierto: boolean };
  inf: { alto: number; abierto: boolean };
}

/** Defecto de la ficha a 1280×800 compacta: izquierdo 260, derecho 320, inferior plegado (28) con 220 al abrir. */
export const DEFECTO: Layout = {
  v: 1,
  izq: { ancho: 260, abierto: true },
  der: { ancho: 320, abierto: true },
  inf: { alto: 220, abierto: false },
};

export const LIM = {
  izq: { min: 200, max: 480 },
  der: { min: 260, max: 520 },
  infMin: 120,
  infMaxFrac: 0.5,
  lienzoMin: { w: 320, h: 240 },
} as const;

/** Presets del menú «⋯ › Ancho» (alternativa sin arrastre, WCAG 2.5.7): estrecho = mínimo, normal = defecto, ancho = valor de interfaz [S] (no de ingeniería). */
export const PRESETS_ANCHO = {
  izq: { Estrecho: LIM.izq.min, Normal: DEFECTO.izq.ancho, Ancho: 400 },
  der: { Estrecho: LIM.der.min, Normal: DEFECTO.der.ancho, Ancho: 440 },
} as const;

/** Anchos fijos de la ficha (px a 16 px de raíz): se usan para calcular el espacio que queda al lienzo. */
export const FIJOS = { titulo: 32, tabsCinta: 28, banda: 40, bandaComoda: 56, estado: 28, infPlegado: 28, divisor: 4, riel: 28 } as const;

export interface Ventana {
  w: number;
  h: number;
}

export type ModoAncho = "completo" | "uno" | "hojas";

/** ≥1280: dos docks laterales; 1024–1279: uno solo abierto; <1024: hojas superpuestas. */
export function modoAncho(w: number): ModoAncho {
  return w >= 1280 ? "completo" : w >= 1024 ? "uno" : "hojas";
}

const esNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/** Devuelve el layout si es válido (versión, tipos y rangos); null si no. Los rangos de alto dependen de la ventana, por eso solo se exige ≥ mínimo. */
export function validarLayout(raw: unknown): Layout | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, any>;
  if (r.v !== 1) return null;
  const { izq, der, inf } = r;
  if (!izq || !der || !inf) return null;
  if (!esNum(izq.ancho) || typeof izq.abierto !== "boolean" || izq.ancho < LIM.izq.min || izq.ancho > LIM.izq.max) return null;
  if (!esNum(der.ancho) || typeof der.abierto !== "boolean" || der.ancho < LIM.der.min || der.ancho > LIM.der.max) return null;
  if (!esNum(inf.alto) || typeof inf.abierto !== "boolean" || inf.alto < LIM.infMin || inf.alto > 4000) return null;
  return { v: 1, izq: { ancho: izq.ancho, abierto: izq.abierto }, der: { ancho: der.ancho, abierto: der.abierto }, inf: { alto: inf.alto, abierto: inf.abierto } };
}

export interface Almacen {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
  removeItem?(k: string): void;
}

const copia = (l: Layout): Layout => JSON.parse(JSON.stringify(l));

/** Lee el layout guardado; ausente o inválido → defecto (con `invalido` para avisarlo). */
export function leerLayout(almacen: Pick<Almacen, "getItem"> | null): { layout: Layout; invalido: boolean } {
  let txt: string | null = null;
  try {
    txt = almacen?.getItem(CLAVE_LAYOUT) ?? null;
  } catch {
    txt = null;
  }
  if (txt === null) return { layout: copia(DEFECTO), invalido: false };
  try {
    const v = validarLayout(JSON.parse(txt));
    if (v) return { layout: v, invalido: false };
  } catch {
    /* JSON dañado */
  }
  return { layout: copia(DEFECTO), invalido: true };
}

export function guardarLayout(l: Layout, almacen: Pick<Almacen, "setItem"> | null): void {
  try {
    almacen?.setItem(CLAVE_LAYOUT, JSON.stringify(l));
  } catch {
    /* sin almacenamiento: la disposición vale solo para esta sesión */
  }
}

export function borrarLayout(almacen: Pick<Almacen, "removeItem"> | null): void {
  try {
    almacen?.removeItem?.(CLAVE_LAYOUT);
  } catch {
    /* ídem */
  }
}

export const copiarLayout = copia;

/** Altura que ocupan título, cinta y barra de estado (la cinta cambia con la densidad). */
export function alturaMarcos(comoda: boolean): number {
  return FIJOS.titulo + FIJOS.tabsCinta + (comoda ? FIJOS.bandaComoda : FIJOS.banda) + FIJOS.estado;
}

/** Ancho que ocupa el otro dock lateral (0 si está cerrado o no es visible en este modo). */
function ocupado(l: Layout, otro: "izq" | "der", visible: boolean): number {
  return visible && l[otro].abierto ? l[otro].ancho + FIJOS.divisor : 0;
}

/** Mínimo y máximo (px) del ancho de un dock lateral: sus límites de la ficha y que el lienzo conserve ≥320 px. */
export function limitesAncho(region: "izq" | "der", l: Layout, v: Ventana, otroVisible = true): { min: number; max: number } {
  const otro = region === "izq" ? "der" : "izq";
  const libre = v.w - ocupado(l, otro, otroVisible) - FIJOS.divisor - LIM.lienzoMin.w;
  const lim = LIM[region];
  return { min: lim.min, max: Math.max(lim.min, Math.min(lim.max, libre)) };
}

/** Mínimo y máximo (px) del alto del dock inferior abierto: 120 px hasta el 50 % del alto, y el lienzo conserva ≥240 px. */
export function limitesAlto(v: Ventana, comoda = false): { min: number; max: number } {
  const libre = v.h - alturaMarcos(comoda) - LIM.lienzoMin.h;
  return { min: LIM.infMin, max: Math.max(LIM.infMin, Math.min(Math.floor(v.h * LIM.infMaxFrac), libre)) };
}

export const ajustar = (valor: number, min: number, max: number): number => Math.min(max, Math.max(min, Math.round(valor)));

/** Teclado del divisor (APG Window Splitter). `signo` = +1 si la flecha «hacia adelante» agranda el dock. Devuelve el valor nuevo o null si la tecla no es del divisor. */
export function teclaDivisor(tecla: string, valor: number, min: number, max: number, vertical: boolean, creceCon: "positivo" | "negativo", shift = false): number | null {
  const paso = shift ? 64 : 16;
  const mas = vertical ? (creceCon === "positivo" ? "ArrowRight" : "ArrowLeft") : creceCon === "positivo" ? "ArrowDown" : "ArrowUp";
  const menos = vertical ? (creceCon === "positivo" ? "ArrowLeft" : "ArrowRight") : creceCon === "positivo" ? "ArrowUp" : "ArrowDown";
  if (tecla === mas) return ajustar(valor + paso, min, max);
  if (tecla === menos) return ajustar(valor - paso, min, max);
  if (tecla === "Home") return min;
  if (tecla === "End") return max;
  return null;
}
