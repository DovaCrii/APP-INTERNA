// Caja de corte en X, Y, Z locales (m), con la caja del visor sobre un marco identidad (geo-core sin cambios).
import * as THREE from "three";
import { aristasCaja, planosDeCaja, validarCaja, type Caja } from "../corte/caja";
import { MarcoEscena } from "../geo-core/marco-escena";
import type { Escena } from "../scene/escena";
import { colorToken } from "../ui/tokens";
import type { Manifiesto } from "./manifiesto";
import type { Modelo } from "./modelo";
import { centroMm } from "./nube";

/** `centro`: el origen de la escena en mm locales; sin él, el centro de la caja del paquete. */
export function marcoLocal(m: Manifiesto, centro: [number, number, number] = centroMm(m)): MarcoEscena {
  return new MarcoEscena({ e0_m: 0, n0_m: 0, h0_m: 0, rotacion_deg: 0, factor_escala: 1 }, centro);
}

/** Caja del paquete, redondeada hacia afuera al milímetro. */
export function cajaInicial(m: Pick<Manifiesto, "caja_local_m">): Caja {
  const { min, max } = m.caja_local_m;
  const abajo = (v: number) => Math.floor(v * 1000) / 1000;
  const arriba = (v: number) => Math.ceil(v * 1000) / 1000;
  return {
    e_min_m: abajo(min[0]), e_max_m: arriba(max[0]),
    n_min_m: abajo(min[1]), n_max_m: arriba(max[1]),
    el_min_m: abajo(min[2]), el_max_m: arriba(max[2]),
  }; // fmt: skip
}

export class CajaCorte {
  private aristas: THREE.LineSegments | null = null;
  private marco: MarcoEscena;
  activa = false;

  constructor(
    private esc: Escena,
    private modelo: Modelo,
    m: Manifiesto,
    centro?: [number, number, number],
  ) {
    this.marco = marcoLocal(m, centro);
  }

  /** Devuelve el motivo del rechazo, o null si quedó aplicada. */
  aplicar(c: Caja): string | null {
    const motivo = validarCaja(c, ["X", "Y", "Z"]);
    if (motivo) return motivo;
    this.apagar();
    this.modelo.cortar(planosDeCaja(c, this.marco));
    const g = new THREE.BufferGeometry().setFromPoints(aristasCaja(c, this.marco));
    this.aristas = new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: colorToken("escena-corte") }));
    this.esc.overlay.add(this.aristas);
    this.activa = true;
    this.esc.pedirRender();
    return null;
  }

  apagar(): void {
    if (this.aristas) {
      this.aristas.removeFromParent();
      this.aristas.geometry.dispose();
      (this.aristas.material as THREE.Material).dispose();
      this.aristas = null;
    }
    this.activa = false;
    this.modelo.cortar([]);
    this.esc.pedirRender();
  }
}
