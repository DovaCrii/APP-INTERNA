// Marca de agua para quien revisa (ficha del viewer §2). El servidor decide a quién: `data-marca-agua` trae quién
// mira y la fecha; sin ese dato no hay marca. Disuade: se puede quitar desde el navegador y no reemplaza permisos.
import { MARCA_AGUA_ANGOSTO, MARCA_AGUA_ANGULO_GRADOS, MARCA_AGUA_CONTORNO_PX, MARCA_AGUA_OPACIDAD, MARCA_AGUA_PASO_ANGOSTO_PX, MARCA_AGUA_PASO_PX } from "./config";

const SVG = "http://www.w3.org/2000/svg";
export const MARCA_AGUA_LEYENDA = "Solo para revisión";

/** Todo con atributos de presentación: la CSP del servidor no admite estilos en línea ni imágenes `data:`. */
export function montarMarcaAgua(donde: Element, quien: string | undefined): void {
  const texto = quien?.trim();
  if (!texto) return;
  const nodo = (nombre: string, atributos: Record<string, string | number>, ...hijos: Array<Node | string>) => {
    const n = document.createElementNS(SVG, nombre);
    for (const [k, v] of Object.entries(atributos)) n.setAttribute(k, String(v));
    n.append(...hijos);
    return n;
  };
  const linea = (s: string) => nodo("text", { "text-anchor": "middle", "stroke-width": MARCA_AGUA_CONTORNO_PX, "stroke-linejoin": "round", "paint-order": "stroke" }, s);
  const textos = [linea(texto), linea(MARCA_AGUA_LEYENDA)];
  const patron = nodo("pattern", { id: "marca-agua-patron", patternUnits: "userSpaceOnUse", patternTransform: `rotate(${MARCA_AGUA_ANGULO_GRADOS})` }, ...textos);
  const angosto = matchMedia(MARCA_AGUA_ANGOSTO);
  const repartir = () => {
    const paso = angosto.matches ? MARCA_AGUA_PASO_ANGOSTO_PX : MARCA_AGUA_PASO_PX;
    patron.setAttribute("width", String(paso));
    patron.setAttribute("height", String(paso));
    textos.forEach((n, i) => {
      n.setAttribute("x", String(paso / 2));
      n.setAttribute("y", String(paso / 2 + (i ? 12 : -8)));
    });
  };
  repartir();
  angosto.addEventListener("change", repartir);
  // dentro de la escena: sobre el lienzo y bajo paneles y barras
  donde.append(
    nodo(
      "svg",
      { id: "marca-agua", "aria-hidden": "true", focusable: "false", width: "100%", height: "100%" },
      nodo("defs", {}, patron),
      nodo("rect", { width: "100%", height: "100%", fill: "url(#marca-agua-patron)", opacity: MARCA_AGUA_OPACIDAD }),
    ),
  );
}
