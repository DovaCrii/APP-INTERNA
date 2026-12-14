// Visor v3 T-t7: la leyenda del coloreo nunca depende solo del color: cada categoría lleva patrón distinto, etiqueta y conteo.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";
import { tab } from "./util-v2";

async function filas(page: any) {
  return page.locator("#leyenda-clases li").evaluateAll((lis: HTMLElement[]) =>
    lis.map((li) => {
      const m = li.querySelector(".muestra") as HTMLElement;
      return { texto: li.querySelector(".leyenda-texto")!.textContent!.trim(), n: li.querySelector(".leyenda-n")!.textContent!.trim(), patron: getComputedStyle(m).backgroundImage, clase: m.className };
    }),
  );
}

for (const atributo of ["cota_eje_m", "tipo"]) {
  test(`T-t7 (${atributo}): cada fila de la leyenda tiene patrón distinto, etiqueta y conteo «n = …»`, async ({ page }) => {
    await abrir(page);
    await tab(page, "Leyenda").click();
    await page.locator("#sel-atributo").selectOption(atributo);
    const f: any[] = await filas(page);
    expect(f.length).toBeGreaterThanOrEqual(3);
    for (const x of f as any[]) {
      expect(x.texto).not.toBe("");
      expect(x.n).toMatch(/^n = \d+/);
      expect(x.patron, `${x.texto}: sin patrón`).not.toBe("none");
    }
    expect(new Set(f.map((x: any) => x.patron)).size, "patrones distintos por fila").toBe(f.length);
    expect(f[f.length - 1].texto).toBe("sin dato");
  });
}

test("T-t7 negativo: si se anulan los patrones el comprobador lo detecta (las filas quedarían distinguibles solo por color)", async ({ page }) => {
  await abrir(page);
  await tab(page, "Leyenda").click();
  await page.locator("#sel-atributo").selectOption("cota_eje_m");
  await page.addStyleTag({ content: ".muestra { background-image: none !important; }" });
  const f: any[] = await filas(page);
  expect(new Set(f.map((x: any) => x.patron)).size).toBeLessThan(f.length);
});
