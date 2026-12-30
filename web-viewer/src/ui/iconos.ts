// Íconos del visor v3: Tabler (MIT, @tabler/icons 3.57.0, solo trazo) más íconos CAD propios en la misma rejilla de 24 px
// (src/ui/iconos/cad/*.svg: caja de sección, Rayos X, planos A/H/V y snap). Todo `currentColor`, sin CDN ni fuentes de íconos.
// El SVG se interpreta con DOMParser (no innerHTML) y se clona: el marcado viene del propio paquete, nunca de datos del modelo.
import t1 from "@tabler/icons/outline/arrows-maximize.svg?raw";
import t2 from "@tabler/icons/outline/focus-centered.svg?raw";
import t3 from "@tabler/icons/outline/focus-2.svg?raw";
import t4 from "@tabler/icons/outline/box-align-top.svg?raw";
import t5 from "@tabler/icons/outline/box-align-bottom.svg?raw";
import t6 from "@tabler/icons/outline/box-align-right.svg?raw";
import t7 from "@tabler/icons/outline/cube.svg?raw";
import t8 from "@tabler/icons/outline/perspective.svg?raw";
import t9 from "@tabler/icons/outline/perspective-off.svg?raw";
import t10 from "@tabler/icons/outline/presentation.svg?raw";
import t11 from "@tabler/icons/outline/layout-sidebar.svg?raw";
import t12 from "@tabler/icons/outline/help-circle.svg?raw";
import t13 from "@tabler/icons/outline/sun-moon.svg?raw";
import t14 from "@tabler/icons/outline/settings.svg?raw";
import t15 from "@tabler/icons/outline/ruler-measure.svg?raw";
import t16 from "@tabler/icons/outline/copy.svg?raw";
import t17 from "@tabler/icons/outline/trash.svg?raw";
import t18 from "@tabler/icons/outline/pencil.svg?raw";
import t19 from "@tabler/icons/outline/route.svg?raw";
import t20 from "@tabler/icons/outline/note.svg?raw";
import t21 from "@tabler/icons/outline/download.svg?raw";
import t22 from "@tabler/icons/outline/git-compare.svg?raw";
import t23 from "@tabler/icons/outline/palette.svg?raw";
import t24 from "@tabler/icons/outline/stack-2.svg?raw";
import t25 from "@tabler/icons/outline/bookmarks.svg?raw";
import t26 from "@tabler/icons/outline/camera.svg?raw";
import t27 from "@tabler/icons/outline/versions.svg?raw";
import t28 from "@tabler/icons/outline/list-tree.svg?raw";
import t29 from "@tabler/icons/outline/table.svg?raw";
import t30 from "@tabler/icons/outline/list-details.svg?raw";
import t31 from "@tabler/icons/outline/chart-line.svg?raw";
import t32 from "@tabler/icons/outline/terminal-2.svg?raw";
import t33 from "@tabler/icons/outline/adjustments.svg?raw";
import t34 from "@tabler/icons/outline/alert-circle.svg?raw";
import t35 from "@tabler/icons/outline/alert-triangle.svg?raw";
import t36 from "@tabler/icons/outline/circle-check.svg?raw";
import t37 from "@tabler/icons/outline/info-circle.svg?raw";
import t38 from "@tabler/icons/outline/flask.svg?raw";
import t39 from "@tabler/icons/outline/dots.svg?raw";
import t40 from "@tabler/icons/outline/x.svg?raw";
import t41 from "@tabler/icons/outline/search.svg?raw";
import t42 from "@tabler/icons/outline/sort-ascending.svg?raw";
import t43 from "@tabler/icons/outline/sort-descending.svg?raw";
import t44 from "@tabler/icons/outline/arrows-sort.svg?raw";
import t45 from "@tabler/icons/outline/chevron-down.svg?raw";
import t46 from "@tabler/icons/outline/chevron-right.svg?raw";
import t47 from "@tabler/icons/outline/chevron-up.svg?raw";
import t48 from "@tabler/icons/outline/restore.svg?raw";
import t49 from "@tabler/icons/outline/arrow-back-up.svg?raw";
import t50 from "@tabler/icons/outline/corner-down-left.svg?raw";
import t51 from "@tabler/icons/outline/layout-sidebar-right.svg?raw";
import t52 from "@tabler/icons/outline/layout-bottombar.svg?raw";
import t53 from "@tabler/icons/outline/keyboard.svg?raw";
import t54 from "@tabler/icons/outline/filter.svg?raw";
import t55 from "@tabler/icons/outline/history.svg?raw";
import t56 from "@tabler/icons/outline/link.svg?raw";
import c_caja_seccion from "./iconos/cad/caja-seccion.svg?raw";
import c_rayos_x from "./iconos/cad/rayos-x.svg?raw";
import c_plano_a from "./iconos/cad/plano-a.svg?raw";
import c_plano_h from "./iconos/cad/plano-h.svg?raw";
import c_plano_v from "./iconos/cad/plano-v.svg?raw";
import c_snap from "./iconos/cad/snap.svg?raw";

export const ICONOS = {
  "zoom-ext": t1,
  "enfocar": t2,
  "ajustar": t3,
  "planta": t4,
  "frontal": t5,
  "lateral": t6,
  "iso": t7,
  "perspectiva": t8,
  "paralela": t9,
  "presentacion": t10,
  "modo-lienzo": t11,
  "ayuda": t12,
  "tema": t13,
  "densidad": t14,
  "medir": t15,
  "copiar": t16,
  "borrar": t17,
  "boceto": t18,
  "ruta": t19,
  "nota": t20,
  "exportar": t21,
  "comparar": t22,
  "colorear": t23,
  "capas": t24,
  "vistas": t25,
  "guardar-vista": t26,
  "versiones": t27,
  "arbol": t28,
  "tabla": t29,
  "leyenda": t30,
  "resultados": t31,
  "mensajes": t32,
  "propiedades": t33,
  "error": t34,
  "aviso": t35,
  "ok": t36,
  "info": t37,
  "fixture": t38,
  "mas": t39,
  "cerrar": t40,
  "buscar": t41,
  "ord-asc": t42,
  "ord-desc": t43,
  "ord": t44,
  "abajo": t45,
  "derecha": t46,
  "arriba": t47,
  "restablecer": t48,
  "deshacer": t49,
  "enter": t50,
  "dock-izq": t11,
  "dock-der": t51,
  "dock-inf": t52,
  "teclado": t53,
  "filtro": t54,
  "historial": t55,
  "enlace": t56,
  "caja-seccion": c_caja_seccion,
  "rayos-x": c_rayos_x,
  "plano-a": c_plano_a,
  "plano-h": c_plano_h,
  "plano-v": c_plano_v,
  "snap": c_snap,
} as const;

export type NombreIcono = keyof typeof ICONOS;

export const NOMBRES_ICONO = Object.keys(ICONOS) as NombreIcono[];

const cache = new Map<string, SVGElement>();

/** Ícono decorativo (aria-hidden): el significado va siempre en una etiqueta de texto o en aria-label del botón que lo contiene. */
export function icono(nombre: NombreIcono, clase = ""): SVGElement {
  return dibujar(nombre, ICONOS[nombre], clase);
}

/** Dibuja un SVG del propio paquete (nunca datos del modelo); `nombre` identifica la caché y la clase. */
export function dibujar(nombre: string, svg: string, clase = ""): SVGElement {
  let base = cache.get(nombre);
  if (!base) {
    const doc = new DOMParser().parseFromString(svg, "image/svg+xml");
    base = document.importNode(doc.documentElement, true) as unknown as SVGElement;
    base.removeAttribute("width");
    base.removeAttribute("height");
    base.setAttribute("aria-hidden", "true");
    base.setAttribute("focusable", "false");
    cache.set(nombre, base);
  }
  const n = base.cloneNode(true) as SVGElement;
  n.setAttribute("class", `icono icono-${nombre}${clase ? ` ${clase}` : ""}`);
  return n;
}