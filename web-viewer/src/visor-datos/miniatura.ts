// Miniatura de Archivos 3D: la primera se guarda sola y «Usar como miniatura» (panel Datos) la cambia. El servidor
// entrega `data-miniatura` solo a quien puede publicar y vuelve a comprobar el permiso al recibir el PNG: aquí no se
// decide quién puede.
import type { Escena } from "../scene/escena";
import { el } from "../ui/dom";
import { colorToken, tokenCss } from "../ui/tokens";
import { MINIATURA_ALTO_PX, MINIATURA_ANCHO_PX, MINIATURA_MARGEN, MINIATURA_RECORTE_MIN_PX } from "./config";
import type { Fondo } from "./fondo";
import type { Zona } from "./navegar";

/** Rectángulo en píxeles del lienzo. */
export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

/**
 * Recorte 16:9: el más chico que contiene al modelo con su margen, sin pasar del que contiene la zona libre ni bajar
 * del ancho mínimo (salvo que aquel ya sea menor). Sin modelo, el de la zona libre. Se corre para no salir del lienzo;
 * si no cabe, se centra.
 */
export function recorte(libre: Rect, modelo: Rect | null, lienzo: { width: number; height: number }): Rect {
  const proporcion = MINIATURA_ANCHO_PX / MINIATURA_ALTO_PX;
  const contiene = (r: Rect, aire: number) => Math.max(r.w * aire, r.h * aire * proporcion);
  const tope = contiene(libre, 1);
  const base = modelo ?? libre;
  const w = modelo ? Math.min(Math.max(contiene(modelo, 1 + 2 * MINIATURA_MARGEN), Math.min(MINIATURA_RECORTE_MIN_PX, tope)), tope) : tope;
  const h = w / proporcion;
  const dentro = (centro: number, lado: number, total: number) => (lado > total ? (total - lado) / 2 : Math.min(Math.max(centro - lado / 2, 0), total - lado));
  return { x: dentro(base.x + base.w / 2, w, lienzo.width), y: dentro(base.y + base.h / 2, h, lienzo.height), w, h };
}

/** Caja de los píxeles de `zona` que no son del color liso del fondo; null si no hay ninguno. */
function cajaDibujada(src: HTMLCanvasElement, zona: Rect, fondo: number): Rect | null {
  const [x, y] = [Math.max(0, Math.floor(zona.x)), Math.max(0, Math.floor(zona.y))];
  const w = Math.min(src.width, Math.ceil(zona.x + zona.w)) - x;
  const h = Math.min(src.height, Math.ceil(zona.y + zona.h)) - y;
  if (w < 1 || h < 1) return null;
  const c = document.createElement("canvas");
  [c.width, c.height] = [w, h];
  const g = c.getContext("2d", { willReadFrequently: true });
  if (!g) return null;
  g.drawImage(src, x, y, w, h, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h).data;
  const canal = [(fondo >> 16) & 255, (fondo >> 8) & 255, fondo & 255];
  let [x0, y0, x1, y1] = [w, h, -1, -1];
  for (let i = 0; i < d.length; i += 4) {
    // 4 niveles de holgura: el redondeo del color al dibujar
    if (!d[i + 3] || canal.every((v, k) => Math.abs(d[i + k] - v) <= 4)) continue;
    const [px, py] = [(i / 4) % w, Math.floor(i / 4 / w)];
    [x0, y0, x1, y1] = [Math.min(x0, px), Math.min(y0, py), Math.max(x1, px), Math.max(y1, py)];
  }
  return x1 < 0 ? null : { x: x + x0, y: y + y0, w: x1 - x0 + 1, h: y1 - y0 + 1 };
}

/**
 * PNG (data URL) de la escena: recorte 16:9 alrededor de lo dibujado dentro de la zona libre de paneles (`recorte`);
 * si no cabe en el lienzo, se centra y lo que sobra queda del mismo color liso. Durante la captura no hay degradado ni
 * rejilla; se restituyen también si falla. No mueve la cámara.
 */
export function capturar(esc: Escena, fondo: Fondo | null, zonas: Zona[]): string | null {
  const antes = esc.scene.background;
  const rejilla = fondo?.rejilla ?? false;
  try {
    esc.scene.background = colorToken("escena-miniatura");
    fondo?.mostrarRejilla(false);
    esc.renderAhora();
    const src = esc.canvas;
    const c = document.createElement("canvas");
    [c.width, c.height] = [MINIATURA_ANCHO_PX, MINIATURA_ALTO_PX];
    const g = c.getContext("2d");
    if (!g) return null;
    // zona libre en píxeles del lienzo (llega en coordenadas normalizadas, Y hacia arriba)
    const libres = zonas.length ? zonas : [{ x: [-1, 1], y: [-1, 1] }];
    const x0 = ((Math.min(...libres.map((z) => z.x[0])) + 1) / 2) * src.width;
    const x1 = ((Math.max(...libres.map((z) => z.x[1])) + 1) / 2) * src.width;
    const y0 = ((1 - Math.max(...libres.map((z) => z.y[1]))) / 2) * src.height;
    const y1 = ((1 - Math.min(...libres.map((z) => z.y[0]))) / 2) * src.height;
    const libre = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
    const r = recorte(libre, cajaDibujada(src, libre, colorToken("escena-miniatura").getHex()), src);
    g.fillStyle = tokenCss("escena-miniatura");
    g.fillRect(0, 0, c.width, c.height);
    g.drawImage(src, r.x, r.y, r.w, r.h, 0, 0, c.width, c.height);
    return c.toDataURL("image/png");
  } catch {
    return ""; // no es un PNG: quien llama lo informa
  } finally {
    esc.scene.background = antes;
    fondo?.mostrarRejilla(rejilla);
    esc.pedirRender();
  }
}

/** Los bytes de un PNG en `data:`; se decodifica a mano porque la CSP no deja pedir `data:` con `fetch`. */
function bytesPng(url: string): Uint8Array<ArrayBuffer> | null {
  const prefijo = "data:image/png;base64,";
  if (!url.startsWith(prefijo)) return null;
  return Uint8Array.from(atob(url.slice(prefijo.length)), (c) => c.charCodeAt(0));
}

/** `soloSiFalta`: el servidor responde 412 en vez de pisar una imagen que ya existe. */
async function enviar(destino: string, png: Uint8Array<ArrayBuffer>, soloSiFalta = false): Promise<string> {
  // el token lo trae el formulario de «Cerrar sesión» del menú de usuario
  const token = document.querySelector<HTMLInputElement>('input[name="csrfmiddlewaretoken"]')?.value;
  try {
    const r = await fetch(destino, {
      method: "POST",
      body: png,
      headers: { "Content-Type": "image/png", ...(soloSiFalta ? { "If-None-Match": "*" } : {}), ...(token ? { "X-CSRFToken": token } : {}) },
      credentials: "same-origin",
      redirect: "error",
    });
    if (r.status === 200) return "Miniatura guardada.";
    if (r.status === 401) return "Su sesión venció.";
    if (r.status === 403) return "No tiene permiso para guardar la miniatura.";
    return "No se pudo guardar la miniatura.";
  } catch {
    return "No se pudo guardar la miniatura. Revise la conexión.";
  }
}

/** Primera imagen de la versión, sin avisos: si algo falla, queda el botón. */
export function guardarPrimera(destino: string, url: string | null): void {
  const png = url ? bytesPng(url) : null;
  if (png) void enviar(destino, png, true);
}

/** `tomar` devuelve el PNG de la vista, o null si todavía no hay una vista completa que guardar. */
export function crearMiniatura(destino: string, tomar: () => string | null): HTMLElement {
  const estado = el("p", { role: "status" });
  const boton = el("button", { type: "button", id: "guardar-miniatura" }, "Usar como miniatura");
  boton.addEventListener("click", () => {
    const url = tomar();
    if (url === null) {
      estado.textContent = "Espere a que la vista termine de cargar.";
      return;
    }
    const png = bytesPng(url);
    if (!png) {
      estado.textContent = "No se pudo capturar la vista.";
      return;
    }
    boton.disabled = true;
    estado.textContent = "Guardando…";
    void enviar(destino, png).then((mensaje) => {
      estado.textContent = mensaje;
      boton.disabled = false;
    });
  });
  return el("div", { id: "miniatura" }, el("h2", {}, "Miniatura"), boton, el("p", { class: "nota" }, "Guarda la vista actual para la lista de archivos."), estado);
}
