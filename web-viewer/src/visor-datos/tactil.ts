// Gestos táctiles: un dedo gira, dos desplazan y acercan, un toque elige. CadNav sigue un solo puntero,
// así que esto se registra antes que él y detiene sus eventos táctiles.
import * as THREE from "three";
import { ARRASTRE_MAX_PX } from "./config";

export interface GestosTactiles {
  orbitar(dx: number, dy: number): void;
  panear(dx: number, dy: number): void;
  zoom(factor: number, x: number, y: number): void;
  tocar(x: number, y: number): void;
}

export function instalarTactil(canvas: HTMLCanvasElement, g: GestosTactiles): void {
  const dedos = new Map<number, THREE.Vector2>();
  let inicio = new THREE.Vector2();
  let fueGesto = false;
  const solo = (fn: (e: PointerEvent) => void) => (e: PointerEvent) => {
    if (e.pointerType !== "touch") return;
    e.stopImmediatePropagation();
    e.preventDefault();
    fn(e);
  };
  canvas.addEventListener(
    "pointerdown",
    solo((e) => {
      canvas.focus();
      canvas.setPointerCapture(e.pointerId);
      if (!dedos.size) {
        inicio = new THREE.Vector2(e.clientX, e.clientY);
        fueGesto = false;
      } else fueGesto = true;
      dedos.set(e.pointerId, new THREE.Vector2(e.clientX, e.clientY));
    }),
  );
  canvas.addEventListener(
    "pointermove",
    solo((e) => {
      const d = dedos.get(e.pointerId);
      if (!d) return;
      const nuevo = new THREE.Vector2(e.clientX, e.clientY);
      if (dedos.size === 1) {
        if (!fueGesto && nuevo.distanceTo(inicio) < ARRASTRE_MAX_PX) return;
        fueGesto = true;
        g.orbitar(nuevo.x - d.x, nuevo.y - d.y);
      } else if (dedos.size === 2) {
        const otro = [...dedos].find(([id]) => id !== e.pointerId)![1];
        const centroAntes = d.clone().add(otro).multiplyScalar(0.5);
        const centro = nuevo.clone().add(otro).multiplyScalar(0.5);
        g.panear(centro.x - centroAntes.x, centro.y - centroAntes.y);
        const antes = d.distanceTo(otro);
        const ahora = nuevo.distanceTo(otro);
        if (antes > 0 && ahora > 0) g.zoom(antes / ahora, centro.x, centro.y);
      }
      d.copy(nuevo);
    }),
  );
  const soltar = solo((e) => {
    if (!dedos.delete(e.pointerId)) return;
    if (e.type === "pointerup" && !dedos.size && !fueGesto) g.tocar(e.clientX, e.clientY);
  });
  canvas.addEventListener("pointerup", soltar);
  canvas.addEventListener("pointercancel", soltar);
}
