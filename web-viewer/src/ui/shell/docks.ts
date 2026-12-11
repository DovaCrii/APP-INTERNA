// Docks con pestañas (v3 T8): tres listas de pestañas (izquierda, derecha, inferior) sobre los mismos paneles, que se pueden mover entre docks
// desde el menú «⋯» (alternativa sin arrastre, WCAG 2.5.7). Los paneles son los de v2 y no se rediseñan por dentro. La ubicación vive en memoria:
// «Restablecer diseño» la devuelve al defecto (no se persiste, ficha: layout = tamaños y estado abierto).
import { el } from "../dom";
import { icono } from "../iconos";
import { Pestanas } from "../pestanas";
import { PRESETS_ANCHO } from "./layout";
import { abrirMenu, type ItemMenu } from "./menu";

export type RegionDock = "izq" | "der" | "inf";
export const NOMBRE_REGION: Record<RegionDock, string> = { izq: "Izquierda", der: "Derecha", inf: "Abajo" };

const ADJETIVO: Record<RegionDock, string> = { izq: "izquierdo", der: "derecho", inf: "inferior" };

export interface DefPanel {
  id: string;
  etiqueta: string;
  /** id de la sección que hace de tabpanel. */
  panel: string;
  defecto: RegionDock;
}

export interface OpcionesDocks {
  listas: Record<RegionDock, HTMLElement>;
  cuerpos: Record<RegionDock, HTMLElement>;
  /** Botón «⋯» de cada dock. */
  menus: Record<RegionDock, HTMLElement>;
  paneles: DefPanel[];
  iniciales: Record<RegionDock, string>;
  anchoActual(region: "izq" | "der"): number;
  fijarAncho(region: "izq" | "der", px: number): void;
  /** Se llama tras cambiar de pestaña o mover un panel. */
  alCambiar(region: RegionDock, id: string): void;
  /** Tras mover un panel a mano: ubicaciones que difieren del defecto, para persistirlas (D-16). */
  alMover?(movidos: Record<string, RegionDock>): void;
  /** Predicado de desborde por dock (p. ej. cabecera del dock inferior sin ancho): mientras sea true se pasan pestañas al «⋯». */
  desborda?: Partial<Record<RegionDock, () => boolean>>;
}

export class Docks {
  readonly tabs: Record<RegionDock, Pestanas>;
  private ubic = new Map<string, RegionDock>();
  private defs = new Map<string, DefPanel>();

  constructor(private o: OpcionesDocks) {
    for (const p of o.paneles) {
      this.defs.set(p.id, p);
      this.ubic.set(p.id, p.defecto);
    }
    const crear = (r: RegionDock) =>
      new Pestanas(
        o.listas[r],
        o.paneles.filter((p) => p.defecto === r),
        o.iniciales[r],
        (id) => o.alCambiar(r, id),
        undefined,
        o.desborda?.[r] ? { desborda: o.desborda[r] } : undefined,
      );
    this.tabs = { izq: crear("izq"), der: crear("der"), inf: crear("inf") };
    for (const r of ["izq", "der", "inf"] as const) {
      const b = o.menus[r];
      b.replaceChildren(icono("mas"));
      b.setAttribute("aria-haspopup", "menu");
      b.setAttribute("aria-expanded", "false");
      b.addEventListener("click", () => this.abrirMenu(r));
    }
  }

  ubicacion(id: string): RegionDock | null {
    return this.ubic.get(id) ?? null;
  }

  /** Muestra el panel en su dock (selecciona su pestaña); `enfocar` deja el foco en ella. */
  seleccionar(id: string, enfocar = false): RegionDock | null {
    const r = this.ubicacion(id);
    if (r) this.tabs[r].seleccionar(id, enfocar);
    return r;
  }

  /** Cambia el texto de la pestaña de un panel (D-12: «Mensajes (n)»). */
  etiquetar(id: string, texto: string, conError = false): void {
    const r = this.ubicacion(id);
    if (r) this.tabs[r].etiquetar(id, texto, conError);
  }

  /** Mueve un panel a otro dock y lo deja seleccionado en él. */
  mover(id: string, destino: RegionDock, ordenado = false): void {
    const origen = this.ubicacion(id);
    const def = this.defs.get(id);
    if (!origen || !def || origen === destino) return;
    const cuerpo = this.o.cuerpos[destino];
    this.tabs[origen].quitar(id);
    cuerpo.appendChild(document.getElementById(def.panel)!);
    // al restablecer, la pestaña vuelve a su lugar de origen (orden del registro); al mover a mano llega al final
    const orden = this.o.paneles.map((p) => p.id);
    const indice = ordenado ? this.tabs[destino].ids().filter((x) => orden.indexOf(x) < orden.indexOf(id)).length : undefined;
    this.tabs[destino].agregar(def, indice);
    this.ubic.set(id, destino);
    this.tabs[destino].seleccionar(id, true);
    this.o.alCambiar(destino, id);
    this.o.alCambiar(origen, this.tabs[origen].actual);
    this.o.alMover?.(this.movidos());
  }

  /** Paneles fuera de su dock por defecto. */
  movidos(): Record<string, RegionDock> {
    const m: Record<string, RegionDock> = {};
    for (const p of this.o.paneles) {
      const u = this.ubicacion(p.id);
      if (u && u !== p.defecto) m[p.id] = u;
    }
    return m;
  }

  /** Aplica ubicaciones guardadas (al iniciar) sin volver a persistirlas. */
  aplicar(mapa: Record<string, RegionDock>): void {
    const alMover = this.o.alMover;
    this.o.alMover = undefined;
    try {
      for (const [id, r] of Object.entries(mapa)) this.mover(id, r, true);
    } finally {
      this.o.alMover = alMover;
    }
  }

  /** Devuelve todos los paneles a su dock por defecto. */
  restablecer(): void {
    for (const p of this.o.paneles) if (this.ubicacion(p.id) !== p.defecto) this.mover(p.id, p.defecto, true);
  }

  private itemsMenu(r: RegionDock): ItemMenu[] {
    const id = this.tabs[r].actual;
    const items: ItemMenu[] = [];
    for (const d of this.tabs[r].ocultas()) items.push({ grupo: "Más pestañas", etiqueta: d.etiqueta, accion: () => this.tabs[r].seleccionar(d.id, true) }); // C-5: las que no caben con >= 4 caracteres
    if (id) for (const d of ["izq", "der", "inf"] as const) if (d !== r) items.push({ grupo: "Mover a", etiqueta: NOMBRE_REGION[d], accion: () => this.mover(id, d) });
    if (r !== "inf") {
      const actual = this.o.anchoActual(r);
      for (const [nombre, px] of Object.entries(PRESETS_ANCHO[r])) items.push({ grupo: "Ancho", etiqueta: `${nombre} · ${px} px`, marcado: actual === px, accion: () => this.o.fijarAncho(r, px) });
    }
    return items;
  }

  private abrirMenu(r: RegionDock): void {
    const etiqueta = `Opciones del panel ${ADJETIVO[r]}`;
    abrirMenu(this.o.menus[r], etiqueta, this.itemsMenu(r), `menu-dock-${r}`);
  }
}

/** Crea el botón «⋯» (accesible, solo ícono con nombre) de un dock. */
export function botonMenuDock(id: string, region: RegionDock): HTMLButtonElement {
  return el("button", { type: "button", id, class: "btn-icono dock-menu", "aria-label": `Opciones del panel ${ADJETIVO[region]}` }, icono("mas"));
}
