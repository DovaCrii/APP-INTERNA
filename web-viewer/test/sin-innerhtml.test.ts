// Ninguna asignación a innerHTML/outerHTML/insertAdjacentHTML en src (v3: todo el DOM nace por dom.ts con textContent).
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = resolve(import.meta.dirname, "../src");
function archivos(d: string): string[] {
  return readdirSync(d).flatMap((n) => {
    const r = join(d, n);
    return statSync(r).isDirectory() ? archivos(r) : /\.ts$/.test(n) ? [r] : [];
  });
}
const PATRON = /\.(innerHTML|outerHTML)\s*[+]?=|insertAdjacentHTML\s*\(|document\.write\s*\(/;
const sinComentarios = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");

describe("sin innerHTML en src", () => {
  it("ningún archivo asigna HTML por cadena", () => {
    const malos = archivos(SRC).filter((f) => PATRON.test(sinComentarios(readFileSync(f, "utf-8"))));
    expect(malos).toEqual([]);
  });
  it("control negativo: el patrón sí detecta las formas prohibidas", () => {
    for (const x of ['a.innerHTML = "<b>";', "a.innerHTML += x;", "a.outerHTML = y;", 'a.insertAdjacentHTML("beforeend", s)', "document.write(s)"]) expect(PATRON.test(x), x).toBe(true);
    expect(PATRON.test("a.textContent = x; // innerHTML no")).toBe(false);
  });
});
