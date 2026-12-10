// ViewCube (README §2.2): caras, aristas y esquinas (26 zonas) y botón home. Cubo con ejes del mundo; la cámara del cubo copia la orientación.
import { tokenCss } from "../ui/tokens";
import { adjuntarTooltip } from "../ui/tooltip";
import * as THREE from "three";
import type { Escena } from "../scene/escena";
import type { CadNav } from "./cadnav";
import { dirDesdeCubo, type V3 } from "./vistas";

function etiqueta(texto: string, fondo: string): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  g.fillStyle = fondo;
  g.fillRect(0, 0, 128, 128);
  g.strokeStyle = tokenCss("viewcube-trazo");
  g.lineWidth = 6;
  g.strokeRect(3, 3, 122, 122);
  g.fillStyle = tokenCss("viewcube-texto");
  g.font = "bold 26px sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(texto, 64, 64);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export class ViewCube {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private cam = new THREE.PerspectiveCamera(30, 1, 0.1, 50);
  private cubo: THREE.Mesh;

  constructor(
    private contenedor: HTMLElement,
    private nav: CadNav,
    private esc: Escena,
  ) {
    this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    this.renderer.setSize(110, 110);
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.domElement.setAttribute("aria-label", "ViewCube: clic en una cara, arista o esquina");
    this.renderer.domElement.style.cursor = "pointer";
    contenedor.appendChild(this.renderer.domElement);
    const fondos = [1, 1, 2, 2, 3, 3].map((n) => tokenCss(`viewcube-cara-${n}`));
    const nombres = ["Este", "Oeste", "Norte", "Sur", "Arriba", "Abajo"]; // +X, −X, +Y, −Y, +Z, −Z
    this.cubo = new THREE.Mesh(
      new THREE.BoxGeometry(1, 1, 1),
      nombres.map((n, i) => new THREE.MeshBasicMaterial({ map: etiqueta(n, fondos[i]) })),
    );
    this.scene.add(this.cubo);
    const home = document.createElement("button");
    home.textContent = "⌂";
    adjuntarTooltip(home, "Isométrica SO (0): Vista isométrica suroeste"); // tooltip propio; sin title nativo (v3 T7)
    home.setAttribute("aria-label", "Home: vista isométrica");
    home.style.cssText = "position:absolute;left:0;top:0;width:24px;height:24px;padding:0;min-height:0";
    home.addEventListener("click", () => this.nav.preset("0"));
    contenedor.appendChild(home);
    this.renderer.domElement.addEventListener("click", (e) => this.alClic(e));
    this.actualizar();
  }

  actualizar(): void {
    const dir = this.esc.camara.position.clone().sub(this.nav.target).normalize();
    this.cam.up.copy(this.esc.camara.up);
    this.cam.position.copy(dir.multiplyScalar(4));
    this.cam.lookAt(0, 0, 0);
    this.renderer.render(this.scene, this.cam);
  }

  private alClic(e: MouseEvent): void {
    const r = this.renderer.domElement.getBoundingClientRect();
    const rc = new THREE.Raycaster();
    rc.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1)), this.cam);
    const h = rc.intersectObject(this.cubo)[0];
    if (!h) return;
    const dir = dirDesdeCubo([h.point.x * 2, h.point.y * 2, h.point.z * 2]);
    if (!dir) return;
    const up: V3 = Math.abs(dir[2]) > 0.999 ? [0, 1, 0] : [0, 0, 1];
    this.nav.irADireccion(dir, up);
  }
}
