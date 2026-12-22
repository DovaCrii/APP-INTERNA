// Guardia de marcos de la comparación C1 en el visor (ADR 0032, R4). Mismas reglas que
// georref_estado.comparables del kernel, con los estados que trae el paquete; la paridad la fija test/comparables.test.ts.
import { COMPARACION_MISMO_CRS } from "../app/permisos";
import { elegirMarco, type GeoDoc, type MarcoDoc, type Paquete } from "../app/marcos";

export interface Comparabilidad {
  comparable: boolean;
  via: "MISMO_MARCO" | "VINCULO" | "MISMO_CRS" | null;
  preliminar: boolean;
  motivo: string;
  vinculoId?: string;
}

const NO: Comparabilidad = { comparable: false, via: null, preliminar: false, motivo: "marcos distintos" };

/** Marco de una versión según su georreferencia; sin `marcos[]`, el id de la georreferencia. */
export function marcoDeLado(geo: GeoDoc, paquete: Paquete): string | null {
  return paquete.declara ? elegirMarco(geo, paquete.marcos).id : (geo.id ?? null);
}

function mismoCrs(a: MarcoDoc, b: MarcoDoc): boolean {
  const va = a.crs_vertical;
  const vb = b.crs_vertical;
  return (
    a.crs_horizontal.epsg === b.crs_horizontal.epsg &&
    va.descripcion !== "" &&
    va.descripcion !== "PENDIENTE" &&
    va.descripcion === vb.descripcion &&
    va.epsg === vb.epsg &&
    va.modelo_geoide === vb.modelo_geoide
  );
}

/** ¿Se pueden comparar por coordenadas los marcos `a` y `b` (ids)? Sin saber alguno, no. */
export function comparabilidad(a: string | null, b: string | null, paquete: Paquete): Comparabilidad {
  if (a === null || b === null) return NO;
  if (a === b) return { comparable: true, via: "MISMO_MARCO", preliminar: false, motivo: "" };
  const v = paquete.vinculos.find((x) => x.estado === "CONFIRMADO" && ((x.marco_origen_id === a && x.marco_destino_id === b) || (x.marco_origen_id === b && x.marco_destino_id === a)));
  if (v) return { comparable: true, via: "VINCULO", preliminar: false, motivo: "", vinculoId: v.id };
  const ma = paquete.marcos.find((m) => m.id === a);
  const mb = paquete.marcos.find((m) => m.id === b);
  if (ma && mb && COMPARACION_MISMO_CRS[ma.estado_georreferencia][mb.estado_georreferencia] === "PRELIMINAR" && mismoCrs(ma, mb))
    return { comparable: true, via: "MISMO_CRS", preliminar: true, motivo: "" };
  return NO;
}
