// Teselas 3D Tiles 1.1 del IFC dentro de la Escena del visor. Coordenadas del tileset en metros locales.
import * as THREE from "three";
import { TilesRenderer } from "3d-tiles-renderer/three";
import { dentroDeCaja } from "../corte/caja";
import type { BBox } from "../nav/vistas";
import type { Escena } from "../scene/escena";
import { colorToken } from "../ui/tokens";
import type { Fuente } from "./fuente";
import type { Manifiesto } from "./manifiesto";
import type { Modelo, Toque } from "./modelo";
import { centroMm, soltarCache } from "./nube";

const ID = "_feature_id_0"; // three pasa a minúsculas los atributos propios del GLB

export class Ifc implements Modelo {
  readonly tiles: TilesRenderer;
  private contenedor = new THREE.Group();
  private planos: THREE.Plane[] = [];
  private pendiente = false;
  private resaltes: THREE.Mesh[] = [];
  private elegido: number | null = null;
  alCambiar: () => void = () => {};
  delegar: (() => void) | null = null;

  constructor(
    private esc: Escena,
    fuente: Fuente,
    m: Manifiesto,
    /** Punto del archivo (mm) que va al origen de la escena; sin él, el centro de su caja. */
    private readonly centro: [number, number, number] = centroMm(m),
  ) {
    this.tiles = new TilesRenderer(new URL(m.entrada, fuente.base).href);
    this.tiles.registerPlugin({ name: "GUARDA_DATOS", priority: -2000, fetchData: (url: string, o: RequestInit) => fuente.pedir(url, o) } as never);
    this.contenedor.scale.setScalar(1000);
    this.contenedor.position.set(-centro[0], -centro[1], -centro[2]);
    this.contenedor.add(this.tiles.group);
    esc.raiz.add(this.contenedor);
    this.contenedor.updateMatrixWorld(true);
    this.tiles.errorTarget = 0; // un solo nivel: se cargan todas las teselas visibles
    this.tiles.addEventListener("load-model", (e: { scene: THREE.Object3D }) => {
      e.scene.traverse((o) => o instanceof THREE.Mesh && !o.userData.resalte && this.vestir(o));
      this.destacar(this.elegido);
      this.actualizar();
    });
    for (const ev of ["needs-update", "load-tileset", "tile-visibility-change"] as const) this.tiles.addEventListener(ev, () => this.actualizar());
  }

  actualizar(): void {
    if (this.delegar) return this.delegar();
    if (this.pendiente) return;
    this.pendiente = true;
    requestAnimationFrame(() => {
      this.pendiente = false;
      this.refrescar();
      this.esc.pedirRender();
      this.alCambiar();
    });
  }

  refrescar(): void {
    const cam = this.esc.camara;
    this.tiles.setCamera(cam);
    for (const otra of [this.esc.persp, this.esc.orto]) if (otra !== cam) this.tiles.deleteCamera(otra);
    this.tiles.setResolutionFromRenderer(cam, this.esc.renderer);
    this.contenedor.updateMatrixWorld(true);
    this.tiles.update();
  }

  mostrar(si: boolean): void {
    this.contenedor.visible = si;
    if (!si) soltarCache(this.tiles);
    this.destacar(this.elegido);
  }

  get rechazadas(): number {
    return (this.tiles as unknown as { stats: { refused: number } }).stats.refused;
  }

  get cargando(): boolean {
    const s = (this.tiles as unknown as { stats: { downloading: number; parsing: number; queued: number } }).stats;
    return !this.tiles.root || s.downloading + s.parsing + s.queued > 0;
  }

  get hayDatos(): boolean {
    return this.mallas().length > 0;
  }

  private mallas(): THREE.Mesh[] {
    const r: THREE.Mesh[] = [];
    if (this.contenedor.visible) this.tiles.group.traverseVisible((o) => o instanceof THREE.Mesh && !o.userData.resalte && r.push(o));
    return r;
  }

  private vestir(malla: THREE.Mesh): void {
    const material = malla.material as THREE.Material;
    material.clippingPlanes = this.planos.length ? this.planos : null;
    material.needsUpdate = true;
  }

  cortar(planos: THREE.Plane[]): void {
    this.planos = planos;
    this.tiles.forEachLoadedModel((s: THREE.Object3D) => s.traverse((o) => o instanceof THREE.Mesh && !o.userData.resalte && this.vestir(o)));
    this.destacar(this.elegido);
  }

  elegir(rayo: THREE.Ray): Toque | null {
    const rc = new THREE.Raycaster(rayo.origin, rayo.direction);
    this.contenedor.updateMatrixWorld(true);
    const golpe = rc.intersectObjects(this.mallas(), false).find((h) => !this.planos.length || dentroDeCaja(this.planos, h.point));
    if (!golpe?.face) return null;
    const ids = (golpe.object as THREE.Mesh).geometry.getAttribute(ID);
    const c = this.centro;
    const p = golpe.point;
    return { mundo: p.clone(), local: [(p.x + c[0]) / 1000, (p.y + c[1]) / 1000, (p.z + c[2]) / 1000], elemento: ids?.getX(golpe.face.a) };
  }

  /** Índices de vértices de los triángulos de un elemento en una malla. */
  private caras(malla: THREE.Mesh, numero: number): number[] {
    const g = malla.geometry;
    const ids = g.getAttribute(ID);
    const indice = g.index;
    const n = indice ? indice.count : g.getAttribute("position").count;
    const salida: number[] = [];
    for (let i = 0; i < n; i += 3) {
      const a = indice ? indice.getX(i) : i;
      if (ids?.getX(a) === numero) salida.push(a, indice ? indice.getX(i + 1) : i + 1, indice ? indice.getX(i + 2) : i + 2);
    }
    return salida;
  }

  /**
   * El resalte es hijo de la malla y usa sus mismos vértices: la profundidad queda idéntica y se dibuja encima.
   * (Con profundidad logarítmica el desplazamiento de polígono no actúa.)
   */
  destacar(numero: number | null): void {
    this.elegido = numero;
    for (const r of this.resaltes) {
      r.removeFromParent();
      r.geometry.dispose();
      (r.material as THREE.Material).dispose();
    }
    this.resaltes = [];
    for (const malla of numero === null ? [] : this.mallas()) {
      const caras = this.caras(malla, numero!);
      if (!caras.length) continue;
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", malla.geometry.getAttribute("position"));
      g.setIndex(caras);
      // con luz y caras planas para que se distinga la forma; la emisión parcial evita que se oscurezca
      const tono = new THREE.Color(colorToken("escena-resalte"));
      const material = new THREE.MeshLambertMaterial({
        color: tono.clone().multiplyScalar(0.5), emissive: tono, emissiveIntensity: 0.4, flatShading: true,
        side: THREE.DoubleSide, clippingPlanes: this.planos.length ? this.planos : null,
      }); // fmt: skip
      const resalte = new THREE.Mesh(g, material);
      resalte.userData.resalte = true;
      resalte.renderOrder = 1;
      malla.add(resalte);
      resalte.updateMatrixWorld(true); // el grupo de teselas no propaga matrices a hijos agregados después
      this.resaltes.push(resalte);
    }
    this.esc.pedirRender();
  }

  cajaDe(numero: number): BBox | null {
    const caja = new THREE.Box3();
    const v = new THREE.Vector3();
    for (const malla of this.mallas()) {
      const pos = malla.geometry.getAttribute("position");
      for (const i of this.caras(malla, numero)) caja.expandByPoint(v.fromBufferAttribute(pos, i).applyMatrix4(malla.matrixWorld));
    }
    return caja.isEmpty() ? null : { min: caja.min.toArray(), max: caja.max.toArray() };
  }
}
