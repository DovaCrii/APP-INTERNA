// ADR 0050: íconos y logos SOFOS, copiados byte a byte (SHA-256 del LEEME) y con las reglas de iconos.test.ts.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const raiz = resolve(import.meta.dirname, "..");
const DIR = resolve(raiz, "src/ui/iconos/sofos");
const MARCA = resolve(raiz, "public/marca");
const sha = (b: Buffer) => createHash("sha256").update(b).digest("hex");
/** Filas «| `archivo.svg` | … | `sha` |» de un LEEME. */
const declarados = (dir: string) =>
  new Map([...readFileSync(resolve(dir, "LEEME.md"), "utf-8").matchAll(/^\| `([^`]+\.svg)` \|.*`([0-9A-Fa-f]{64})` \|/gm)].map((m) => [m[1], m[2].toLowerCase()]));

function infracciones(svg: string): string[] {
  const malas: string[] = [];
  if (!/viewBox="0 0 24 24"/.test(svg)) malas.push("viewBox distinto de 0 0 24 24");
  if (!/stroke="currentColor"/.test(svg)) malas.push("sin stroke=currentColor");
  if (!/fill="none"/.test(svg)) malas.push("sin fill=none en la raíz");
  if (/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/.test(svg)) malas.push("color literal");
  if (/<script|\son[a-z]+=|href=|<image|<foreignObject|url\(/i.test(svg)) malas.push("contenido activo o referencia externa");
  return malas;
}

const iconos = readdirSync(DIR).filter((f) => f.endsWith(".svg"));

describe("íconos SOFOS", () => {
  it("cada archivo está declarado, coincide con su SHA-256 y cumple las reglas", () => {
    const d = declarados(DIR);
    expect([...d.keys()].sort()).toEqual([...iconos].sort());
    for (const f of iconos) {
      const b = readFileSync(resolve(DIR, f));
      expect(sha(b), f).toBe(d.get(f));
      expect(infracciones(b.toString()), f).toEqual([]);
    }
  });
  it("los logos SOFOS coinciden con su SHA-256", () => {
    const d = declarados(MARCA);
    const logos = readdirSync(MARCA).filter((f) => f.startsWith("sofos_"));
    expect(logos).toHaveLength(3);
    for (const f of logos) expect(sha(readFileSync(resolve(MARCA, f))), f).toBe(d.get(f));
  });
  it("controles negativos: un byte alterado, color literal o script se detectan", () => {
    const b = readFileSync(resolve(DIR, iconos[0]));
    expect(sha(Buffer.concat([b, Buffer.from(" ")]))).not.toBe(declarados(DIR).get(iconos[0]));
    const svg = b.toString();
    expect(infracciones(svg.replace('stroke="currentColor"', 'stroke="#ff0000"'))).not.toEqual([]);
    expect(infracciones(svg.replace("</svg>", "<script>1</script></svg>"))).toContain("contenido activo o referencia externa");
  });
});
