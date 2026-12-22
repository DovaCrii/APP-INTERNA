# Informe Encargo 24 (E24b): marcos de levantamiento en el visor

Rama `encargo-24-visor-marcos` desde `origin/main` (`9fa6ac0`). Ficha: `docs/ux/FICHA_E24_VISOR_MARCOS.md`, Parte D. Implementa `claude-sonnet-5-6`. Sin push ni PR.

**Estado: no terminado.** La suite E2E del visor no está en verde: quedan fallas fuera de la tabla T9 autorizada (§4), que vuelven a Opus y al usuario. No se afirma «sin regresiones» (visor reconstruido, ADR 0023).

## 1. Decisiones del usuario (respondidas en el chat, «Aprobar los tres», y transmitidas por el coordinador)
- **U1 = A.** R2 se aplica a toda georreferencia solo cuando el paquete declara `marcos`. T8 queda cumplido con esta decisión registrada.
- **U2 = A.** Una georreferencia que no dice su marco, en un paquete con `marcos[]`, se trata como `PENDIENTE_DECLARAR` y avisa. **Cambia lo aprobado en E24a §4.1** (usar el primero de `marcos[]`).
- **T9.** Autorizada solo la tabla T9 de la Parte D.

## 2. Qué se hizo
- T8 y T2/T7: FIXTURE validado coherente con FX-MARCO-6 (diff aprobado en `contracts/fixtures/visor_fx/georef_fx_validada.json`, único cambio en `contracts/`), tabla de permisos generada y vínculo con paridad al kernel.
- T1: `armar_fx(variante=…)`, siete variantes de datos y R2 sobre las georreferencias de paquetes con marcos.
- T3 a T6: segmento «Marco» y selector, insignia y popover en los seis estados, coordenadas según permiso (barra, copia, medición, corte, propiedades, coloreo, boceto) y guardia de marcos en C1. No se creó ningún comando de exportación a SIG.
- T9: los cambios de la tabla.
- T10: `e2e/capturas-marcos.spec.ts`, 27 capturas en `web-viewer/capturas/marcos/` (sin versionar). **Pendiente la revisión de Opus.**

Precisiones de diseño fijadas por Opus: un marco sin vínculo con el del modelo aparece deshabilitado en el selector; donde E24a escribe «—» se usa «sin dato»; el selector reutiliza `abrirMenu` (`role=menu`) en vez de un listbox.

Ajuste propio: el popover limita su alto al espacio sobre la insignia (a 640×400 con raíz de 24 px el título quedaba fuera de la ventana).

## 3. Coordenadas, unidades y precisión
- ADR 0004 sin cambio: float64 en CPU; no se toca GPU ni RTC; `geo-core`, `reglas.py` y esquemas sin cambios. El cliente no transforma CRS; el vínculo es la similitud del ADR 0032.
- Efecto visible: los datos por defecto (marco FX-MARCO-1) pasan de E/N/EL a x/y/z locales en metros (D-G4).
- Lo interno (mediciones, boceto y vistas guardadas, ganchos `__jej`) sigue en el marco del modelo. Distancia 3D, horizontal y pendiente salen siempre de él.
- Paridad con el kernel ≤ 1e-9 m (vínculo, también con marco rotado y escalado).

## 4. Verificación y fallas abiertas
| Comando | Resultado | Pruebas | Observación |
|---|---|---|---|
| `pixi run lint` | verde | — | ruff, esquemas, tsc |
| `pixi run test` | verde | pytest 1614 (11 omitidas, 2 fuera de selección); Vitest 719 | línea previa de la rama: 1599 y 697 |
| `pixi run e2e` | verde | 2 (7 omitidas) | |
| `pixi run build-visor` | verde | — | no deja fixtures cambiados |
| `e2e-visor` completa | **roja** | 401 pasan, 27 fallan (428) | corrida antes de U2, T9 y el ajuste del popover |
| Especificaciones de la tabla T9, después de aplicarla | 118 pasan, 3 fallan | | las 3 están fuera de la tabla |
| Especificaciones nuevas (`marcos-estados`, `v2-comparar*`) | verde | 49 | |
| `a11y-v3` con `--timeout=600000` | verde | 5 | con 60 s exceden el tiempo en este equipo |

La suite completa **no** se repitió después de los últimos cambios.

### Fallas fuera de la tabla T9 (no se cambió nada)
**A. Pruebas que esperan E/N/EL con los datos por defecto (hoy locales).** Propuesta: abrir con `&georef=validada`, sin tocar valores esperados.

| Archivo:línea | Antes (esperado) | Después (obtenido) | Cambio propuesto |
|---|---|---|---|
| `corte-panel.spec.ts:67` | `#corte-e_min_m` cumple `/^\d+,\d{3}$/` | `-10,000` | `abrir` de la línea 64 |
| `v2-corte.spec.ts:125` | mensaje contiene `E:` | `x: el mínimo (10)…` | `abrir` de la línea 114 |
| `v2-medicion.spec.ts:76` | textarea igual a `__jej.mediciones().texto` (modelo, E/N/EL) | textarea en x/y/z | `abrir` de la línea 69 |
| `v2-color.spec.ts:16` | «99.05 a 99.25 m n = 3» … «99.85 a 99.95 m n = 2» | «-0.95 a -0.75 m n = 3» … «-0.15 a -0.05 m n = 2» | `abrir` de la línea 13 |

**B. Diseño (vuelve a Opus): la barra de estado ocupa dos líneas a 1280×800.**

| Archivo:línea | Antes | Después |
|---|---|---|
| `shell.spec.ts:23` | alto de `#barra-estado` 28 | 48,375 |
| `ux.spec.ts:64` | alto del lienzo 644 | 623,625 |
| `v2-paneles.spec.ts:9` | lienzo 692×644 | menor alto |
| `v2-presentacion.spec.ts:38` | lienzo igual a la línea base | menor alto |
| `shell.spec.ts:273` (cómoda 1024×768) | área >= 80,0 % | 79,9 % |
| `mensajes.spec.ts:216` | consola sin errores | `ResizeObserver loop completed with undelivered notifications` [S: mismo origen] |

**C. Entorno.** `carga.spec.ts:30` (puerto 5184) y `a11y-v3.spec.ts:20` (tiempo).

## 5. Límites
- Barra de estado más larga: a 1280×800 puede ocupar dos líneas (fallas de §4). Es de diseño.
- Boceto y vistas guardadas se almacenan por línea, sin marco: con marcos distintos entre versiones pueden quedar mal ubicados (ya ocurre con georreferencias distintas).
- Las restricciones E/N/Z del boceto siguen los ejes del marco del modelo; con rotación distinta de 0 no coinciden con x/y locales.
- La C1 con vínculo es un FIXTURE: el GLB de v2 no se regenera en el marco 5 y «Ver B» no colorea.
- E2E corrido en el puerto 5184 con una configuración temporal (no versionada), porque otra sesión ocupaba el 5174. `carga.spec` fija 5174 y por eso falla solo en esa configuración.
- «Sin E ni N» no cubre el portapapeles de la barra en E2E; la coordenada copiada es la misma que se muestra.

## 6. Revisión de diseño (Opus 5.6) y U3

Ejecutor: claude-sonnet-5-6. **Estado: detenido en B2 (su criterio no se cumple); B5 (suite completa) no se corrió.** Esta sección reemplaza lo que §4 decía sobre las fallas A y B.

| Punto | Estado |
|---|---|
| B1 barra en una línea | Aplicado. `e2e/barra-una-linea.spec.ts`: 1 línea y 28 px en datos por defecto y seis estados; con cursor, 1 línea en los siete casos; control negativo |
| B2 `ResizeObserver` | Aplicado (aviso agrupado en un frame, sin recálculo con el mismo tamaño) y **no resuelve**: `mensajes.spec.ts:204` falla 10 de 10 con «ResizeObserver loop completed with undelivered notifications». La causa es otra (NV); no se filtró el mensaje. Vuelve a Opus |
| B3 sufijo en VINCULADO | Aplicado, con Vitest |
| M1 acciones fijas | Aplicado; «Cerrar» visible al abrir en los seis estados |
| M2 comparación | Aplicado; sin prueba específica de que el resultado quede dentro del dock |
| M3 ayuda por modo | Aplicado, con Vitest |
| M5 id sin corte | Aplicado; no comprobado visualmente |
| B4 capturas | `capturas-marcos.spec.ts` actualizado (35 archivos); **no ejecutado** |
| B5 suite completa | **No ejecutada** |

**U3 (autorizado por el usuario en chat, «Autorizar U3», transmitido por el coordinador):** en `corte-panel:64`, `v2-corte:114`, `v2-medicion:69` y `v2-color:13` cambió solo el `abrir` a `linea=FX-L1&v=1&georef=validada`; nuevo `e2e/coordenadas-locales.spec.ts` con cuatro gemelas. Resultado: 27 passed.

**Pruebas de esta ronda:** Vitest 721/721; lint de TypeScript sin errores; E2E relacionados (barra-nivel, barra-estado, legibilidad, estado, shell, ux, v2-paneles, v2-presentacion, marcos-estados, v2-comparar, barra-una-linea) sin fallos; `mensajes -g "volver de raíz 24" --repeat-each=10` 0/10. No se corrieron pytest (sin cambios de servidor) ni build.

**Límite M4:** en local, una terna cuyo primer valor supera 100000 se toma como punto absoluto LOCAL (`sketch/entrada-numerica.ts:50`): pegar E/N/EL deja el punto a cientos de km. Requiere ficha propia.
