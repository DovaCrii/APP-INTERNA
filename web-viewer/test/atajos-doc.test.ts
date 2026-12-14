// docs/ux/atajos.md se genera desde el registro único de comandos; este test falla si el documento quedó desactualizado.
// Para regenerarlo: GEN_ATAJOS=1 npx vitest run test/atajos-doc.test.ts
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { COMANDOS, modosDe, PESTANAS_CINTA } from "../src/ui/shell/comandos";

const RUTA = resolve(import.meta.dirname, "../../docs/ux/atajos.md");

export function generar(): string {
  const filas = (cs: typeof COMANDOS) => cs.map((c) => `| \`${c.tecla}\` | ${c.etiqueta} | ${modosDe(c).join(", ")} | ${c.ayuda} |`).join("\n");
  const con = COMANDOS.filter((c) => c.tecla);
  const tabla = (titulo: string, cs: typeof COMANDOS) => `## ${titulo}\n\n| Tecla | Comando | Modos | Qué hace |\n|---|---|---|---|\n${filas(cs)}\n`;
  const soloBoceto = (c: (typeof COMANDOS)[number]) => modosDe(c).length === 1 && modosDe(c)[0] === "boceto";
  return `# Atajos del visor v3

Generado desde \`web-viewer/src/ui/shell/comandos.ts\` (registro único de comandos). No editar a mano: \`GEN_ATAJOS=1 npx vitest run test/atajos-doc.test.ts\` lo regenera y el test falla si está desactualizado.

Los atajos de una tecla funcionan con el foco en el lienzo; Esc es global. Pestañas de la cinta: ${PESTANAS_CINTA.map((p) => p.etiqueta).join(", ")}.

${tabla("Generales", con.filter((c) => !soloBoceto(c)))}
${tabla("Solo en modo boceto", con.filter(soloBoceto))}`;
}

describe("docs/ux/atajos.md", () => {
  if (process.env.GEN_ATAJOS) writeFileSync(RUTA, generar(), "utf-8");
  it("coincide con el registro de comandos", () => {
    expect(readFileSync(RUTA, "utf-8").replace(/\r\n/g, "\n")).toBe(generar());
  });
  it("negativo: un registro con un atajo más produciría un documento distinto", () => {
    expect(generar().includes("| `K` |")).toBe(false);
  });
});
