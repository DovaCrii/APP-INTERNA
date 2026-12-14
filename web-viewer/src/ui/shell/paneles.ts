// Registro único de los paneles de los docks (D-16): lo usan app.ts (pestañas), el validador de layout (IDs conocidos) y las pruebas.
import type { DefPanel } from "./docks";

export const PANELES: DefPanel[] = [
  { id: "estructura", etiqueta: "Árbol", panel: "estructura", defecto: "izq" },
  { id: "capas", etiqueta: "Capas", panel: "capas", defecto: "izq" },
  { id: "vistas", etiqueta: "Vistas", panel: "vistas", defecto: "izq" },
  { id: "propiedades", etiqueta: "Propiedades", panel: "propiedades", defecto: "der" },
  { id: "medicion", etiqueta: "Medición", panel: "medicion", defecto: "der" },
  { id: "corte", etiqueta: "Corte", panel: "corte", defecto: "der" },
  { id: "boceto", etiqueta: "Boceto", panel: "boceto", defecto: "der" },
  { id: "tabla", etiqueta: "Tabla", panel: "tabla", defecto: "inf" },
  { id: "leyenda", etiqueta: "Leyenda", panel: "leyenda", defecto: "inf" },
  { id: "resultados", etiqueta: "Resultados", panel: "resultados", defecto: "inf" },
  { id: "mensajes", etiqueta: "Mensajes", panel: "mensajes", defecto: "inf" },
];

export const IDS_PANELES: readonly string[] = PANELES.map((p) => p.id);
