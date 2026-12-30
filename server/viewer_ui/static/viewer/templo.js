/* Templo SOFOS «de la nube al modelo» (WebGL2). © 2026 Cristobal Muñoz Montiel. Todos los derechos reservados.
 * Puntos al oeste del frente y modelo al este; la nube se muestrea sobre las mallas de gen_templo_fx.py.
 * Valores FIXTURE. Marcado: #templo[data-bin] con <picture> y <canvas>; al dibujar recibe la clase «vivo».
 */
(() => {
  "use strict";
  const CAMARA = [44, -36, 2.2], MIRA = [3, 1, 2.2], FOV = 37.5, LENTE = [-0.126, 0.18];
  const FRENTE = 10, PUNTOS = 260000, SEMILLA = 20261231;
  const LUZ = [0.8, -0.3, 0.42].map((c, _, v) => c / Math.hypot(...v));
  const OPCIONES = { alpha: true, antialias: true, premultipliedAlpha: true };

  const COMUN = `#version 300 es
precision highp float;
precision highp sampler2DShadow;
uniform mat4 uVista, uSol;
uniform vec3 uMin, uTam, uOjo, uLuz;
uniform float uFrente, uEscala, uLaser;
uniform sampler2DShadow uSombra;
const vec3 ROJO = vec3(0.831, 0.286, 0.349);
const vec3 NIEBLA = vec3(0.105, 0.102, 0.102);
const vec3 SOL = vec3(1.10, 1.02, 0.90);
vec3 albedo(float c) {
  return c < 0.5 ? vec3(0.80, 0.775, 0.735) : c < 1.5 ? vec3(0.66, 0.64, 0.615) : ROJO;
}
vec3 niebla(vec3 c, vec3 w, float cuanto) {
  return mix(c, NIEBLA, cuanto * smoothstep(38.0, 85.0, distance(w, uOjo)));
}
float sombra(vec3 w, int radio) {
  vec3 c = (uSol * vec4(w, 1.0)).xyz * 0.5 + 0.5;
  if (any(lessThan(c, vec3(0.0))) || any(greaterThan(c, vec3(1.0)))) return 1.0;
  float suma = 0.0, paso = 1.0 / float(textureSize(uSombra, 0).x);
  for (int i = -radio; i <= radio; i++)
    for (int j = -radio; j <= radio; j++)
      suma += texture(uSombra, vec3(c.xy + vec2(i, j) * paso, c.z - 0.0010));
  return suma / float((2 * radio + 1) * (2 * radio + 1));
}
float azar(vec2 p) {
  uvec2 q = uvec2(ivec2(p));
  uint h = q.x * 1597334673u ^ q.y * 3812015801u;
  h = (h ^ (h >> 16u)) * 2246822519u;
  return float(h >> 8u) / 16777216.0;
}
`;
  const ATRIBUTOS = `layout(location = 0) in vec3 aPos;
layout(location = 1) in vec2 aDato;
layout(location = 2) in vec3 aLugar;
vec3 mundo() { return uMin + aPos * uTam + aLugar; }
`;

  const VS_MALLA = COMUN + ATRIBUTOS + `out vec3 vW; out float vTono; flat out float vClase;
void main() { vW = mundo(); vTono = aDato.x / 255.0; vClase = aDato.y; gl_Position = uVista * vec4(vW, 1.0); }`;

  const FS_MALLA = COMUN + `in vec3 vW; in float vTono; flat in float vClase; out vec4 color;
void main() {
  if (azar(gl_FragCoord.xy) >= smoothstep(uFrente - 1.2, uFrente + 1.2, vW.x)) discard;
  vec3 n = normalize(cross(dFdx(vW), dFdy(vW)));
  float ndl = max(dot(n, uLuz), 0.0);
  float sol = ndl > 0.0 ? sombra(vW + n * 0.05, 2) : 0.0;
  vec3 cielo = mix(vec3(0.055, 0.053, 0.058), vec3(0.15, 0.15, 0.17), n.z * 0.5 + 0.5);
  float altura = mix(0.50, 1.05, smoothstep(0.0, 9.0, vW.z));
  vec3 c = albedo(vClase) * (cielo + SOL * ndl * sol) * mix(0.28, 1.0, vTono) * altura;
  float k = (abs(n.z) > 0.6 ? vW.y : vW.z) / 0.13, aa = fwidth(k);
  if (vClase < 1.5) {
    float L = clamp(dot(c, vec3(0.3, 0.59, 0.11)), 0.0, 1.0);
    float t = abs(fract(k) - 0.5) * 2.0;
    float tinta = 1.0 - smoothstep(0.75 - L - aa, 0.75 - L + aa, t);
    c *= 1.0 - 0.40 * tinta * (1.0 - smoothstep(0.22, 0.45, aa));
    c *= mix(0.45, 1.0, smoothstep(0.0, 0.10, abs(vW.z - 10.15)));
  } else {
    c = ROJO * (0.62 + 0.38 * sol * ndl);
  }
  c += ROJO * 0.22 * (1.0 - smoothstep(0.0, 0.7, abs(vW.x - uFrente)));
  color = vec4(niebla(c, vW, 0.60), 1.0);
}`;

  // densidad: del 100 % junto al frente al 40 % a 30 m
  const VS_PUNTOS = COMUN + ATRIBUTOS + `out vec3 vColor;
void main() {
  vec3 w = mundo();
  float solido = smoothstep(uFrente - 1.2, uFrente + 1.2, w.x);
  float densidad = mix(1.0, 0.4, clamp((uFrente - w.x) / 30.0, 0.0, 1.0));
  if (azar(vec2(gl_VertexID, 7)) < solido || azar(vec2(gl_VertexID, 11)) >= densidad) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 0.0; return;
  }
  vec4 p = uVista * vec4(w, 1.0);
  vec4 q = uVista * vec4(w + normalize(uOjo - w) * 0.16, 1.0);
  p.z = q.z / q.w * p.w;
  gl_Position = p;
  float cerca = clamp((80.0 - distance(w, uOjo)) / 40.0, 0.0, 1.0);
  gl_PointSize = max(1.0, uEscala * mix(1.1, 1.8, cerca));
  float luz = 0.50 + 1.0 * (aDato.x / 255.0) * sombra(w, 0);
  vec3 c = mix(albedo(aDato.y), vec3(0.90, 0.87, 0.84), 0.45) * luz;
  vColor = niebla(c, w, 0.30);
}`;

  const FS_PUNTOS = COMUN + `in vec3 vColor; out vec4 color;
void main() { if (length(gl_PointCoord - 0.5) > 0.55) discard; color = vec4(vColor, 1.0); }`;

  const VS_SOL = COMUN + ATRIBUTOS + `void main() { gl_Position = uSol * vec4(mundo(), 1.0); }`;
  const FS_NADA = `#version 300 es
precision highp float; out vec4 color; void main() { color = vec4(0.0); }`;

  const VS_SUELO = COMUN + `out vec3 vW;
void main() {
  vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0 - 1.0;
  vW = vec3(e * vec2(120.0, 100.0), 0.0); gl_Position = uVista * vec4(vW, 1.0);
}`;
  const FS_SUELO = COMUN + `in vec3 vW; out vec4 color;
void main() {
  vec2 c = (vW.xy - vec2(0.0, 2.0)) / 4.0;
  vec2 d = abs(fract(c - 0.5) - 0.5) / max(fwidth(c), vec2(1e-4));
  float raya = 1.0 - clamp(min(d.x, d.y) - 0.1 * uEscala, 0.0, 1.0);
  float fundido = 1.0 - smoothstep(0.35, 1.0, length((vW.xy - vec2(2.0, -2.0)) / vec2(60.0, 45.0)));
  float a = 0.55 * fundido, r = raya * 0.16 * fundido;
  vec3 piso = vec3(0.20, 0.19, 0.18) * (0.35 + 0.65 * sombra(vW + vec3(0.0, 0.0, 0.03), 2));
  color = vec4(vec3(0.796, 0.773, 0.761) * r, r) + vec4(piso * a, a) * (1.0 - r);
}`;

  // plano láser en x = frente: suma luz sobre la piedra sin escribir profundidad
  const VS_LASER = COMUN + `out vec3 vW;
void main() {
  vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1);
  vW = vec3(uFrente, e.x * 28.0 - 14.0, e.y * 16.0); gl_Position = uVista * vec4(vW, 1.0);
}`;
  const FS_LASER = COMUN + `in vec3 vW; out vec4 color;
void main() {
  float a = mix(uLaser, 0.8, 1.0 - smoothstep(0.05, 0.14, vW.z));
  color = vec4(ROJO * a, a);
}`;

  // matrices por columnas
  const resta = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const cruz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const punto = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const uni = (a) => { const n = Math.hypot(...a); return a.map((c) => c / n); };
  function mirar(ojo, a) {
    const z = uni(resta(ojo, a)), x = uni(cruz([0, 0, 1], z)), y = cruz(z, x);
    return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0,
      -punto(x, ojo), -punto(y, ojo), -punto(z, ojo), 1];
  }
  function por(a, b) {
    const r = new Array(16).fill(0);
    for (let c = 0; c < 4; c++)
      for (let f = 0; f < 4; f++)
        for (let k = 0; k < 4; k++) r[c * 4 + f] += a[k * 4 + f] * b[c * 4 + k];
    return r;
  }
  function perspectiva(aspecto, cerca, lejos) {
    const t = 1 / Math.tan((FOV * Math.PI) / 360);
    return [t / aspecto, 0, 0, 0, 0, t, 0, 0, LENTE[0], LENTE[1], (lejos + cerca) / (cerca - lejos), -1,
      0, 0, (2 * lejos * cerca) / (cerca - lejos), 0];
  }
  function ojoEn(grados) {
    const a = (grados * Math.PI) / 180, d = resta(CAMARA, MIRA);
    return [MIRA[0] + d[0] * Math.cos(a) - d[1] * Math.sin(a),
      MIRA[1] + d[0] * Math.sin(a) + d[1] * Math.cos(a), CAMARA[2]];
  }
  const vistaEn = (grados, aspecto) => por(perspectiva(aspecto, 1, 300), mirar(ojoEn(grados), MIRA));

  function mulberry32(a) {
    return () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // nube sobre las caras que miran a la cámara: peso = área x factor / d²
  function muestrear(bytes, resto, columna, lugares, min, tam, nube) {
    const lado = new DataView(bytes);
    const n = resto + columna;
    const p = new Float32Array(n * 3), tono = new Float32Array(n), clase = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < 3; k++) p[i * 3 + k] = min[k] + (lado.getUint16(i * 8 + k * 2, true) / 65535) * tam[k];
      tono[i] = lado.getUint8(i * 8 + 6) / 255;
      clase[i] = lado.getUint8(i * 8 + 7);
    }
    const caras = [], pesos = [];
    let total = 0;
    const anotar = (v, lx, ly, factor) => {
      const a = v * 3, u = [p[a + 3] - p[a], p[a + 4] - p[a + 1], p[a + 5] - p[a + 2]];
      const normal = cruz(u, [p[a + 6] - p[a], p[a + 7] - p[a + 1], p[a + 8] - p[a + 2]]);
      const hacia = [CAMARA[0] - p[a] - lx, CAMARA[1] - p[a + 1] - ly, CAMARA[2] - p[a + 2]];
      const doble = Math.hypot(...normal);
      if (!doble || punto(normal, hacia) <= 0) return;
      const peso = ((doble / 2) * factor) / punto(hacia, hacia);
      caras.push([v, lx, ly, normal[2] / doble, Math.max(0, punto(normal, LUZ) / doble)]);
      pesos.push(peso);
      total += peso;
    };
    for (let v = 0; v < resto; v += 3) anotar(v, 0, 0, 0.8);
    for (let j = 0; j < lugares.length; j += 3)
      for (let v = resto; v < n; v += 3) anotar(v, lugares[j], lugares[j + 1], 2.4);

    const salida = new ArrayBuffer(PUNTOS * 8), u16 = new Uint16Array(salida), u8 = new Uint8Array(salida);
    const azar = mulberry32(SEMILLA);
    let acumulado = 0, hechos = 0;
    caras.forEach(([v, lx, ly, nz, ndl], i) => {
      acumulado += pesos[i];
      const hasta = i === caras.length - 1 ? PUNTOS : Math.round((acumulado / total) * PUNTOS);
      for (; hechos < hasta; hechos++) {
        const r = Math.sqrt(azar()), s = azar();
        const a = 1 - r, b = r * (1 - s), c = r * s;
        const mezcla = (k) => a * p[v * 3 + k] + b * p[v * 3 + 3 + k] + c * p[v * 3 + 6 + k];
        let x = mezcla(0) + lx, z = mezcla(2);
        const y = mezcla(1) + ly;
        if (Math.abs(nz) < 0.1) z = Math.round(z / 0.1) * 0.1 + (azar() - 0.5) * 0.024;
        if (x < -8 && azar() < 0.12) {
          const k = Math.min(1, (-8 - x) / 14);
          x -= 1.5 * k * azar();
          z += 2.5 * k * azar();
        }
        [x, y, z].forEach((valor, k) => {
          u16[hechos * 4 + k] = Math.round(Math.min(1, Math.max(0, (valor - nube.min[k]) / nube.tam[k])) * 65535);
        });
        u8[hechos * 8 + 6] = Math.round(ndl * (a * tono[v] + b * tono[v + 1] + c * tono[v + 2]) * 255);
        u8[hechos * 8 + 7] = clase[v];
      }
    });
    return salida;
  }

  function crear(canvas, datos) {
    const gl = canvas.getContext("webgl2", OPCIONES);
    if (!gl) throw new Error("sin WebGL2");
    const [marca, sinUso, resto, columna, columnas] = new Uint32Array(datos, 0, 5);
    if (marca !== 0x31465453 || sinUso) throw new Error("templo.bin no reconocido");
    const caja = new Float32Array(datos, 20, 6);
    const min = caja.slice(0, 3), tam = caja.slice(3).map((v, i) => v - min[i]);
    const nube = { min: [min[0] - 2, min[1], min[2]], tam: [tam[0] + 2, tam[1], tam[2] + 3] };
    const mallaBytes = datos.slice(48, 48 + (resto + columna) * 8);
    const lugares = new Float32Array(datos.slice(48 + (resto + columna) * 8));
    const antes = performance.now();
    const puntos = muestrear(mallaBytes, resto, columna, lugares, min, tam, nube);
    const muestreoMs = performance.now() - antes;

    const programa = (vs, fs) => {
      const p = gl.createProgram();
      for (const [tipo, fuente] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
        const s = gl.createShader(tipo);
        gl.shaderSource(s, fuente);
        gl.compileShader(s);
        gl.attachShader(p, s);
      }
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error("shader");
      return p;
    };
    const P = { sol: programa(VS_SOL, FS_NADA), malla: programa(VS_MALLA, FS_MALLA),
      puntos: programa(VS_PUNTOS, FS_PUNTOS), suelo: programa(VS_SUELO, FS_SUELO),
      laser: programa(VS_LASER, FS_LASER) };

    const cargar = (contenido) => {
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, contenido, gl.STATIC_DRAW);
    };
    const lote = (desde, instancias) => {
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const atributo = (n, ...formato) => { gl.enableVertexAttribArray(n); gl.vertexAttribPointer(n, ...formato); };
      atributo(0, 3, gl.UNSIGNED_SHORT, true, 8, desde * 8);
      atributo(1, 2, gl.UNSIGNED_BYTE, false, 8, desde * 8 + 6);
      if (instancias) { atributo(2, 3, gl.FLOAT, false, 12, instancias); gl.vertexAttribDivisor(2, 1); }
      return vao;
    };
    cargar(new Uint8Array(datos, 48));
    const vaoResto = lote(0), vaoColumna = lote(resto, (resto + columna) * 8);
    cargar(puntos);
    const vaoPuntos = lote(0), vaoVacio = gl.createVertexArray();
    const mallas = () => {
      gl.bindVertexArray(vaoResto);
      gl.drawArrays(gl.TRIANGLES, 0, resto);
      gl.bindVertexArray(vaoColumna);
      gl.drawArraysInstanced(gl.TRIANGLES, 0, columna, columnas);
    };

    // sombra del sol: la geometría no se mueve, se calcula una vez
    const centro = [0, 0, 6];
    const sol = por([1 / 45, 0, 0, 0, 0, 1 / 45, 0, 0, 0, 0, -1 / 70, 0, 0, 0, -80 / 70, 1],
      mirar(centro.map((c, i) => c + LUZ[i] * 80), centro));
    const lado = Math.min(4096, gl.getParameter(gl.MAX_TEXTURE_SIZE));
    const textura = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, textura);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, lado, lado);
    const ajustar = (clave, valor) => gl.texParameteri(gl.TEXTURE_2D, gl[`TEXTURE_${clave}`], gl[valor]);
    ajustar("COMPARE_MODE", "COMPARE_REF_TO_TEXTURE");
    for (const c of ["MIN_FILTER", "MAG_FILTER"]) ajustar(c, "LINEAR");
    for (const c of ["WRAP_S", "WRAP_T"]) ajustar(c, "CLAMP_TO_EDGE");

    function usar(p, vista, frente, ojo, { laser = 0, de = { min, tam } } = {}) {
      gl.useProgram(p);
      const u = (n) => gl.getUniformLocation(p, n);
      gl.uniformMatrix4fv(u("uVista"), false, vista);
      gl.uniformMatrix4fv(u("uSol"), false, sol);
      for (const [n, v] of Object.entries({ uMin: de.min, uTam: de.tam, uOjo: ojo, uLuz: LUZ })) gl.uniform3fv(u(n), v);
      gl.uniform1f(u("uFrente"), frente);
      gl.uniform1f(u("uLaser"), laser);
      gl.uniform1f(u("uEscala"), gl.drawingBufferWidth / 1600);
      gl.uniform1i(u("uSombra"), 0);
    }

    // la textura de sombra no puede estar enlazada mientras se escribe
    const marco = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, marco);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, textura, 0);
    gl.bindTexture(gl.TEXTURE_2D, null);
    gl.viewport(0, 0, lado, lado);
    gl.enable(gl.DEPTH_TEST);
    gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(2, 4);
    usar(P.sol, sol, FRENTE, CAMARA);
    mallas();
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.bindTexture(gl.TEXTURE_2D, textura);
    gl.depthFunc(gl.LEQUAL);

    function dibujar(frente = FRENTE, giro = 0, { laser = 0.05, capas = ["suelo", "modelo", "nube", "laser"] } = {}) {
      const ojo = ojoEn(giro);
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      const vista = vistaEn(giro, w / h);
      const cuadro = (programa_, opciones) => {
        usar(programa_, vista, frente, ojo, opciones);
        gl.bindVertexArray(vaoVacio);
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      };
      gl.viewport(0, 0, w, h);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      if (capas.includes("suelo")) {
        gl.disable(gl.DEPTH_TEST);
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        cuadro(P.suelo);
        gl.disable(gl.BLEND);
        gl.enable(gl.DEPTH_TEST);
      }
      // 1) profundidad de la malla: la nube no se ve a través de los muros
      gl.colorMask(false, false, false, false);
      gl.polygonOffset(1, 2);
      usar(P.sol, sol, frente, ojo);
      gl.uniformMatrix4fv(gl.getUniformLocation(P.sol, "uSol"), false, vista);
      mallas();
      gl.colorMask(true, true, true, true);
      gl.polygonOffset(0, 0);
      // 2) modelo a la derecha del frente; 3) puntos a la izquierda; 4) plano láser
      if (capas.includes("modelo")) {
        usar(P.malla, vista, frente, ojo);
        mallas();
      }
      if (capas.includes("nube")) {
        usar(P.puntos, vista, frente, ojo, { de: nube });
        gl.bindVertexArray(vaoPuntos);
        gl.drawArrays(gl.POINTS, 0, PUNTOS);
      }
      if (capas.includes("laser")) {
        gl.enable(gl.BLEND);
        gl.blendFuncSeparate(gl.ONE, gl.ONE, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        gl.depthMask(false);
        cuadro(P.laser, { laser });
        gl.depthMask(true);
        gl.disable(gl.BLEND);
      }
    }
    return { dibujar, gl, muestreoMs };
  }

  function iniciar(caja) {
    // al desplazar la página el fondo se atenúa (CSSOM: lo permite la política de contenido)
    const mundo = document.getElementById("mundo");
    mundo?.addEventListener("scroll", () => {
      caja.style.opacity = String(1 - 0.65 * Math.min(1, mundo.scrollTop / 300));
    }, { passive: true });

    const canvas = caja.querySelector("canvas");
    if (!canvas || !caja.dataset.bin || innerWidth < 760 || matchMedia("(prefers-reduced-motion: reduce)").matches ||
      navigator.connection?.saveData || !canvas.getContext("webgl2", OPCIONES)) return;

    const suave = (t) => t * t * (3 - 2 * t);
    const volver = () => { caja.classList.remove("vivo"); canvas.hidden = true; };
    canvas.addEventListener("webglcontextlost", volver);

    const arrancar = async () => {
      try {
        const respuesta = await fetch(caja.dataset.bin);
        if (!respuesta.ok) return;
        const escena = crear(canvas, await respuesta.arrayBuffer());
        let visto = true;
        try {
          visto = !!sessionStorage.getItem("templo");
          sessionStorage.setItem("templo", "1");
        } catch { /* sin almacén no hay entrada */ }
        let inicio = null, cursor = 0, destino = 0, pedido = 0, entrada = !visto;

        const cuadro = (ahora) => {
          pedido = 0;
          if (canvas.hidden) return;
          let frente = FRENTE, giro = cursor, laser = 0.05;
          if (entrada) {
            inicio ??= ahora;
            const t = Math.min(4.5, (ahora - inicio) / 1000);
            frente = t < 2 ? FRENTE + 13 * suave(t / 2) : FRENTE + 13 - 13 * suave((t - 2) / 2.5);
            giro = -6 * Math.sin((Math.PI * t) / 4.5) ** 2;
            entrada = t < 4.5;
            if (entrada) laser = 0.14;
          } else {
            cursor += (destino - cursor) * 0.08;
            if (Math.abs(destino - cursor) < 0.01) cursor = destino;
            giro = cursor;
          }
          escena.dibujar(frente, giro, { laser });
          caja.classList.add("vivo");
          if (entrada || cursor !== destino) pedir();
        };
        const pedir = () => { pedido ||= requestAnimationFrame(cuadro); };
        const medir = () => {
          const dpr = Math.min(devicePixelRatio || 1, 2);
          const w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
          if (w && h && (canvas.width !== w || canvas.height !== h)) {
            canvas.width = w;
            canvas.height = h;
            pedir();
          }
        };
        new ResizeObserver(medir).observe(canvas);
        addEventListener("pointermove", (e) => {
          const nuevo = (e.clientX / innerWidth - 0.5) * 6;
          if (Math.abs(nuevo - destino) > 0.02) { destino = nuevo; pedir(); }
        }, { passive: true });
        medir();
        pedir();
      } catch { volver(); /* queda la imagen, sin mensaje */ }
    };
    if (document.readyState === "complete") arrancar();
    else addEventListener("load", arrancar, { once: true });
  }

  window.SofosTemplo = { crear, vistaEn, FRENTE };
  const caja = document.getElementById("templo");
  if (caja) iniciar(caja);
})();
