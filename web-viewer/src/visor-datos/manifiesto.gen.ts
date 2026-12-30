// GENERADO por scripts/gen_tipos_visor.py desde contracts/schemas/viewer-package-1. No editar.
// Regenerar: pixi run gen-tipos-visor
// Condiciones del esquema no expresadas en el tipo:
//   allOf[0] si {"tipo":{"const":"NUBE"}}
//   allOf[1] si {"tipo":{"const":"IFC"}}
//   allOf[2] si {"es_fixture":{"const":true}}
//   allOf[3] si {"origen":{"properties":{"formato":{"enum":["LAS","LAZ"]}},"required":["formato"]}}
//   allOf[4] si {"origen":{"properties":{"formato":{"enum":["E57"]}},"required":["formato"]}}

export interface ManifiestoPaquete {
  schema: "jej.viewer-package/1";
  id: string;
  es_fixture: boolean;
  tipo: "NUBE" | "IFC";
  unidad: "m";
  origen_local_m: [number, number, number];
  origen: {
    nombre: string;
    formato: "LAS" | "LAZ" | "E57" | "IFC";
    sha256: string;
    tamano_bytes: number;
    unidad_lineal: {
      nombre: string;
      factor_a_m: number;
      fuente: string;
    };
    trae_crs: boolean;
  };
  herramientas: {
    nombre: string;
    version: string;
    sha256?: string;
  }[];
  parametros: ({
    nombre: string;
    valor: number | string | boolean;
    unidad: string;
    fuente: string;
  })[];
  entrada: string;
  archivos: {
    ruta: string;
    tamano_bytes: number;
    sha256: string;
  }[];
  nube?: {
    formato: "POTREE2";
    codificacion: "DEFAULT";
    resolucion: {
      paso_guardado_m: 7.62939453125e-06;
      original: {
        paso_m: [number, number, number];
        desplazamiento_m: [number, number, number];
      } | null;
      error_guardado_max_mm: number;
      fuente: string;
    };
    atributos: ("color" | "intensidad")[];
    puntos_validos_adim: number;
    puntos_publicados_adim: number;
    puntos_invalidos_adim: number;
    escaneos_adim: number | null;
    imagenes_no_mostradas_adim: number;
  };
  ifc?: {
    esquema: string;
    elementos_con_geometria_adim: number;
    elementos_publicados_adim: number;
    omitidos: ({
      global_id: string;
      codigo: "GEOMETRIA_FALLIDA" | "SIN_TRIANGULOS" | "HUECO" | "ESPACIO";
      detalle?: string;
    })[];
    formato: "3DTILES_1_1_GLB";
    bloque_adim: number;
    distancia_max_al_origen_m: number;
  };
  que_no_demuestra: string[];
  caja_local_m: {
    min: [number, number, number];
    max: [number, number, number];
  };
}
