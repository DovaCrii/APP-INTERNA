// GENERADO por scripts/gen_visor_fx.py desde contracts/fixtures/georref/matriz_permisos.json. No editar.
export const ESTADOS = [
  "PENDIENTE_DECLARAR",
  "SIN_GEOREFERENCIA",
  "LOCAL_DECLARADO",
  "VINCULADO",
  "EPSG_DECLARADO",
  "EPSG_VALIDADO",
] as const;
export type EstadoGeorref = (typeof ESTADOS)[number];

export interface Permisos {
  coordenadas_absolutas: "NO" | "SI" | "SI_CON_AVISO";
  coordenadas_locales: false | true;
  medir_distancias: true;
  coordenadas_mandante: false | true;
  exportar_sig: false | true;
  c1_requiere_mismo_marco_o_vinculo: true;
}

export const PERMISOS: Readonly<Record<EstadoGeorref, Permisos>> = {
  PENDIENTE_DECLARAR: { coordenadas_absolutas: "NO", coordenadas_locales: true, medir_distancias: true, coordenadas_mandante: false, exportar_sig: false, c1_requiere_mismo_marco_o_vinculo: true },
  SIN_GEOREFERENCIA: { coordenadas_absolutas: "NO", coordenadas_locales: true, medir_distancias: true, coordenadas_mandante: false, exportar_sig: false, c1_requiere_mismo_marco_o_vinculo: true },
  LOCAL_DECLARADO: { coordenadas_absolutas: "NO", coordenadas_locales: true, medir_distancias: true, coordenadas_mandante: false, exportar_sig: false, c1_requiere_mismo_marco_o_vinculo: true },
  VINCULADO: { coordenadas_absolutas: "SI_CON_AVISO", coordenadas_locales: false, medir_distancias: true, coordenadas_mandante: false, exportar_sig: false, c1_requiere_mismo_marco_o_vinculo: true },
  EPSG_DECLARADO: { coordenadas_absolutas: "SI_CON_AVISO", coordenadas_locales: false, medir_distancias: true, coordenadas_mandante: false, exportar_sig: false, c1_requiere_mismo_marco_o_vinculo: true },
  EPSG_VALIDADO: { coordenadas_absolutas: "SI", coordenadas_locales: false, medir_distancias: true, coordenadas_mandante: true, exportar_sig: true, c1_requiere_mismo_marco_o_vinculo: true },
};
