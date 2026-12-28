// Mediciones entre dos puntos reales, en coordenadas locales del paquete (m). No se guardan.
import * as THREE from "three";
import { medir, type Medicion } from "../medir/medicion";
import type { Escena } from "../scene/escena";
import { el } from "../ui/dom";
import { formatoEsCL, textoCopia } from "../ui/formato";
import { colorToken } from "../ui/tokens";
import type { Toque } from "./modelo";

export class Mediciones {
  readonly lista: Medicion[] = [];
  private primero: Toque | null = null;
  private grupo = new THREE.Group();
  private extremos: Array<[THREE.Vector3, THREE.Vector3]> = [];
  private rotulos: HTMLElement[] = [];

  constructor(
    private esc: Escena,
    private capa: HTMLElement,
    private alCambiar: () => void,
  ) {
    esc.overlay.add(this.grupo);
  }

  get pendiente(): boolean {
    return this.primero !== null;
  }

  agregar(t: Toque): void {
    if (!this.primero) {
      this.primero = t;
      this.marcar([t.mundo]);
    } else {
      this.lista.push(medir(this.primero.local, t.local));
      this.extremos.push([this.primero.mundo.clone(), t.mundo.clone()]);
      this.primero = null;
      this.redibujar();
    }
    this.alCambiar();
  }

  /** Cancela la medición en curso; devuelve true si había una. */
  cancelar(): boolean {
    if (!this.primero) return false;
    this.primero = null;
    this.redibujar();
    this.alCambiar();
    return true;
  }

  borrar(): void {
    this.primero = null;
    this.lista.length = 0;
    this.extremos = [];
    this.redibujar();
    this.alCambiar();
  }

  texto(): string {
    const filas = this.lista.map((m, i) => [`M${i + 1}`, ...[m.L3d_m, m.Lh_m, m.dE_m, m.dN_m, m.dZ_m].map((v) => textoCopia(v))].join("\t"));
    return ["N.º\tDistancia (m)\tHorizontal (m)\tΔX (m)\tΔY (m)\tΔZ (m)", ...filas].join("\n");
  }

  private marcar(puntos: THREE.Vector3[]): void {
    const g = new THREE.BufferGeometry().setFromPoints(puntos);
    const color = colorToken("escena-medicion");
    this.grupo.add(new THREE.Points(g, new THREE.PointsMaterial({ color, size: 9, sizeAttenuation: false, depthTest: false })));
    if (puntos.length > 1) this.grupo.add(new THREE.Line(g, new THREE.LineBasicMaterial({ color, depthTest: false })));
    this.esc.pedirRender();
  }

  private redibujar(): void {
    for (const o of this.grupo.children as THREE.Points[]) {
      o.geometry.dispose();
      (o.material as THREE.Material).dispose();
    }
    this.grupo.clear();
    this.rotulos.forEach((r) => r.remove());
    this.rotulos = this.lista.map((m, i) => el("span", { class: "rotulo" }, `M${i + 1} ${formatoEsCL(m.L3d_m)} m`));
    this.capa.append(...this.rotulos);
    this.extremos.forEach((e) => this.marcar(e));
    if (this.primero) this.marcar([this.primero.mundo]);
    this.esc.pedirRender();
  }

  /** Reubica los rótulos tras cada cuadro. */
  ubicar(): void {
    const { clientWidth: w, clientHeight: h } = this.esc.canvas;
    this.rotulos.forEach((r, i) => {
      const [a, b] = this.extremos[i];
      const p = a.clone().add(b).multiplyScalar(0.5).project(this.esc.camara);
      r.hidden = Math.abs(p.x) > 1 || Math.abs(p.y) > 1;
      r.style.transform = `translate(${((p.x + 1) / 2) * w}px, ${((1 - p.y) / 2) * h}px)`;
    });
  }
}
