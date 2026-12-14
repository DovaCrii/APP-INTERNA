// T1b-1 (7f): criterio de desborde externo de Pestanas (`opciones.desborda`). Se prueba en Chrome real sobre una lista de pestañas de fixture
// montada en la página (la clase real `Pestanas`, importada del servidor de desarrollo): no depende del dock inferior ni de jsdom.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

interface Caso {
  activa: string;
  /** Máximo de pestañas visibles que tolera el predicado; null = sin predicado (comportamiento de los docks laterales). */
  maxVisibles: number | null;
  /** Ancho de la lista en px (1000 = sobra). */
  ancho?: number;
}

/** Monta A, B, C y D (D con ícono de error) y devuelve los ids ocultos tras `ajustar()`, en orden de las pestañas. */
const correr = (page: import("@playwright/test").Page, c: Caso) =>
  page.evaluate(async (caso) => {
    const ruta = "/src/ui/pestanas.ts";
    const { Pestanas } = await import(/* @vite-ignore */ ruta);
    document.getElementById("fx-desborde")?.remove();
    const raiz = document.createElement("div");
    raiz.id = "fx-desborde";
    raiz.style.cssText = "position:fixed;left:0;top:0;width:1000px;visibility:hidden;pointer-events:none";
    const lista = document.createElement("div");
    lista.style.cssText = `display:flex;flex-wrap:nowrap;width:${caso.ancho ?? 1000}px`;
    raiz.append(lista);
    const ids = ["a", "b", "c", "d"];
    for (const id of ids) {
      const s = document.createElement("section");
      s.id = `fx-panel-${id}`;
      raiz.append(s);
    }
    document.body.append(raiz);
    const defs = ids.map((id) => ({ id, etiqueta: `Pestaña ${id.toUpperCase()}`, panel: `fx-panel-${id}` }));
    const visibles = () => [...lista.querySelectorAll<HTMLButtonElement>("button.pestana")].filter((b) => !b.hidden).length;
    const opciones = caso.maxVisibles === null ? undefined : { desborda: () => visibles() > caso.maxVisibles! };
    const p = new Pestanas(lista, defs, caso.activa, undefined, undefined, opciones);
    for (const b of lista.querySelectorAll<HTMLElement>("button.pestana")) b.style.flex = "0 0 auto";
    p.etiquetar("d", "Pestaña D (1)", true);
    p.ajustar();
    const ocultas = p.ocultas().map((d: { id: string }) => d.id);
    const sol = { ocultas, activaVisible: !lista.querySelector<HTMLButtonElement>(`#tab-${caso.activa}`)!.hidden, desborde: lista.scrollWidth > lista.clientWidth };
    raiz.remove();
    return sol;
  }, c);

test.describe("T1b-1: Pestanas con predicado externo de desborde", () => {
  test.beforeEach(async ({ page }) => {
    await abrir(page);
  });

  test("se oculta primero la última pestaña sin error (la de error no es candidata mientras haya otras)", async ({ page }) => {
    expect((await correr(page, { activa: "a", maxVisibles: 3 })).ocultas).toEqual(["c"]);
    expect((await correr(page, { activa: "a", maxVisibles: 2 })).ocultas).toEqual(["b", "c"]);
  });

  test("la pestaña de error solo se oculta cuando no quedan otras candidatas", async ({ page }) => {
    expect((await correr(page, { activa: "a", maxVisibles: 1 })).ocultas).toEqual(["b", "c", "d"]);
  });

  test("la activa nunca se oculta, ni con un predicado imposible de satisfacer", async ({ page }) => {
    const r = await correr(page, { activa: "b", maxVisibles: 0 });
    expect(r.activaVisible).toBe(true);
    expect(r.ocultas).toEqual(["a", "c", "d"]);
    // con otra activa la primera en salir sigue siendo la última sin error (c)
    expect((await correr(page, { activa: "a", maxVisibles: 3 })).ocultas).toEqual(["c"]);
    expect((await correr(page, { activa: "c", maxVisibles: 3 })).ocultas).toEqual(["b"]);
  });

  test("con el predicado basado en el ancho real, la lista deja de desbordar", async ({ page }) => {
    const r = await (async () => {
      return page.evaluate(async () => {
        const ruta = "/src/ui/pestanas.ts";
        const { Pestanas } = await import(/* @vite-ignore */ ruta);
        document.getElementById("fx-desborde")?.remove();
        const raiz = document.createElement("div");
        raiz.id = "fx-desborde";
        raiz.style.cssText = "position:fixed;left:0;top:0;visibility:hidden;pointer-events:none";
        const lista = document.createElement("div");
        lista.style.cssText = "display:flex;flex-wrap:nowrap;width:260px";
        raiz.append(lista);
        const ids = ["a", "b", "c", "d"];
        for (const id of ids) {
          const s = document.createElement("section");
          s.id = `fx-panel-${id}`;
          raiz.append(s);
        }
        document.body.append(raiz);
        const defs = ids.map((id) => ({ id, etiqueta: `Pestaña ${id.toUpperCase()}`, panel: `fx-panel-${id}` }));
        const p = new Pestanas(lista, defs, "a", undefined, undefined, { desborda: () => lista.scrollWidth > lista.clientWidth + 1 });
        for (const b of lista.querySelectorAll<HTMLElement>("button.pestana")) b.style.flex = "0 0 auto";
        p.ajustar();
        const sol = { ocultas: p.ocultas().length, desborda: lista.scrollWidth > lista.clientWidth + 1, activaVisible: !lista.querySelector<HTMLButtonElement>("#tab-a")!.hidden };
        raiz.remove();
        return sol;
      });
    })();
    expect(r.ocultas).toBeGreaterThan(0);
    expect(r.desborda).toBe(false);
    expect(r.activaVisible).toBe(true);
  });

  test("negativo: sin `desborda` no se oculta nada aunque la lista desborde (docks laterales sin cambios)", async ({ page }) => {
    const r = await correr(page, { activa: "a", maxVisibles: null, ancho: 120 });
    expect(r.ocultas).toEqual([]);
  });
});
