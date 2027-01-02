// Mediciones entre dos puntos reales, en coordenadas locales del paquete (m). No se guardan.
// El trazo es un SVG sobre la escena: línea con borde oscuro, extremos de 10 px y rótulo (maqueta v5).
import * as THREE from "three";
import { medir, type Medicion } from "../medir/medicion";
import type { BBox } from "../nav/vistas";
import type { Escena } from "../scene/escena";
import { el } from "../ui/dom";
import { formatoEsCL, textoCopia } from "../ui/formato";
import type { Toque } from "./modelo";
import { parDeMedida, type Aviso, type Terna } from "./notas-geo";

/** `entre`: sus puntos son de archivos distintos (vista conjunta). */
/** `puntos` (locales del archivo, m) y `avisos` (condiciones al tomarlos) son lo que guarda una nota. */
export type MedicionVista = Medicion & { cod: string; visible: boolean; entre: boolean; puntos: [Terna, Terna]; avisos: Aviso[] };
export const ENTRE_ARCHIVOS = "Entre archivos: depende del sistema declarado";

const SVG = "http://www.w3.org/2000/svg";
const RADIO_EXTREMO_PX = 5;
const ROTULO_PX = 20; // separación del rótulo, perpendicular a la línea y hacia arriba
// FIXTURE de interfaz (maqueta v5): aire alrededor de una medida al enfocarla.
const AIRE_ENFOQUE_MM = 800;

const nodo = (tipo: string, clase: string) => {
  const n = document.createElementNS(SVG, tipo);
  n.setAttribute("class", clase);
  return n;
};

interface Trazo {
  grupo: SVGElement;
  lineas: SVGElement[];
  extremos: SVGElement[];
  rotulo: HTMLElement | null;
}

export class Mediciones {
  readonly lista: MedicionVista[] = [];
  private primero: (Toque & { avisos: Aviso[] }) | null = null;
  private vivo: THREE.Vector3 | null = null;
  private puntos: Array<[THREE.Vector3, THREE.Vector3]> = [];
  private svg = nodo("svg", "trazos");
  private trazos: Trazo[] = [];
  private previo: Trazo | null = null;
  private siguiente = 1;

  constructor(
    private esc: Escena,
    private capa: HTMLElement,
    private alCambiar: () => void,
  ) {
    this.svg.setAttribute("aria-hidden", "true");
    capa.append(this.svg);
  }

  get pendiente(): boolean {
    return this.primero !== null;
  }

  agregar(t: Toque, avisos: Aviso[] = []): void {
    if (!this.primero) this.primero = { ...t, avisos };
    else {
      this.lista.push({ ...medir(this.primero.comun ?? this.primero.local, t.comun ?? t.local), ...parDeMedida(this.primero, { ...t, avisos }), cod: `M${this.siguiente++}`, visible: true, entre: this.primero.capa !== t.capa });
      this.puntos.push([this.primero.mundo.clone(), t.mundo.clone()]);
      this.primero = null;
    }
    this.vivo = null;
    this.redibujar();
    this.alCambiar();
  }

  /** Punto bajo el puntero con una medida a medias: devuelve la distancia hasta él, en metros. */
  apuntar(t: Toque | null): number | null {
    if (!this.primero) return null;
    this.vivo = t ? t.mundo.clone() : null;
    this.ubicar();
    return t ? medir(this.primero.comun ?? this.primero.local, t.comun ?? t.local).L3d_m : null;
  }

  /** Cancela la medición en curso; devuelve true si había una. */
  cancelar(): boolean {
    if (!this.primero) return false;
    this.primero = null;
    this.vivo = null;
    this.redibujar();
    this.alCambiar();
    return true;
  }

  alternar(i: number): void {
    this.lista[i].visible = !this.lista[i].visible;
    this.redibujar();
    this.alCambiar();
  }

  /** Borra una; las demás conservan su código. */
  borrarUna(i: number): void {
    this.lista.splice(i, 1);
    this.puntos.splice(i, 1);
    this.redibujar();
    this.alCambiar();
  }

  borrar(): void {
    this.primero = this.vivo = null;
    this.lista.length = 0;
    this.puntos = [];
    this.siguiente = 1;
    this.redibujar();
    this.alCambiar();
  }

  /** Caja que rodea la medida, en mm de escena, para enfocarla. */
  cajaDe(i: number): BBox {
    const [a, b] = this.puntos[i];
    const min = a.clone().min(b).subScalar(AIRE_ENFOQUE_MM);
    const max = a.clone().max(b).addScalar(AIRE_ENFOQUE_MM);
    return { min: [min.x, min.y, min.z], max: [max.x, max.y, max.z] };
  }

  texto(): string {
    const filas = this.lista.map((m) => [m.cod, ...[m.L3d_m, m.Lh_m, m.dE_m, m.dN_m, m.dZ_m].map((v) => textoCopia(v)), ...(m.entre ? [ENTRE_ARCHIVOS] : [])].join("\t"));
    return ["N.º\tDistancia (m)\tHorizontal (m)\tΔX (m)\tΔY (m)\tΔZ (m)", ...filas].join("\n");
  }

  private trazo(clase: string, rotulo: string | null): Trazo {
    const grupo = nodo("g", clase);
    const lineas = [nodo("line", "borde"), nodo("line", "linea")];
    const extremos = [nodo("circle", "extremo"), nodo("circle", "extremo")];
    extremos.forEach((c) => c.setAttribute("r", String(RADIO_EXTREMO_PX)));
    grupo.append(...lineas, ...extremos);
    this.svg.append(grupo);
    const texto = rotulo === null ? null : el("span", { class: "rotulo" }, rotulo);
    if (texto) this.capa.append(texto);
    return { grupo, lineas, extremos, rotulo: texto };
  }

  private redibujar(): void {
    for (const t of [...this.trazos, ...(this.previo ? [this.previo] : [])]) {
      t.grupo.remove();
      t.rotulo?.remove();
    }
    this.trazos = this.lista.map((m) => this.trazo("medida", m.visible ? `${m.cod} · ${formatoEsCL(m.L3d_m)} m` : null));
    this.lista.forEach((m, i) => this.trazos[i].grupo.toggleAttribute("hidden", !m.visible));
    this.previo = this.primero ? this.trazo("medida previa", null) : null;
    this.ubicar();
  }

  /** Segmento en píxeles, recortado por el plano cercano; nulo si queda entero detrás. */
  private proyectar(a: THREE.Vector3, b: THREE.Vector3): Array<{ x: number; y: number; dentro: boolean }> | null {
    const camara = this.esc.camara as THREE.PerspectiveCamera;
    const { clientWidth: w, clientHeight: h } = this.esc.canvas;
    const [p, q] = [a, b].map((v) => v.clone().applyMatrix4(camara.matrixWorldInverse));
    const limite = -camara.near;
    if (p.z > limite && q.z > limite) return null;
    for (const [de, otro] of [[p, q], [q, p]]) if (de.z > limite) de.lerp(otro, (de.z - limite) / (de.z - otro.z));
    return [p, q].map((v) => {
      v.applyMatrix4(camara.projectionMatrix);
      return { x: ((v.x + 1) / 2) * w, y: ((1 - v.y) / 2) * h, dentro: Math.abs(v.x) <= 1 && Math.abs(v.y) <= 1 };
    });
  }

  private poner(t: Trazo, a: THREE.Vector3, b: THREE.Vector3, visible: boolean): void {
    const s = visible ? this.proyectar(a, b) : null;
    t.grupo.toggleAttribute("hidden", !s);
    if (t.rotulo) t.rotulo.hidden = true;
    if (!s) return;
    const [p, q] = s;
    for (const l of t.lineas) for (const [k, v] of [["x1", p.x], ["y1", p.y], ["x2", q.x], ["y2", q.y]] as const) l.setAttribute(k, v.toFixed(1));
    [p, q].forEach((v, i) => {
      t.extremos[i].setAttribute("cx", v.x.toFixed(1));
      t.extremos[i].setAttribute("cy", v.y.toFixed(1));
    });
    if (!t.rotulo) return;
    const largo = Math.hypot(q.x - p.x, q.y - p.y) || 1;
    let [nx, ny] = [-(q.y - p.y) / largo, (q.x - p.x) / largo];
    if (ny > 0) [nx, ny] = [-nx, -ny];
    t.rotulo.hidden = !(p.dentro || q.dentro);
    t.rotulo.style.transform = `translate(${(p.x + q.x) / 2 + nx * ROTULO_PX}px, ${(p.y + q.y) / 2 + ny * ROTULO_PX}px) translate(-50%, -50%)`;
  }

  /** Reubica trazos y rótulos tras cada cuadro. */
  ubicar(): void {
    this.trazos.forEach((t, i) => this.poner(t, this.puntos[i][0], this.puntos[i][1], this.lista[i].visible));
    if (this.previo && this.primero) this.poner(this.previo, this.primero.mundo, this.vivo ?? this.primero.mundo, true);
  }
}
