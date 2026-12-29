// Indicador de los ejes locales del paquete (los que pide el corte). Solo informativo: sigue la cámara.
import * as THREE from "three";

const SVG = "http://www.w3.org/2000/svg";
const LARGO = 18;
const EJES = [
  ["X", new THREE.Vector3(1, 0, 0)],
  ["Y", new THREE.Vector3(0, 1, 0)],
  ["Z", new THREE.Vector3(0, 0, 1)],
] as const;

export function crearEjes(contenedor: HTMLElement): (camara: THREE.Camera) => void {
  const nodo = (tipo: string, atributos: Record<string, string>) => {
    const n = document.createElementNS(SVG, tipo);
    for (const [k, v] of Object.entries(atributos)) n.setAttribute(k, v);
    return n;
  };
  const svg = nodo("svg", { viewBox: "-32 -32 64 64", role: "img", "aria-label": "Orientación de los ejes locales X, Y y Z" });
  svg.append(nodo("circle", { r: "31" }));
  const piezas = EJES.map(([letra]) => {
    const linea = nodo("line", { x1: "0", y1: "0", "data-eje": letra });
    const texto = nodo("text", { "text-anchor": "middle", "dominant-baseline": "central" });
    texto.textContent = letra;
    svg.append(linea, texto);
    return { linea, texto };
  });
  contenedor.replaceChildren(svg);
  const giro = new THREE.Quaternion();
  const v = new THREE.Vector3();
  return (camara) => {
    giro.copy(camara.quaternion).invert();
    EJES.forEach(([, eje], i) => {
      v.copy(eje).applyQuaternion(giro); // en el sistema de la cámara: X a la derecha, Y arriba
      const { linea, texto } = piezas[i];
      linea.setAttribute("x2", (v.x * LARGO).toFixed(2));
      linea.setAttribute("y2", (-v.y * LARGO).toFixed(2));
      // un eje que apunta hacia la cámara no tiene largo: su letra va junto al centro
      const de_frente = Math.hypot(v.x, v.y) < 0.2;
      texto.setAttribute("x", de_frente ? "-8" : (v.x * (LARGO + 8)).toFixed(2));
      texto.setAttribute("y", de_frente ? "8" : (-v.y * (LARGO + 8)).toFixed(2));
    });
  };
}
