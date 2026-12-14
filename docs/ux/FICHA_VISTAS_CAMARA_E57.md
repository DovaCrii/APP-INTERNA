Ficha de Opus 5.5 del 2026-12-14, guardada textualmente. Requisito del usuario: ver desde los E57 las vistas de cámara en el visor de topografía.
Decisiones aprobadas por el usuario el 2026-12-14: D-E1 alcance (a) panorama/pinhole, salto a pose, alternar nube/imagen, sin superposición en la primera entrega; D-E3 (a) contrato nuevo camera-views-1 + valor aditivo VISTAS_CAMARA en topo-derivative-1, con gate humano (diff a su aprobación) al llegar a T1; D-E5 límites como FIXTURE rotulados (textura 8192 px, miniatura 256 px, |q| 1e-6, superposición 200.000 puntos).
Pendiente del usuario: D-E4 (escáneres y E57 reales de J.E.J.; muestra fuera del repo).

# Ficha — Encargo <n a fijar>: Vistas de cámara desde E57 en el visor de topografía (Opus 5.5 · 2026-12-14 · rama propuesta `encargo-<n>-e57-vistas`, sale de `main` después de la fusión de topo)

## 1. Objetivo y fuera de alcance
**Interpretación del requisito (debe confirmarla en D-E1).** Que las imágenes 2D con pose de un E57 de escáner láser se vean en el visor como vistas de cámara de cada estación. Eso incluye:
- ver la foto o el panorama de la estación;
- poner la cámara del visor en la pose del escáner;
- alternar entre la nube y la imagen;
- opcionalmente, ver la nube proyectada sobre la imagen.

**Fuera de alcance:**
- Convertir los puntos del E57 a COPC. `topo_copc` hoy solo acepta LAS/LAZ (`D:\I+D\APP-INTERNA-topo\worker\jej_worker\topo_copc.py:19`).
- Las cámaras de Metashape o Pix4D (P1 del plan v2).
- La distorsión de lente (`pinholeCameraDistortionExt`).
- Editar o volver a escribir E57.
- La georreferencia: C-15 sigue abierta.

## 2. Hechos y supuestos
**El formato E57**
- [H] `Image2D` tiene `pose` («coordinate frame of the camera in the file-level coordinate system»), `associatedData3DGuid` y una de cuatro representaciones: visualReference, pinhole, spherical o cylindrical. El blob puede ser JPEG o PNG, con máscara PNG opcional ([libE57Format E57SimpleData.h](https://github.com/asmaloney/libE57Format/blob/master/include/E57SimpleData.h), consultado el 2026-12-14).
- [H] Unidades por representación:
  - pinhole: `focalLength`, `pixelWidth` y `pixelHeight` en m; `principalPointX/Y` en px;
  - esférica: `pixelWidth/Height` en rad;
  - cilíndrica: `pixelWidth` en rad, `pixelHeight` en m, `radius` en m y `principalPointY`.
  Fuente: misma de la viñeta anterior.
- [H] La pose es un cuaternión unitario `w,x,y,z` con `w ≥ 0` más una traslación en m (misma fuente).
- [H] El marco del archivo es dextrógiro, en metros, con Z arriba ([e57 bestCoordinates](https://e57-3d-imgfmt.sourceforge.net/bestCoordinates.html), 2026-12-14).
- [H] Ecuaciones publicadas en esa misma página:
  - pinhole, con z<0: `X=ppX−(x/z)(f/pw)` e `Y=ppY−(y/z)(f/ph)`;
  - esférica: `X=W/2−θ/pw` e `Y=H/2−φ/ph`, con θ medido en sentido antihorario desde +X;
  - el origen (0,0) es la esquina superior izquierda.
- [S] Con esas ecuaciones, +y de la cámara cae hacia abajo en la imagen. Eso podría ser una errata del documento. La norma ASTM E2807 (de pago) es NV, y la convención real de cada fabricante también es NV.
- [E] p_archivo = R·p_cámara + t, según la redacción de «pose».

**Bibliotecas**
- [H] PDAL `readers.e57` lee solo puntos cartesianos: no lee imágenes ni nubes esféricas, y necesita un plugin dinámico ([pdal.io](https://pdal.io/en/latest/stages/readers.e57.html), 2026-12-14). No dice si aplica la pose del scan: NV.
- [H] En el entorno `geo` está listado pero no se probó (`D:\I+D\APP-INTERNA-gestion\docs\VERSIONES.md:51`).
- [H] libE57Format tiene licencia BSL-1.0 y su última versión es la v3.5.0, del 10 de diciembre; el año es NV ([GitHub](https://github.com/asmaloney/libE57Format/releases)). En conda-forge la última es la 3.4.1 ([anaconda.org](https://anaconda.org/conda-forge/libe57format)).
- [H] pye57 0.4.19 (26-11-2025) tiene licencia MIT, pide Python ≥3.10 y trae wheels `win_amd64` ([PyPI](https://pypi.org/project/pye57/)).
- [H] pye57 no tiene una API de imágenes, pero sí expone `ImageFile`, `StructureNode`, `VectorNode` y `BlobNode.read_buffer()`/`write` ([libe57_wrapper.cpp master](https://raw.githubusercontent.com/davidcaron/pye57/master/src/pye57/libe57_wrapper.cpp)). Con eso basta para leer `images2D` y para escribir el fixture.
- NV: que esas funciones estén en el wheel 0.4.19, la versión de libE57Format que trae ese wheel, la licencia de Pillow y que pye57 esté en conda-forge (la página dio 404, así que habría que instalarlo con `pypi-dependencies` de pixi).

**Repositorio**
- [H] `topo-derivative-1` tiene una sola `salida` y `tipo` admite solo COPC, MDT_COG, CURVAS y MUESTREO (`D:\I+D\APP-INTERNA-topo\contracts\schemas\topo-derivative-1.schema.json:13,48-57`). Por eso no sirve para N imágenes.
- [H] ADR 0034 §4: el derivado hereda el `marco_id` y las coordenadas pasan tal cual, sin transformar CRS (`docs\adr\0034-topografia-worker-aerogeo-externo.md:15`).
- [H] En la v3.1 el dock izquierdo tiene Árbol, Visibilidad y Vistas (`D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_VISOR_V3_1.md:13`).
- [H] La nube COPC en el visor no está diseñada (`D:\I+D\APP-INTERNA-topo-ui\docs\ux\HOJA_DE_RUTA_2026-12-14.md:56,82`).
- [E] Los panoramas de escáner pasan con frecuencia los 16k px de ancho, que es más que el `maxTextureSize` habitual. Por eso hace falta un derivado reducido.

## 3. Decisiones del usuario (opciones y recomendación)
- **D-E1, alcance.**
  - Opciones: (a) la interpretación de §1; (b) solo ver las fotos sin pose; (c) además, la nube proyectada desde el primer día.
  - Recomiendo (a). Sin esta decisión no empieza nada.
- **D-E2, primera entrega.**
  - Opciones: (a) panorama y pinhole, salto a la pose y cuadro de cámara en la escena, sin superposición; (b) con superposición.
  - Recomiendo (a). La superposición necesita una nube cargada en el visor (COPC, ola 4) y queda como T12 diferida.
- **D-E3, contrato.**
  - Opciones: (a) esquema nuevo `camera-views-1`, más el valor aditivo `VISTAS_CAMARA` en `topo-derivative-1.tipo` (su `salida` es el manifiesto); (b) solo el esquema nuevo; (c) ampliar `project-package-1`.
  - Recomiendo (a), porque mantiene una sola cadena de derivados. Pasa por el gate humano.
- **D-E4, datos reales para validar la convención.** Necesito saber qué escáneres y software usa J.E.J. (FARO SCENE, Leica Cyclone/RTC360, Trimble u otro) y si sus E57 traen panoramas esféricos o caras pinhole tipo cubemap. Recomiendo una muestra fuera del repositorio, de solo lectura, que Opus revise. Sin ella solo se afirma la convención publicada, no la de los equipos reales.
- **D-E5, límites FIXTURE hasta tener fuente.**
  - Lado máximo de la textura reducida: 8192 px.
  - Miniatura: 256 px.
  - Tolerancia de |q|: 1e-6.
  - Presupuesto de la superposición: 200.000 puntos.
  - Recomiendo aprobarlos como FIXTURE y rotulados.

## 4. Tareas (un commit cada una; sin push hasta el final)
| T | Archivos | Depende de | Criterio medible | Comando |
|---|---|---|---|---|
| T0 | `docs/VERSIONES.md` y una prueba de sondeo `worker/tests/test_e57_sondeo.py` (marca `geo`) | D-E1 | Anota las versiones de pye57 y de su libE57Format; `BlobNode.read_buffer` existe; `readers.e57` lee el fixture de T3 (sí/no, sin afirmar nada más) | `pixi run -e geo pytest worker/tests/test_e57_sondeo.py` |
| T1 | **Gate humano.** `contracts/schemas/camera-views-1.schema.json`; `topo-derivative-1` (+`VISTAS_CAMARA`); `contracts/fixtures/camaras/{vistas_fx.json,sin_vistas_fx.json,negativos_vistas.json}` | D-E3 | El esquema valida los 2 positivos y rechaza los ≥8 negativos: q no unitario, w<0, unidad ausente, pinhole sin focal, FIXTURE en un derivado real, `SIN_VISTAS` con vistas, SHA mal formado, tipo desconocido | `pixi run test -k camera_views` |
| T2 | `server/jej_kernel/camara_e57.py` y `server/tests/test_camara_e57.py` | T1 | Funciones puras en float64: cuaternión→R; proyección pinhole, esférica y cilíndrica según §2; inversa píxel→rayo; ida y vuelta ≤1e-9 px; golden ≤0,01 px; negativo: punto detrás de la cámara pinhole → `None` | `pixi run test -k camara_e57` |
| T3 | Generador `tools/fx/generar_e57_vistas.py`, tarea pixi `gen-e57-fx` y fixture de salida en `tmp/` (no binario en git) más `contracts/fixtures/camaras/e57_fx_esperado.json` | T2 | E57 determinista: 2 scans, 1 imagen esférica de 512×256, 1 pinhole de 320×240 y 1 E57 sin `images2D`. Cada imagen trae una marca de 3×3 px en la proyección de un punto 3D conocido. Dos ejecuciones dan el mismo SHA | `pixi run -e geo gen-e57-fx` ×2 y comparar los SHA |
| T4 | `worker/jej_worker/topo_e57_vistas.py`, `tasks.py` y `worker/tests/test_topo_e57_vistas.py` | T1–T3 y `topo_comun` (Topo-0 T1–T11 fusionado) | Extrae los blobs sin recodificar (el SHA de la imagen es igual al del blob), la miniatura y la textura reducida (D-E5), y escribe el manifiesto `camera-views-1` y su `topo-derivative-1`. Pose ±1e-6 mm. El centroide de la marca coincide con la proyección del kernel con error ≤0,5 px. **Negativos:** sin `images2D` → TERMINADO con `estado_vistas=SIN_VISTAS`; blob truncado o q inválido → vista en `omitidas[]` con motivo; extensión de distorsión → `superposicion: NO_SOPORTADA`; un archivo no E57 → `EntradaInvalida` | `pixi run -e geo pytest worker/tests/test_topo_e57_vistas.py` |
| T5 | ADR `docs/adr/00NN-vistas-camara-e57.md` (PROPUESTO; número libre después de 0041, verificarlo en todas las ramas) y fila nueva en ADR 0010 (pye57 MIT, libE57Format BSL-1.0, Pillow NV) | T4 | Cita ADR 0004, 0032, 0034 y 0023 sin contradecirlos | revisión `reviewer` |
| T6 | Wireframe de Opus (`docs/ux/FICHA_VISTAS_CAMARA_WIREFRAMES.md`, lo escribe Sonnet copiando el texto de Opus) | T5 y v3.1 T5 | Opus aprueba el diseño antes de T7–T11 (CLAUDE.md §0) | — |
| T7 | `web-viewer/src/vistas-camara/{manifiesto,proyeccion}.ts` y `test/vistas-camara.test.ts` | T1 y T2 | Validación del manifiesto; la proyección en TS reproduce el golden de T2 con ≤0,01 px; pose → escena con `proyectadoAEscena` (geo-core solo se lee); negativo: manifiesto con otro `marco_id` → rechazo con mensaje | `pixi run test-visor` |
| T8 | `src/vistas-camara/panel.ts` y `app.ts` (pestaña «Estaciones» en el dock izquierdo) | T6 y T7 | Lista con miniatura, nombre, tipo (Esférica/Pinhole/Cilíndrica/Foto sin pose) y fecha. Vacío: «Este E57 no trae vistas de cámara.» Lista de omitidas con su motivo. Densidad ≤8 controles | `pixi run e2e-visor -g estaciones` |
| T9 | `src/vistas-camara/marcadores.ts` | T8 | Pirámide de cámara (pinhole) o esfera pequeña (esférica) en RTC float32; posición en pantalla ±1 px respecto de la pose proyectada; presupuesto `rtcDentroDePresupuesto` | `pixi run e2e-visor -g marcadores` |
| T10 | `src/vistas-camara/modo-imagen.ts` | T9 | **Esférica:** esfera invertida centrada en la estación, con rumbo, inclinación y FOV; la marca del fixture cae en la dirección 3D conocida con ≤1 px a 1280×800. **Pinhole:** FOV vertical = 2·atan(H·ph/2f) ±0,01°. Volver a la nube restaura la cámara anterior (deepEqual) | `pixi run e2e-visor -g modo-imagen` |
| T11 | Textos, `GLOSARIO_UI.md`, `atajos.md` y transversales | T10 | Axe 0 en 4 estados; forced-colors; claro y oscuro; `atajosDuplicados()` vacío | `pixi run e2e-visor` |
| T12 (diferida, D-E2) | `src/vistas-camara/superposicion.ts` | COPC en el visor | La nube del mismo `origen.sha256` o con frame-link declarado se proyecta en la imagen, con presupuesto D-E5. Negativo: otro marco sin vínculo → deshabilitado con su motivo | — |

**Diseño base del visor, para que Opus lo cierre en T6:**
- **Banda superior del modo imagen:** «Vista de cámara · {estación} · Esférica · Pose en el marco del levantamiento · Georreferencia NO validada», más el botón [Volver a la nube (Esc)].
- **Atajos:**
  - C alterna nube e imagen [S], si no choca con otro atajo;
  - RePág y AvPág pasan a la estación anterior o siguiente;
  - las flechas cambian rumbo e inclinación;
  - + y − cambian el FOV;
  - Esc sale.
- **Accesibilidad:** la lista usa `role="listbox"`; la imagen tiene `role="img"` con un `aria-label` que da estación y orientación; `aria-live="polite"` solo responde a acciones.
- **Estados:** cada uno con ícono y palabra (Con vistas · Sin vistas · Omitida · En proceso · Fallido).
- **Textos:** en usted.

## 5. Coordenadas, unidades y precisión
- La pose está en el marco del archivo E57, en m. Se interpreta en el `marco_id` del levantamiento, sin transformarla, igual que COPC (ADR 0034 §4).
- Se convierte a mm en float64 en la CPU y se pasa a la GPU en float32 relativo a RTC (ADR 0004).
- Los ejes del E57 (Z arriba, dextrógiro) coinciden con E/N/EL [S]. T7 lo verifica con el golden.
- No se toca `geo-core`.
- Goldens: `e57_fx_esperado.json` (T3) y el golden de proyección (T2).

## 6. Contratos que requieren su aprobación
- `camera-views-1` (esquema nuevo);
- el valor `VISTAS_CAMARA` en `topo-derivative-1`;
- los fixtures en `contracts/fixtures/camaras/`.

No se tocan `reglas.py` ni `geo-core`.

## 7. Riesgos y controles negativos
- **Convención pinhole o esférica distinta según fabricante.** Mitigación: el manifiesto lleva `convencion: "E57_PUBLICADA"` y la marca de T3. La validación con equipos reales queda en NV hasta D-E4.
- **El wheel de pye57 sin `BlobNode`:** T0 lo detecta. La alternativa es un binding propio de libE57Format (BSL-1.0), que requiere una ADR.
- **Panoramas enormes:** textura reducida, más un aviso de que la vista no es de resolución completa.
- **Datos del piloto en el repositorio:** prohibido. Solo el fixture sintético.

## 8. Verificación
`/verificar-cambios`, más la revisión del subagente `reviewer`. Opus revisa las capturas de T8–T11.

## 9. Cierre (lo hace Sonnet)
`docs/INFORME_ENCARGO<n>.md` y `knowledge/ESTADO.md`.

**Qué NO afirmar:**
- georreferencia validada;
- exactitud real de la pose de los equipos J.E.J.;
- «sin regresiones»;
- que `readers.e57` aplica la pose;
- que la superposición está hecha antes de T12.

---

**Fuentes:**
- [libE57Format E57SimpleData.h](https://github.com/asmaloney/libE57Format/blob/master/include/E57SimpleData.h)
- [libE57Format releases](https://github.com/asmaloney/libE57Format/releases)
- [e57 bestCoordinates](https://e57-3d-imgfmt.sourceforge.net/bestCoordinates.html)
- [PDAL readers.e57](https://pdal.io/en/latest/stages/readers.e57.html)
- [pye57 en PyPI](https://pypi.org/project/pye57/)
- [pye57 libe57_wrapper.cpp](https://raw.githubusercontent.com/davidcaron/pye57/master/src/pye57/libe57_wrapper.cpp)
- [libe57format en conda-forge](https://anaconda.org/conda-forge/libe57format)
- [docs.rs, crate e57](https://docs.rs/e57/0.11.12/src/e57/images.rs.html)

**Archivos clave:**
- `D:\I+D\APP-INTERNA-topo\contracts\schemas\topo-derivative-1.schema.json`
- `D:\I+D\APP-INTERNA-topo\worker\jej_worker\topo_copc.py`
- `D:\I+D\APP-INTERNA-topo\docs\adr\0034-topografia-worker-aerogeo-externo.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_VISOR_V3_1.md`
- `D:\I+D\APP-INTERNA-topo-ui\docs\ux\HOJA_DE_RUTA_2026-12-14.md`
- `D:\I+D\APP-INTERNA\web-viewer\src\geo-core\geo.ts`
