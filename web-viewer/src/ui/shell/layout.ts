// Disposición del visor v3 (T6, D-16): tamaños de los docks, ubicación de los paneles movidos, límites, validación y persistencia en localStorage["jej.layout/2"] (migra desde /1).
// Lógica pura (sin DOM) para poder probarla en Vitest; shell.ts la aplica al DOM.

export const CLAVE_LAYOUT = "jej.layout/2";
export const CLAVE_LAYOUT_V1 = "jej.layout/1";

export type Region = "izq" | "der" | "inf";

export interface Layout {
  v: 2;
  /** Paneles que NO están en su dock por defecto: {id: región}. Vacío = todos en su sitio. */
  paneles: Record<string, Region>;
  izq: { ancho: number; abierto: boolean };
  der: { ancho: number; abierto: boolean };
  inf: { alto: number; abierto: boolean };
}

/** Defecto de la ficha a 1280×800 compacta: izquierdo 260, derecho 320, inferior plegado (28) con 220 al abrir. */
export const DEFECTO: Layout = {
  v: 2,
  paneles: {},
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

/** Presets del menú «⋯ › Ancho» (alternativa sin arrastre, WCAG 2.5.7): estrecho = mínimo, normal = defecto, ancho = valor de interfaz (no de ingeniería); el menú los rotula «Nombre · N px». */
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

const REGIONES: readonly string[] = ["izq", "der", "inf"];

/** Valida los tamaños (comunes a /1 y /2); null si algo falla. Los rangos de alto dependen de la ventana, por eso solo se exige ≥ mínimo. */
function tamanos(r: Record<string, any>): Pick<Layout, "izq" | "der" | "inf"> | null {
  const { izq, der, inf } = r;
  if (!izq || !der || !inf) return null;
  if (!esNum(izq.ancho) || typeof izq.abierto !== "boolean" || izq.ancho < LIM.izq.min || izq.ancho > LIM.izq.max) return null;
  if (!esNum(der.ancho) || typeof der.abierto !== "boolean" || der.ancho < LIM.der.min || der.ancho > LIM.der.max) return null;
  if (!esNum(inf.alto) || typeof inf.abierto !== "boolean" || inf.alto < LIM.infMin || inf.alto > 4000) return null;
  return { izq: { ancho: izq.ancho, abierto: izq.abierto }, der: { ancho: der.ancho, abierto: der.abierto }, inf: { alto: inf.alto, abierto: inf.abierto } };
}

/** Devuelve el layout /2 si es válido (versión, tipos, rangos y paneles); null si no. `ids` = IDs de panel conocidos: uno desconocido invalida todo. */
export function validarLayout(raw: unknown, ids: readonly string[] | null = null): Layout | null {
  if (!raw || typeof raw !== "object") return null;
  const r = raw as Record<string, any>;
  if (r.v !== 2) return null;
  const t = tamanos(r);
  if (!t) return null;
  const p = r.paneles;
  if (!p || typeof p !== "object" || Array.isArray(p)) return null;
  const paneles: Record<string, Region> = {};
  for (const [id, region] of Object.entries(p)) {
    if (typeof region !== "string" || !REGIONES.includes(region)) return null;
    if (ids && !ids.includes(id)) return null;
    paneles[id] = region as Region;
  }
  return { v: 2, paneles, ...t };
}

/** Migra un layout /1 (solo tamaños) a /2 conservando los tamaños; null si el /1 no era válido. */
export function migrarV1(raw: unknown): Layout | null {
  if (!raw || typeof raw !== "object" || (raw as Record<string, unknown>).v !== 1) return null;
  const t = tamanos(raw as Record<string, any>);
  return t ? { v: 2, paneles: {}, ...t } : null;
}

/** true si el objeto `paneles` del texto repite una clave (JSON.parse se queda con la última sin avisar). */
export function tienePanelesDuplicados(txt: string): boolean {
  const m = /"paneles"\s*:\s*\{([^}]*)\}/.exec(txt);
  if (!m) return false;
  const claves = [...m[1].matchAll(/"((?:[^"\\]|\\.)*)"\s*:/g)].map((x) => x[1]);
  return new Set(claves).size !== claves.length;
}

export interface Almacen {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
  removeItem?(k: string): void;
}

const copia = (l: Layout): Layout => JSON.parse(JSON.stringify(l));

function leer(almacen: Pick<Almacen, "getItem"> | null, clave: string): string | null {
  try {
    return almacen?.getItem(clave) ?? null;
  } catch {
    return null;
  }
}

/** Lee el layout guardado: /2 si existe; si no, migra /1. Ausente → defecto; inválido (JSON dañado, ID desconocido o duplicado, rangos) → defecto con `invalido`. */
export function leerLayout(almacen: Pick<Almacen, "getItem"> | null, ids: readonly string[] | null = null): { layout: Layout; invalido: boolean } {
  const t2 = leer(almacen, CLAVE_LAYOUT);
  if (t2 !== null) {
    try {
      const v = tienePanelesDuplicados(t2) ? null : validarLayout(JSON.parse(t2), ids);
      if (v) return { layout: v, invalido: false };
    } catch {
      /* JSON dañado */
    }
    return { layout: copia(DEFECTO), invalido: true };
  }
  const t1 = leer(almacen, CLAVE_LAYOUT_V1);
  if (t1 === null) return { layout: copia(DEFECTO), invalido: false };
  try {
    const v = migrarV1(JSON.parse(t1));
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

/** Borra lo guardado (/2 y el /1 de origen, para que la migración no lo resucite). */
export function borrarLayout(almacen: Pick<Almacen, "removeItem"> | null): void {
  try {
    almacen?.removeItem?.(CLAVE_LAYOUT);
    almacen?.removeItem?.(CLAVE_LAYOUT_V1);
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
