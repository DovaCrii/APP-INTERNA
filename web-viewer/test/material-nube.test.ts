// ADR 0051: el parche del sombreador depende de una línea de la biblioteca; si cambia, falla aquí.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { parchearFragmento, parchearVertice } from "../src/visor-datos/material-nube";

const biblioteca = readFileSync("node_modules/3d-tiles-renderer/src/three/plugins/pointcloud/PointCloudMaterial.js", "utf8");

describe("relieve en paralela", () => {
  it("la biblioteca conserva la línea reemplazada y solo cambia la proyección paralela", () => {
    const r = parchearVertice(biblioteca);
    expect(r).toContain("isPerspectiveMatrix( projectionMatrix ) ? log2( - mvPosition.z ) : - mvPosition.z * projectionMatrix[ 1 ][ 1 ] * 0.6727;");
  });
  it("el oscurecimiento tiene un piso de 0,40", () => {
    expect(parchearFragmento(biblioteca)).toContain("return mix( 0.40, 1.0, exp( - ( sum / 8.0 ) * 300.0 * uEdlStrength ) );");
    expect(() => parchearFragmento(biblioteca.replace("300.0 * uEdlStrength", "200.0 * uEdlStrength"))).toThrow();
  });
  it("control negativo: sin la línea no se aplica en silencio", () => {
    expect(() => parchearVertice("void main() {}")).toThrow();
  });
});
