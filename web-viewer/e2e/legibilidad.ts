// Auditor de legibilidad (v3 T-t6): se ejecuta dentro de la página y devuelve, por criterio, la lista de infracciones. Solo lectura del DOM.
import type { Page } from "@playwright/test";

export interface Auditoria {
  contraste: string[];
  tamano: string[];
  peso: string[];
  recortes: string[];
  solapes: string[];
  nodos: number;
}

/** `pesos`: pesos admitidos. Por defecto 400 y 600 (visor); la gestión admite además 500 (ADR 0046). */
export function auditar(page: Page, opciones: { minimoPx?: number; pesos?: string[] } = {}): Promise<Auditoria> {
  return page.evaluate((o) => {
    type C = [number, number, number, number];
    const parse = (s: string): C => {
      const n = (s.match(/-?[\d.]+/g) ?? []).map(Number);
      if (s.startsWith("color(")) return [n[0] * 255, n[1] * 255, n[2] * 255, n[3] ?? 1];
      return [n[0], n[1], n[2], n[3] ?? 1];
    };
    const sobre = (f: C, b: C): C => [f[0] * f[3] + b[0] * (1 - f[3]), f[1] * f[3] + b[1] * (1 - f[3]), f[2] * f[3] + b[2] * (1 - f[3]), 1];
    const fondo = (e: Element | null): C => {
      if (!e) return [255, 255, 255, 1];
      const c = parse(getComputedStyle(e).backgroundColor);
      return c[3] >= 1 ? c : sobre(c, fondo(e.parentElement));
    };
    const lum = (c: C) => {
      const [r, g, b] = c.slice(0, 3).map((v) => {
        const x = (v as number) / 255;
        return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const nombre = (e: Element) => `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}${typeof e.className === "string" && e.className ? "." + e.className.split(" ")[0] : ""}`;
    const ignorar = (e: Element) => !!e.closest("[hidden], .solo-lectores, canvas, svg, script, style, option, #rotulos, #viewcube, #carga");
    const visible = (e: Element) => {
      const s = getComputedStyle(e);
      return e.getClientRects().length > 0 && s.visibility !== "hidden" && s.display !== "none";
    };
    const conTexto = (e: Element) => [...e.childNodes].some((n) => n.nodeType === 3 && (n.textContent ?? "").trim() !== "");
    const todos = [...document.body.querySelectorAll("*")].filter((e) => !ignorar(e) && visible(e));
    const textuales = todos.filter((e) => conTexto(e) || (e instanceof HTMLInputElement && e.value !== ""));
    const out = { contraste: [] as string[], tamano: [] as string[], peso: [] as string[], recortes: [] as string[], solapes: [] as string[], nodos: textuales.length };
    for (const e of textuales) {
      const s = getComputedStyle(e);
      const deshab = !!e.closest(":disabled, [aria-disabled='true']");
      if (!deshab) {
        const bg = fondo(e);
        const fg = sobre(parse(s.color), bg);
        const [a, b] = [lum(fg), lum(bg)];
        const r = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
        if (r < 4.5) out.contraste.push(`${nombre(e)} «${(e.textContent ?? "").trim().slice(0, 30)}» ${r.toFixed(2)}`);
      }
      if (parseFloat(s.fontSize) < (o.minimoPx ?? 12) - 0.01) out.tamano.push(`${nombre(e)} ${s.fontSize}`);
      const w = s.fontWeight;
      if (!(o.pesos ?? ["400", "600"]).includes(w)) out.peso.push(`${nombre(e)} peso ${w}`);
    }
    for (const e of todos) {
      const s = getComputedStyle(e);
      const clip = (v: string) => v === "hidden" || v === "clip";
      if (!(clip(s.overflowX) || clip(s.overflowY))) continue;
      if (e.closest(".trunc") || e.matches("#app, #lienzo-contenedor, #lienzo, body, html") || !(e.textContent ?? "").trim()) continue;
      if ((clip(s.overflowX) && e.scrollWidth > e.clientWidth + 1) || (clip(s.overflowY) && e.scrollHeight > e.clientHeight + 1)) out.recortes.push(`${nombre(e)} ${e.scrollWidth}×${e.scrollHeight} > ${e.clientWidth}×${e.clientHeight}`);
    }
    // solapes entre textos de regiones de interfaz (no del lienzo)
    const regiones = textuales.filter((e) => e.closest("#cabecera, #cinta, #panel-izq, #panel-der, #dock-inf, #barra-estado") && !e.closest("#tooltip, .menu-emergente, #cinta-menu"));
    const cajas = regiones.flatMap((e) => {
      const r = document.createRange();
      const rs: DOMRect[] = [];
      for (const n of e.childNodes) if (n.nodeType === 3 && (n.textContent ?? "").trim()) {
        r.selectNodeContents(n);
        // el texto recortado por un ancestro (ellipsis, overflow hidden) solo ocupa la parte visible
        const clip = [e, ...Array.from({ length: 6 }).reduce<Element[]>((acc) => (acc.length ? [...acc, acc[acc.length - 1].parentElement!].filter(Boolean) : acc), [e])].filter((x) => { const o = getComputedStyle(x); return o.overflowX !== "visible" || o.overflowY !== "visible"; }).map((x) => x.getBoundingClientRect());
        rs.push(...[...r.getClientRects()].map((q) => clip.reduce((acc, c) => new DOMRect(Math.max(acc.left, c.left), Math.max(acc.top, c.top), Math.max(0, Math.min(acc.right, c.right) - Math.max(acc.left, c.left)), Math.max(0, Math.min(acc.bottom, c.bottom) - Math.max(acc.top, c.top))), q)).filter((q) => q.width > 1 && q.height > 1));
      }
      return rs.map((q) => ({ e, q }));
    });
    for (let i = 0; i < cajas.length; i++) for (let j = i + 1; j < cajas.length; j++) {
      const a = cajas[i], b = cajas[j];
      if (a.e === b.e || a.e.contains(b.e) || b.e.contains(a.e)) continue;
      const w = Math.min(a.q.right, b.q.right) - Math.max(a.q.left, b.q.left);
      const h = Math.min(a.q.bottom, b.q.bottom) - Math.max(a.q.top, b.q.top);
      if (w > 1.5 && h > 1.5) out.solapes.push(`${nombre(a.e)} × ${nombre(b.e)} (${w.toFixed(0)}×${h.toFixed(0)} px)`);
    }
    return out;
  }, opciones);
}
