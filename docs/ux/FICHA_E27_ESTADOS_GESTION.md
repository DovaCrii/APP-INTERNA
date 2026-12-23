# Ficha — Encargo 27: estados tintados, «sin dato» neutro y cifras en Control
(Opus 5.6 · 2026-12-22 · rama `encargo-27-estados-gestion` desde `origin/main`)

## 1. Objetivo y fuera de alcance
- **Objetivo:** reconocer cada estado por forma, palabra y fondo; que «sin dato» no parezca información; y leer el resultado del control antes que la tabla.
- **Fuera:** visor, `tokens.css`, `contracts/`, kernel, cabecera con marca (D4), dependencias, `.aviso` y el caso A de Control (`puntos.tipo == "comprobacion"`).

## 2. Hechos y supuestos
- [H] «sin dato» se pinta como «Información sin dato»: `presentacion.py:67` y `vistas.py:119,130,140`.
- [H] Con un máximo nulo, `_control.html:39` muestra «sin dato mm». El esquema `frame-link-1` admite nulo.
- [H] `maximos.comprobacion_h_mm` existe en el contrato y no se muestra.
- [H] ADR 0035 descarta tarjetas con sombra. Estas son planas, con borde de 1 px.
- [E] Peor caso de `--text-muted` sobre los cuatro fondos: claro 5,58 (info) y oscuro 6,85 (aviso).
- [E] `--border-strong` sobre `--surface-2`: 3,84 en claro y 3,95 en oscuro.

## 3. Decisiones del usuario
Ninguna bloquea. D6 cubre las formas comunes. El visor conservará sus íconos actuales hasta su propio encargo; la diferencia temporal se declara en el informe.

## 4. Tareas

**T0. Árbol de trabajo**
- `git fetch origin; git worktree add D:\I+D\APP-INTERNA-wt\e27 -b encargo-27-estados-gestion origin/main`
- Luego `pixi install`, `pixi run sync-estaticos` y `pixi run test`.
- Criterio: línea base anotada. Si algo ya falla, se registra antes de editar.

**T1. Formas propias en el sprite** (depende de T0)
- Archivos: `scripts/sync_estaticos.py`, `server/core/estados.py`, `server/tests/ui/test_estaticos.py`; nuevos en `server/core/iconos_propios/`.
- Cada SVG usa `viewBox="0 0 24 24"`, sin `fill`, `stroke` ni color:

| Archivo | Contenido |
|---|---|
| `octagono-error.svg` | `<path d="M8 3h8l5 5v8l-5 5H8l-5-5V8z"/><path d="M9.5 9.5l5 5M14.5 9.5l-5 5"/>` |
| `rombo-info.svg` | `<path d="M12 2.5L21.5 12 12 21.5 2.5 12z"/><path d="M12 11.5v4.5M12 8h.01"/>` |
| `cuadro-rayado.svg` | `<path d="M4 4h16v16H4z"/><path d="M4 14L14 4M4 20L20 4M10 20L20 10"/>` |
| `circulo-sin-dato.svg` | `<circle cx="12" cy="12" r="9" stroke-dasharray="3.5 3.57"/>` |

- `ICONOS` (Tabler) queda en `("alert-triangle", "circle-check", "copy")`. Nueva constante `ICONOS_PROPIOS` con los cuatro nombres. `construir_sprite` agrega ambos grupos a `iconos.svg`.
- `estados.ICONOS`: error → `octagono-error`, advertencia → `alert-triangle`, correcto → `circle-check`, informacion → `rombo-info`, fixture → `cuadro-rayado`.
- En `test_estaticos.py`: comprobar 3 + 4 símbolos y borrar `alert-triangle.svg` en lugar de `flask.svg` en la prueba de ícono faltante. Es cambio de contrato aprobado, no elusión.
- Criterio: 7 símbolos con `id` único. Negativo: quitar un SVG propio produce `FaltaEntrada`.
- `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui/test_estaticos.py`

**T2. Nivel «sin-dato»** (T1)
- Archivos: `server/core/estados.py`, `server/topografia/presentacion.py`, `server/topografia/vistas.py`, `server/core/templates/core/_cajetin.html`, `server/topografia/templates/topografia/_derivados.html`, `server/tests/ui/test_parciales.py`.
- Nuevo nivel `sin-dato`: palabra «sin dato», ícono `circulo-sin-dato`, nunca con franja.
- `contexto_estado` vacía `texto` cuando es igual a la palabra, para no repetirla.
- `estado_georref(None)` y las etapas Cabecera leída, Control y Derivados usan ese nivel cuando su texto es `SIN_DATO`. El campo `texto` de esas funciones no cambia.
- Texto suelto «sin dato» en el cajetín, el SHA de Derivados y las partes de `_datos_georref`: clase `sin-dato`.
- Criterio: el estado muestra «sin dato» una sola vez y sin «Información». Negativo: `estado_georref("VINCULADO")` conserva advertencia y franja.
- `pixi run python -m pytest server/tests/ui/test_parciales.py server/tests/django/test_vista_levantamiento.py`

**T3. Fondos por estado** (T2)
- Archivos: `server/core/static/ui/gestion.css`; nuevo `server/tests/ui/test_contraste_estados.py`.
- Usar `background-color`, nunca `background`, para no borrar la franja:

| Clase | Fondo | Borde |
|---|---|---|
| `.estado--error` | `--error-bg` | `currentColor` |
| `.estado--advertencia` | `--aviso-bg` | `currentColor` |
| `.estado--correcto` | `--ok-bg` | `currentColor` |
| `.estado--informacion` | `--info-bg` | `currentColor` |
| `.estado--fixture` | `--surface`, con su franja | `currentColor` |
| `.estado--sin-dato` | `--surface-2` | 1 px discontinuo `--border-strong` |

- En `.estado--sin-dato`, ícono y palabra en `--text-muted`, peso 400. `.sin-dato { color: var(--text-muted); }`.
- La prueba lee `tokens.css` en claro y oscuro. Exige ≥ 4,5 para `--text`, `--text-muted` y el `-fg` propio sobre cada fondo tintado, y ≥ 3 para la franja `--aviso-fg` sobre `--aviso-bg` y `--surface`, y para `--border-strong` sobre `--surface-2`.
- Negativo: `--accent` como texto sobre `--ok-bg` claro debe fallar.
- `pixi run python -m pytest server/tests/ui/test_contraste_estados.py server/tests/ui/test_css_gestion.py`

**T4. Tarjetas de cifras en Control** (T3)
- Archivos: `_control.html`, `presentacion.py`, `gestion.css`, `docs/ux/GLOSARIO_UI.md`, `server/tests/django/test_vista_levantamiento.py`; nuevos `server/topografia/templatetags/__init__.py` y `control.py`.
- Mover el `<dl class="lista-datos lista-datos--fuente">` del vínculo antes de la tabla, dentro de `<div class="cifras">`. Conservar intactos su clase y el marcado de las cinco filas actuales cuando hay valor.
- Orden de las siete tarjetas:
  1. Resultado (doble ancho)
  2. Comprobación independiente, máx. 2D
  3. Comprobación independiente, máx. vertical (término nuevo del glosario; «No usar»: Peor caso vertical)
  4. RMS de ajuste 2D
  5. RMS de ajuste H
  6. Tolerancia 2D
  7. Tolerancia vertical
- `presentacion.resumen_comprobacion(filas)` usa solo los `resultado.nivel` ya calculados:
  - sin niveles → `sin-dato`;
  - algún error → `error`, «Fuera de la tolerancia», detalle «k de n»;
  - si no → `correcto`, «Dentro de la tolerancia», detalle «n de n».
- La plantilla la llama con un `simple_tag` sobre `puntos.filas`. Bajo el estado va «2D y vertical, según la tolerancia declarada».
- Valor nulo: `<span class="sin-dato">sin dato</span>`, sin unidad.
- CSS, con selector `.cifras > .lista-datos--fuente` para ganar a las reglas actuales:
  - 2 columnas; 4 desde 60rem; separación `--esp-3`; la primera tarjeta ocupa 2 columnas;
  - tarjeta: una columna, `--surface`, borde 1 px `--border-strong`, radio `--radio-2`, relleno `--esp-4`, sin sombra;
  - `dt` en `--fs-12`; `dd.num` en `--fs-24`, peso 600, a la izquierda; fuente en `--fs-12`;
  - en `forced-colors`, borde `CanvasText`.
- Criterio: 7 tarjetas antes de `<table>`, en 2 filas a 1280 px y 4 a 360 px. Las pruebas `t9_7` y `t9_10` pasan sin modificarse.
- Negativos: tolerancia 0 da «Fuera de la tolerancia»; solo puntos de ajuste da «sin dato»; un máximo nulo no produce «sin dato mm».
- `pixi run python -m pytest server/tests/django/test_vista_levantamiento.py`

**T5. E2E y capturas** (T4)
- Archivos: `web-viewer/e2e-gestion/medidas.ts`; nuevo `web-viewer/e2e-gestion/estados-e27.spec.ts`.
- `paresNoTexto` mide la franja contra el fondo del propio elemento, además del fondo del padre.
- La prueba nueva cubre fondo calculado por nivel, filas de tarjetas a 360 y 1280 px, claro y oscuro, y `forced-colors`.
- Negativo: inyectar `background: var(--aviso-bg)` en un estado con franja debe hacer fallar la detección de franja.
- Criterio: axe sin faltas serias ni críticas y sin desborde horizontal.
- `pixi run e2e-gestion`

**T6. Documentación** (T5)
- Enmienda aditiva en `docs/adr/0035-capa-visual-gestion.md`: formas comunes, fondos por estado, nivel `sin-dato` y tarjetas planas.

## 5. Coordenadas, unidades y precisión
Sin efecto. E/N/EL, mm y copia técnica no cambian. Lo cubren `test_control_muestra_cuatro_puntos_en_es_cl_y_copia_tecnica_exacta` y la prueba E2E de copia.

## 6. Contratos tocados
Ninguno. Si aparece la necesidad de tocar uno, detenerse.

## 7. Riesgos
- «Correcto» frente a una tolerancia FIXTURE puede leerse como aprobación de ingeniería. La fuente queda visible en su tarjeta y se mantiene «Este control no afirma cumplimiento de ninguna norma».
- Una regla `background` abreviada borraría la franja. La detecta T5.

## 8. Verificación final
`pixi run lint; pixi run test; pixi run e2e-gestion`, `/verificar-cambios` y subagente `reviewer`. Luego Opus revisa las capturas de Resumen y Control a 360 y 1280 px, en claro y oscuro.

## 9. Cierre
`docs/INFORME_ENCARGO27.md` y `knowledge/ESTADO.md`. No afirmar cumplimiento WCAG ni «sin regresiones».
