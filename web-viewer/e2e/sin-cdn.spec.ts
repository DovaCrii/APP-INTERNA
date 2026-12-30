import { execSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, rmSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { expect, test } from "@playwright/test";

function archivos(dir: string): string[] {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? archivos(p) : [p];
  });
}

test("A13: el build no referencia CDN ni usa eval", async () => {
  test.setTimeout(180_000);
  const raiz = resolve(import.meta.dirname, "..");
  const salida = join(raiz, "dist-test");
  if (existsSync(salida)) rmSync(salida, { recursive: true, force: true });
  execSync("npx vite build --outDir dist-test --emptyOutDir", { cwd: raiz, stdio: "pipe" });
  try {
    const cdn = /(unpkg\.com|jsdelivr|cdnjs|googleapis\.com|gstatic\.com|cloudflare|bootstrapcdn|fonts\.g)/i;
    const eval_ = /\beval\s*\(|new\s+Function\s*\(/;
    const malos: string[] = [];
    for (const f of archivos(salida)) {
      if (!/\.(js|css|html)$/.test(f)) continue;
      const t = readFileSync(f, "utf-8");
      if (cdn.test(t)) malos.push(`${f}: CDN`);
      if (eval_.test(t)) malos.push(`${f}: eval/new Function`);
    }
    expect(malos).toEqual([]);
    expect(archivos(salida).some((f) => f.endsWith(".js"))).toBe(true);
    // fuentes autoalojadas (@fontsource, OFL-1.1): IBM Plex Sans 400/600 e IBM Plex Mono 400 (solo IDs/SHA) como woff2 dentro del build; el CSS no apunta fuera
    const woff2 = archivos(salida).map((f) => f.replace(/^.*[\\/]/, "")).filter((n) => n.endsWith(".woff2"));
    expect(woff2.length).toBe(4); // E28: Plex Sans 400/600 y Plex Mono 400; ADR 0050: Inter
    expect(existsSync(join(salida, "licencias", "OFL-Inter.txt"))).toBe(true);
    expect(existsSync(join(salida, "licencias", "OFL-IBM-Plex.txt"))).toBe(true);
    for (const f of archivos(salida).filter((x) => x.endsWith(".css"))) expect(readFileSync(f, "utf-8")).not.toMatch(/https?:\/\//);
  } finally {
    rmSync(salida, { recursive: true, force: true });
  }
});
