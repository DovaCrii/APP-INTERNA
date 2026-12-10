import { describe, expect, it } from "vitest";
import { CacheLru } from "../src/app/cache";

describe("caché LRU de 3 modelos", () => {
  it("descarta el menos reciente al exceder el máximo", () => {
    const descartados: string[] = [];
    const c = new CacheLru<number>(3, (_v, k) => descartados.push(k));
    c.set("v1", 1);
    c.set("v2", 2);
    c.set("v3", 3);
    expect(c.get("v1")).toBe(1); // v1 pasa a más reciente
    c.set("v4", 4);
    expect(descartados).toEqual(["v2"]);
    expect(c.claves()).toEqual(["v3", "v1", "v4"]);
    expect(c.get("v2")).toBeUndefined();
  });
  it("reinsertar una clave no duplica ni descarta", () => {
    const c = new CacheLru<number>(2);
    c.set("a", 1);
    c.set("b", 2);
    c.set("a", 3);
    expect(c.claves()).toEqual(["b", "a"]);
    expect(c.get("a")).toBe(3);
  });
});
