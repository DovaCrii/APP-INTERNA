// GENERADO por scripts/gen_tipos_visor.py desde contracts/schemas/viewer-note-1. No editar.
// Regenerar: pixi run gen-tipos-visor
// Condiciones del esquema no expresadas en el tipo:
//   allOf[0] si {"ancla":{"properties":{"tipo":{"const":"PUNTO"}}}}
//   allOf[1] si {"ancla":{"properties":{"tipo":{"const":"ELEMENTO"}}}}
//   allOf[2] si {"ancla":{"properties":{"tipo":{"const":"MEDIDA"}}}}

export interface NotaVisor {
  schema: "jej.viewer-note/1";
  id: string;
  es_fixture: boolean;
  paquete: {
    uuid: string;
    version: number;
    manifiesto_sha256: string;
    tipo: "NUBE" | "IFC";
    unidad: "m";
    origen_local_m: [number, number, number];
  };
  texto: string;
  ancla: {
    tipo: "PUNTO" | "ELEMENTO" | "MEDIDA";
    punto_local_m?: [number, number, number];
    elementos?: [{
      global_id: string;
      clase_ifc: string;
      nombre: string | null;
    }];
    puntos_local_m?: [[number, number, number], [number, number, number]];
    avisos?: ("CARGA_INCOMPLETA" | "DETALLE_REDUCIDO" | "SUPERFICIE_TRIANGULADA")[];
  };
  vista: {
    posicion_local_m: [number, number, number];
    mira_local_m: [number, number, number];
    paralela: boolean;
  };
  que_no_demuestra: string[];
}
