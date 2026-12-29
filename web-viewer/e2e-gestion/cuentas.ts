// Ayudas de los recorridos de cuentas (encargo 35): código TOTP y revisión de una pantalla (desborde, axe en ambos temas, captura).
import { createHmac } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";
import { desborde } from "./medidas";

const CARPETA = "capturas/gestion/e35";
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];

// RFC 6238 (SHA-1, 30 s, 6 dígitos), como lo haría la aplicación del teléfono. `adelante`: pasos de 30 s; cada código sirve una vez.
export function totp(secreto: string, adelante = 0): string {
  const bits = [...secreto].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join("");
  const clave = Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => parseInt(b, 2)));
  const paso = Buffer.alloc(8);
  paso.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000) + adelante));
  const mac = createHmac("sha1", clave).update(paso).digest();
  const i = mac[mac.length - 1]! & 0x0f;
  return String((mac.readUInt32BE(i) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

export async function revisar(page: Page, nombre: string) {
  const { innerWidth, scrollWidth } = await desborde(page);
  expect(scrollWidth, `${nombre}: desborda`).toBeLessThanOrEqual(innerWidth);
  for (const esquema of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: esquema });
    // al cambiar de tema los botones transicionan el fondo: medir antes daría un contraste que nadie ve
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState === "finished"));
    const r = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
    expect(r.passes.length, "axe no evaluó nada").toBeGreaterThan(5);
    expect(
      r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`),
      `${nombre} ${esquema}`,
    ).toEqual([]);
    await page.screenshot({ path: `${CARPETA}/${nombre}-${esquema}.png`, fullPage: true });
  }
  await page.emulateMedia({ colorScheme: "light" });
}
