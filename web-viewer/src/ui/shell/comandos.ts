// Registro ÚNICO de comandos del visor v3 (T4). De aquí salen: los botones de la cinta, los tooltips (etiqueta, descripción y atajo),
// el texto de la ayuda y el despacho de los atajos de teclado. Es solo datos (sin DOM): App aporta las acciones y el estado de cada comando.
import type { NombreIcono } from "../iconos";

export type ModoApp = "nav" | "medir" | "boceto";
export const MODOS: readonly ModoApp[] = ["nav", "medir", "boceto"];

export type PestanaCinta = "vista" | "modelo" | "corte" | "medir" | "boceto" | "comparar" | "resultados";

export const PESTANAS_CINTA: ReadonlyArray<{ id: PestanaCinta; etiqueta: string }> = [
  { id: "vista", etiqueta: "Vista" },
  { id: "modelo", etiqueta: "Modelo" },
  { id: "corte", etiqueta: "Corte" },
  { id: "medir", etiqueta: "Medir" },
  { id: "boceto", etiqueta: "Boceto" },
  { id: "comparar", etiqueta: "Comparar" },
  { id: "resultados", etiqueta: "Resultados" },
];

export interface Comando {
  /** Identificador único (kebab-case). */
  id: string;
  etiqueta: string;
  icono: NombreIcono;
  /** Descripción para el tooltip y la ayuda. */
  ayuda: string;
  /** Atajo de UNA tecla (KeyboardEvent.key; las letras en mayúscula). Solo vale con el foco en el lienzo (T12). */
  tecla?: string;
  /** Modos de la aplicación en los que la tecla está activa. Por defecto, todos. */
  modos?: readonly ModoApp[];
  /** La tecla sigue activa en modo presentación. */
  presentacion?: boolean;
  /** Pestaña de la cinta donde aparece (sin valor: no tiene botón en la cinta). */
  pestana?: PestanaCinta;
  grupo?: string;
  /** Herramienta primaria: nunca solo ícono; las demás pasan a «Más ▾» cuando falta ancho. */
  primario?: boolean;
  /** Botón con aria-pressed. */
  alternable?: boolean;
  /** R-10 (7e): sin modelo cargado el comando queda no disponible (aria-disabled, motivo «no hay modelo cargado», prioridad sobre cualquier otro motivo) y su atajo no hace nada. */
  requiereModelo?: boolean;
}

const C = (c: Comando): Comando => c;

export const COMANDOS: readonly Comando[] = [
  // ---- Vista
  C({ id: "zoom-ext", requiereModelo: true, etiqueta: "Zoom extensión", icono: "zoom-ext", ayuda: "Encuadra el modelo completo", tecla: "Z", modos: ["nav", "medir"], presentacion: true, pestana: "vista", grupo: "Encuadre", primario: true }),
  C({ id: "enfocar", requiereModelo: true, etiqueta: "Enfocar selección", icono: "enfocar", ayuda: "Encuadra la selección actual", tecla: "F", presentacion: true, pestana: "vista", grupo: "Encuadre", primario: true }),
  C({ id: "vista-planta", requiereModelo: true, etiqueta: "Planta", icono: "planta", ayuda: "Vista en planta", tecla: "1", presentacion: true, pestana: "vista", grupo: "Vistas", primario: true }),
  C({ id: "vista-frontal", requiereModelo: true, etiqueta: "Frontal", icono: "frontal", ayuda: "Vista frontal", tecla: "2", presentacion: true, pestana: "vista", grupo: "Vistas", primario: true }),
  C({ id: "vista-lateral", requiereModelo: true, etiqueta: "Lateral", icono: "lateral", ayuda: "Vista lateral", tecla: "3", presentacion: true, pestana: "vista", grupo: "Vistas", primario: true }),
  C({ id: "vista-iso", requiereModelo: true, etiqueta: "Isométrica SO", icono: "iso", ayuda: "Vista isométrica suroeste", tecla: "0", presentacion: true, pestana: "vista", grupo: "Vistas", primario: true }),
  C({ id: "proyeccion", etiqueta: "Perspectiva/Paralela", icono: "perspectiva", ayuda: "Alterna entre proyección en perspectiva y paralela (ortográfica)", tecla: "P", presentacion: true, pestana: "vista", grupo: "Vistas", primario: false, alternable: true }),
  C({ id: "xray", requiereModelo: true, etiqueta: "Rayos X", icono: "rayos-x", ayuda: "Hace translúcido el modelo para ver el interior", tecla: "X", presentacion: true, pestana: "vista", grupo: "Visualización", primario: true, alternable: true }),
  C({ id: "presentacion", etiqueta: "Presentación", icono: "presentacion", ayuda: "Oculta paneles y herramientas; Esc sale", tecla: "T", presentacion: true, pestana: "vista", grupo: "Visualización", primario: false, alternable: true }),
  C({ id: "modo-lienzo", etiqueta: "Modo lienzo", icono: "modo-lienzo", ayuda: "Oculta los paneles laterales para ampliar el lienzo", tecla: "H", modos: ["nav", "medir"], pestana: "vista", grupo: "Visualización", primario: false, alternable: true }),
  C({ id: "ayuda", etiqueta: "Ayuda", icono: "ayuda", ayuda: "Muestra los atajos y los controles del visor", tecla: "?", pestana: "vista", grupo: "Ayuda", primario: false }),
  C({ id: "restablecer-diseno", etiqueta: "Restablecer diseño", icono: "restablecer", ayuda: "Vuelve a los tamaños y paneles por defecto", pestana: "vista", grupo: "Diseño", primario: false }),
  // ---- Modelo (navegación a los paneles)
  C({ id: "abrir-arbol", etiqueta: "Árbol", icono: "arbol", ayuda: "Abre el árbol de elementos", pestana: "modelo", grupo: "Paneles", primario: true }),
  C({ id: "abrir-capas", etiqueta: "Capas", icono: "capas", ayuda: "Abre las capas y su visibilidad", pestana: "modelo", grupo: "Paneles", primario: true }),
  C({ id: "abrir-vistas", etiqueta: "Vistas", icono: "vistas", ayuda: "Abre las vistas guardadas y las versiones", pestana: "modelo", grupo: "Paneles", primario: true }),
  C({ id: "abrir-propiedades", etiqueta: "Propiedades", icono: "propiedades", ayuda: "Abre las propiedades de la selección", pestana: "modelo", grupo: "Paneles", primario: true }),
  C({ id: "abrir-tabla", etiqueta: "Tabla", icono: "tabla", ayuda: "Abre la tabla de elementos", pestana: "modelo", grupo: "Paneles", primario: false }),
  C({ id: "guardar-vista", requiereModelo: true, etiqueta: "Guardar vista", icono: "guardar-vista", ayuda: "Lleva al nombre de la vista nueva para guardar la cámara actual", pestana: "modelo", grupo: "Vistas", primario: false }),
  // ---- Corte
  C({ id: "corte-alternar", requiereModelo: true, etiqueta: "Caja de sección", icono: "caja-seccion", ayuda: "Activa o apaga el corte por caja (E/N/EL)", pestana: "corte", grupo: "Caja", primario: true, alternable: true }),
  C({ id: "corte-ajustar", requiereModelo: true, etiqueta: "Ajustar a selección", icono: "ajustar", ayuda: "Ajusta la caja a la pieza seleccionada", pestana: "corte", grupo: "Caja", primario: true }),
  C({ id: "corte-restablecer", requiereModelo: true, etiqueta: "Restablecer", icono: "restablecer", ayuda: "Apaga el corte y vuelve a la caja del modelo", pestana: "corte", grupo: "Caja", primario: false }),
  C({ id: "corte-editar", requiereModelo: true, etiqueta: "Editar caja", icono: "propiedades", ayuda: "Lleva a los seis valores de la caja (pestaña Corte)", pestana: "corte", grupo: "Caja", primario: false }),
  // ---- Medir
  C({ id: "medir", requiereModelo: true, etiqueta: "Medir", icono: "medir", ayuda: "Mide entre dos puntos con snap (dos clics)", tecla: "M", presentacion: false, pestana: "medir", grupo: "Medición", primario: true, alternable: true }),
  C({ id: "med-copiar", etiqueta: "Copiar mediciones", icono: "copiar", ayuda: "Copia las mediciones en formato técnico", pestana: "medir", grupo: "Medición", primario: true }),
  C({ id: "med-borrar", requiereModelo: true, etiqueta: "Borrar todas", icono: "borrar", ayuda: "Borra todas las mediciones de la sesión", pestana: "medir", grupo: "Medición", primario: false }),
  // ---- Boceto
  C({ id: "boceto", requiereModelo: true, etiqueta: "Boceto", icono: "boceto", ayuda: "Modo boceto 3D: traza rutas y notas sobre el modelo", tecla: "D", pestana: "boceto", grupo: "Modo", primario: true, alternable: true }),
  C({ id: "herr-ruta", requiereModelo: true, etiqueta: "Ruta", icono: "ruta", ayuda: "Herramienta de ruta", pestana: "boceto", grupo: "Herramienta", primario: true, alternable: true }),
  C({ id: "herr-nota", requiereModelo: true, etiqueta: "Nota", icono: "nota", ayuda: "Herramienta de nota", pestana: "boceto", grupo: "Herramienta", primario: true, alternable: true }),
  C({ id: "plano-a", requiereModelo: true, etiqueta: "Plano A", icono: "plano-a", ayuda: "Plano de trabajo automático", tecla: "A", modos: ["boceto"], pestana: "boceto", grupo: "Plano de trabajo", primario: true, alternable: true }),
  C({ id: "plano-h", requiereModelo: true, etiqueta: "Plano H", icono: "plano-h", ayuda: "Plano de trabajo horizontal", tecla: "H", modos: ["boceto"], pestana: "boceto", grupo: "Plano de trabajo", primario: true, alternable: true }),
  C({ id: "plano-v", requiereModelo: true, etiqueta: "Plano V", icono: "plano-v", ayuda: "Plano de trabajo vertical", tecla: "V", modos: ["boceto"], pestana: "boceto", grupo: "Plano de trabajo", primario: true, alternable: true }),
  C({ id: "snap-ciclo", requiereModelo: true, etiqueta: "Snap", icono: "snap", ayuda: "Cambia el modo de snap (Auto, Eje, Superficie)", pestana: "boceto", grupo: "Precisión", primario: true }),
  C({ id: "rest-e", requiereModelo: true, etiqueta: "Eje E", icono: "plano-h", ayuda: "Restringe el trazo al eje E", tecla: "E", modos: ["boceto"], grupo: "Restricción" }),
  C({ id: "rest-n", requiereModelo: true, etiqueta: "Eje N", icono: "plano-h", ayuda: "Restringe el trazo al eje N", tecla: "N", modos: ["boceto"], grupo: "Restricción" }),
  C({ id: "rest-z", requiereModelo: true, etiqueta: "Eje Z", icono: "plano-v", ayuda: "Restringe el trazo al eje Z", tecla: "Z", modos: ["boceto"], grupo: "Restricción" }),
  C({ id: "rest-orto", requiereModelo: true, etiqueta: "Orto", icono: "plano-h", ayuda: "Restringe el trazo a ángulos rectos", tecla: "O", modos: ["boceto"], grupo: "Restricción" }),
  C({ id: "rest-perp", requiereModelo: true, etiqueta: "Perpendicular", icono: "plano-h", ayuda: "Restringe el trazo a la perpendicular del tramo anterior", tecla: "Q", modos: ["boceto"], grupo: "Restricción" }),
  C({ id: "bo-entrada", requiereModelo: true, etiqueta: "Entrada numérica", icono: "teclado", ayuda: "Lleva el foco a la entrada numérica", tecla: "Tab", modos: ["boceto"], grupo: "Entrada" }),
  C({ id: "bo-deshacer", requiereModelo: true, etiqueta: "Deshacer punto", icono: "deshacer", ayuda: "Quita el último punto de la ruta activa", tecla: "Backspace", modos: ["boceto"], grupo: "Entrada" }),
  C({ id: "bo-cerrar", requiereModelo: true, etiqueta: "Cerrar ruta", icono: "enter", ayuda: "Termina la ruta activa", tecla: "Enter", modos: ["boceto"], grupo: "Entrada" }),
  C({ id: "bo-exportar", etiqueta: "Exportar boceto", icono: "exportar", ayuda: "Descarga el boceto como JSON", pestana: "boceto", grupo: "Salida", primario: false }),
  C({ id: "bo-limpiar", requiereModelo: true, etiqueta: "Limpiar boceto", icono: "borrar", ayuda: "Borra todos los elementos del boceto", pestana: "boceto", grupo: "Salida", primario: false }),
  // ---- Comparar
  C({ id: "comparar", requiereModelo: true, etiqueta: "Comparar A/B", icono: "comparar", ayuda: "Colorea el modelo según los cambios entre dos versiones de diseño", pestana: "comparar", grupo: "Comparación", primario: true, alternable: true }),
  C({ id: "cmp-ver-a", etiqueta: "Ver lado A", icono: "versiones", ayuda: "Carga la versión del lado A de la comparación", pestana: "comparar", grupo: "Comparación", primario: false }),
  C({ id: "cmp-ver-b", etiqueta: "Ver lado B", icono: "versiones", ayuda: "Carga la versión del lado B de la comparación", pestana: "comparar", grupo: "Comparación", primario: false }),
  C({ id: "abrir-leyenda", etiqueta: "Leyenda", icono: "leyenda", ayuda: "Abre la leyenda y el coloreo por atributo", pestana: "comparar", grupo: "Coloreo", primario: true }),
  // ---- Resultados: sin comandos (el motor hidráulico no está integrado al visor)
  // ---- Transversal (botones del título)
  C({ id: "dock-izq", etiqueta: "Panel izquierdo", icono: "dock-izq", ayuda: "Muestra u oculta el panel izquierdo (árbol, capas, vistas)", grupo: "Paneles" }),
  C({ id: "dock-inf", etiqueta: "Panel inferior", icono: "dock-inf", ayuda: "Muestra u oculta el panel inferior (tabla, leyenda, mensajes)", grupo: "Paneles" }),
  C({ id: "dock-der", etiqueta: "Panel derecho", icono: "dock-der", ayuda: "Muestra u oculta el panel derecho (propiedades, medición, boceto)", grupo: "Paneles" }),
  C({ id: "esc", etiqueta: "Cancelar", icono: "cerrar", ayuda: "Cancela la acción en curso, limpia la selección o sale de la presentación", tecla: "Escape", presentacion: true, grupo: "General" }),
];

const porId = new Map(COMANDOS.map((c) => [c.id, c]));

export function comando(id: string): Comando {
  const c = porId.get(id);
  if (!c) throw new Error(`comando desconocido: ${id}`);
  return c;
}

/** Normaliza KeyboardEvent.key: las letras a mayúscula, el resto igual. */
export function normalizarTecla(k: string): string {
  return k.length === 1 ? k.toUpperCase() : k;
}

/** R-10 (7e): true si el comando necesita un modelo cargado (id desconocido: false). */
export const requiereModelo = (id: string): boolean => porId.get(id)?.requiereModelo === true;

export const modosDe = (c: Comando): readonly ModoApp[] => c.modos ?? MODOS;

/** Comando que atiende `tecla` en un modo (y en presentación solo los marcados). Con ambigüedad, el que declara menos modos (más específico) gana. */
export function comandoDeTecla(tecla: string, modo: ModoApp, presentacion = false): Comando | null {
  const cand = COMANDOS.filter((c) => c.tecla === tecla && modosDe(c).includes(modo) && (!presentacion || c.presentacion));
  if (!cand.length) return null;
  return cand.sort((a, b) => modosDe(a).length - modosDe(b).length)[0];
}

/** Teclas activas en un modo (para pruebas de duplicados y para la ayuda). */
export function atajosDeModo(modo: ModoApp): Array<{ tecla: string; id: string }> {
  return COMANDOS.filter((c) => c.tecla && modosDe(c).includes(modo)).map((c) => ({ tecla: c.tecla!, id: c.id }));
}

/** Teclas repetidas dentro de un mismo modo (debe ser vacío). */
export function atajosDuplicados(comandos: readonly Comando[] = COMANDOS): string[] {
  const out: string[] = [];
  for (const modo of MODOS) {
    const vistos = new Map<string, string>();
    for (const c of comandos) {
      if (!c.tecla || !modosDe(c).includes(modo)) continue;
      const previo = vistos.get(c.tecla);
      if (previo) out.push(`${modo}: «${c.tecla}» en ${previo} y ${c.id}`);
      else vistos.set(c.tecla, c.id);
    }
  }
  return out;
}

export function idsDuplicados(comandos: readonly Comando[] = COMANDOS): string[] {
  const vistos = new Set<string>();
  const dup: string[] = [];
  for (const c of comandos) {
    if (vistos.has(c.id)) dup.push(c.id);
    vistos.add(c.id);
  }
  return dup;
}

export const nombreTecla = (t: string): string => (t === "Escape" ? "Esc" : t);

/** Texto de la ayuda por tecla: «Z zoom extensión», agrupado en general y boceto. */
export function lineasAyuda(): { general: Array<{ tecla: string; texto: string }>; boceto: Array<{ tecla: string; texto: string }> } {
  const f = (c: Comando) => ({ tecla: nombreTecla(c.tecla!), texto: c.etiqueta.toLowerCase() });
  const conTecla = COMANDOS.filter((c) => c.tecla);
  return {
    general: conTecla.filter((c) => !(modosDe(c).length === 1 && modosDe(c)[0] === "boceto")).map(f),
    boceto: conTecla.filter((c) => modosDe(c).length === 1 && modosDe(c)[0] === "boceto").map(f),
  };
}

/** Texto del tooltip: etiqueta, descripción y atajo. */
export function textoTooltip(c: Comando): { titulo: string; detalle: string; atajo: string } {
  return { titulo: c.etiqueta, detalle: c.ayuda, atajo: c.tecla ? nombreTecla(c.tecla) : "" };
}
