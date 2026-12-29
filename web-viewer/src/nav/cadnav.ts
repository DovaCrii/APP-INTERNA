// Navegación tipo CAD (README §2.2). Sistema Z-up en world (mm relativos al centro RTC).
//  rueda: zoom hacia el cursor · central: desplazar · Shift+central: orbitar · izquierdo: orbitar alrededor del punto bajo el cursor
//  Shift/Ctrl + izquierdo o derecho: desplazar · doble clic en pieza: enfocar · doble clic central: zoom extensión.
import * as THREE from "three";
import type { Escena } from "../scene/escena";
import { dirPreset, distanciaEncuadre, centroBBox, type BBox, type PresetVista, type V3 } from "./vistas";

export interface HooksNav {
  puntoBajoCursor(ndc: THREE.Vector2): THREE.Vector3 | null;
  piezaBajoCursor(ndc: THREE.Vector2): BBox | null;
  bboxModelo(): BBox | null;
  bboxSeleccion(): BBox | null;
  cambio(): void;
}

const Z = new THREE.Vector3(0, 0, 1);
const LIMITE_EL = Math.PI / 2 - 0.002;
const D_MIN = 20;
const D_MAX = 5e6;

export class CadNav {
  readonly pos = new THREE.Vector3(1e5, -1e5, 1e5);
  readonly target = new THREE.Vector3();
  readonly upv = new THREE.Vector3(0, 0, 1);
  hooks!: HooksNav;
  /** Límite de alejamiento (mm). Una vista con datos más grandes puede ampliarlo (visor de datos). */
  maxDistancia = D_MAX;
  private arrastre: null | { x: number; y: number; modo: "orbitar" | "panear"; pivote: THREE.Vector3 } = null;
  private ultimoCentral = 0;

  constructor(
    private esc: Escena,
    private canvas: HTMLCanvasElement,
  ) {
    canvas.addEventListener("pointerdown", (e) => this.alBajar(e));
    canvas.addEventListener("pointermove", (e) => this.alMover(e));
    canvas.addEventListener("pointerup", (e) => this.alSoltar(e));
    canvas.addEventListener("pointercancel", (e) => this.alSoltar(e));
    canvas.addEventListener("wheel", (e) => this.alRueda(e), { passive: false });
    canvas.addEventListener("dblclick", (e) => this.alDobleClic(e));
    canvas.addEventListener("contextmenu", (e) => e.preventDefault());
  }

  get esOrtografica(): boolean {
    return this.esc.camara === this.esc.orto;
  }

  get distancia(): number {
    return this.pos.distanceTo(this.target);
  }

  private ndc(e: MouseEvent): THREE.Vector2 {
    const r = this.canvas.getBoundingClientRect();
    return new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1));
  }

  /** Sincroniza la cámara activa con (pos, target, up). */
  aplicar(): void {
    const cam = this.esc.camara;
    cam.up.copy(this.upv);
    cam.position.copy(this.pos);
    cam.lookAt(this.target);
    if (cam instanceof THREE.OrthographicCamera) {
      const h = this.distancia * Math.tan(THREE.MathUtils.degToRad(this.esc.persp.fov) / 2);
      cam.top = h;
      cam.bottom = -h;
      cam.right = h * this.esc.aspecto;
      cam.left = -h * this.esc.aspecto;
    }
    cam.updateProjectionMatrix();
    cam.updateMatrixWorld(true);
    this.esc.pedirRender();
    this.hooks?.cambio();
  }

  // ---- operaciones
  orbitar(dx: number, dy: number, pivote: THREE.Vector3 = this.target): void {
    const k = 0.006;
    const fwd = this.target.clone().sub(this.pos).normalize();
    const derecha = fwd.clone().cross(Z);
    if (derecha.lengthSq() < 1e-12) derecha.set(1, 0, 0);
    derecha.normalize();
    const qYaw = new THREE.Quaternion().setFromAxisAngle(Z, -dx * k);
    const qPitch = new THREE.Quaternion().setFromAxisAngle(derecha, -dy * k);
    const intentar = (q: THREE.Quaternion) => {
      const p = this.pos.clone().sub(pivote).applyQuaternion(q).add(pivote);
      const t = this.target.clone().sub(pivote).applyQuaternion(q).add(pivote);
      const v = p.clone().sub(t);
      const el = Math.asin(THREE.MathUtils.clamp(v.z / v.length(), -1, 1));
      return Math.abs(el) <= LIMITE_EL ? { p, t } : null;
    };
    const r = intentar(qYaw.clone().multiply(qPitch)) ?? intentar(qYaw);
    if (!r) return;
    this.pos.copy(r.p);
    this.target.copy(r.t);
    this.upv.copy(Z);
    this.aplicar();
  }

  panear(dx: number, dy: number): void {
    const dist = this.distancia;
    const escala = (2 * dist * Math.tan(THREE.MathUtils.degToRad(this.esc.persp.fov) / 2)) / Math.max(1, this.canvas.clientHeight);
    const fwd = this.target.clone().sub(this.pos).normalize();
    const derecha = fwd.clone().cross(this.upv).normalize();
    const arriba = derecha.clone().cross(fwd).normalize();
    const d = derecha.multiplyScalar(-dx * escala).add(arriba.multiplyScalar(dy * escala));
    this.pos.add(d);
    this.target.add(d);
    this.aplicar();
  }

  zoom(factor: number, ndc: THREE.Vector2): void {
    const dist = this.distancia;
    const nueva = THREE.MathUtils.clamp(dist * factor, D_MIN, this.maxDistancia);
    const f = nueva / dist;
    const pt = this.hooks?.puntoBajoCursor(ndc) ?? this.puntoEnPlanoDelObjetivo(ndc);
    this.pos.sub(pt).multiplyScalar(f).add(pt);
    this.target.sub(pt).multiplyScalar(f).add(pt);
    this.aplicar();
  }

  private puntoEnPlanoDelObjetivo(ndc: THREE.Vector2): THREE.Vector3 {
    const rc = new THREE.Raycaster();
    rc.setFromCamera(ndc, this.esc.camara);
    const normal = this.target.clone().sub(this.pos).normalize();
    const plano = new THREE.Plane().setFromNormalAndCoplanarPoint(normal, this.target);
    return rc.ray.intersectPlane(plano, new THREE.Vector3()) ?? this.target.clone();
  }

  /** Mira desde `dir` (hacia la cámara) manteniendo el objetivo y la distancia. */
  irADireccion(dir: V3, up: V3 = [0, 0, 1]): void {
    const d = new THREE.Vector3(...dir).normalize();
    const dist = this.distancia; // antes de mover pos: `distancia` depende de pos y target
    this.pos.copy(this.target).addScaledVector(d, dist);
    this.upv.set(...up);
    this.aplicar();
  }

  preset(p: PresetVista): void {
    const { dir, up } = dirPreset(p);
    this.irADireccion(dir, up);
  }

  encuadrar(b: BBox): void {
    const c = centroBBox(b);
    const dir = this.pos.clone().sub(this.target).normalize();
    this.target.set(...c);
    const dist = distanciaEncuadre(b, THREE.MathUtils.degToRad(this.esc.persp.fov), this.esc.aspecto);
    this.pos.copy(this.target).addScaledVector(dir, dist);
    this.aplicar();
  }

  /** Aplica una vista guardada (pos/mira en world) con la proyección indicada. */
  aplicarVista(pos: V3, mira: V3, ortografica: boolean): void {
    this.fijarProyeccion(ortografica, false);
    this.pos.set(...pos);
    this.target.set(...mira);
    const d = this.pos.clone().sub(this.target).normalize();
    this.upv.set(0, Math.abs(d.z) > 0.999 ? 1 : 0, Math.abs(d.z) > 0.999 ? 0 : 1);
    this.aplicar();
  }

  fijarProyeccion(ortografica: boolean, aplicar = true): void {
    this.esc.camara = ortografica ? this.esc.orto : this.esc.persp;
    if (aplicar) this.aplicar();
  }

  alternarProyeccion(): void {
    this.fijarProyeccion(!this.esOrtografica);
  }

  // ---- eventos
  private alBajar(e: PointerEvent): void {
    this.canvas.focus();
    const mod = e.shiftKey || e.ctrlKey;
    let modo: "orbitar" | "panear" | null = null;
    if (e.button === 0) modo = mod ? "panear" : "orbitar";
    else if (e.button === 1) modo = e.shiftKey ? "orbitar" : "panear";
    else if (e.button === 2 && mod) modo = "panear";
    if (e.button === 1) {
      const ahora = performance.now();
      if (ahora - this.ultimoCentral < 350) {
        const b = this.hooks.bboxModelo();
        if (b) this.encuadrar(b);
      }
      this.ultimoCentral = ahora;
    }
    if (!modo) return;
    e.preventDefault();
    this.canvas.setPointerCapture(e.pointerId);
    const pivote = modo === "orbitar" ? (this.hooks.puntoBajoCursor(this.ndc(e)) ?? this.target.clone()) : this.target.clone();
    this.arrastre = { x: e.clientX, y: e.clientY, modo, pivote };
  }

  private alMover(e: PointerEvent): void {
    const a = this.arrastre;
    if (!a) return;
    const dx = e.clientX - a.x;
    const dy = e.clientY - a.y;
    a.x = e.clientX;
    a.y = e.clientY;
    if (a.modo === "orbitar") this.orbitar(dx, dy, a.pivote);
    else this.panear(dx, dy);
  }

  private alSoltar(e: PointerEvent): void {
    if (this.arrastre) {
      this.arrastre = null;
      try {
        this.canvas.releasePointerCapture(e.pointerId);
      } catch {
        /* ya liberado */
      }
    }
  }

  private alRueda(e: WheelEvent): void {
    e.preventDefault();
    this.zoom(Math.exp(e.deltaY * 0.0015), this.ndc(e));
  }

  private alDobleClic(e: MouseEvent): void {
    if (e.button !== 0) return;
    const b = this.hooks.piezaBajoCursor(this.ndc(e));
    if (b) this.encuadrar(b);
  }
}
