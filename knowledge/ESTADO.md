# Estado del proyecto (actualizado 2027-01-01, rama `viewer-clave-10`)

`origin/main` en `55b46c6` (merge del PR 55, 2027-01-01) [H: `git log origin/main` local; sin consultar GitHub]. Los demás PR abiertos y la CI de esa punta son NV.

## Línea base vigente
Última CI verde de `main`: run `51598696552` sobre `eb36765` (PR 42, 2026-12-24), 4 jobs verdes; conteos copiados de los logs de esos jobs [H]. **No incluye los PR 43 y 44**: la CI de `2290fa3` y `12c70cb` estaba en curso al escribir esto. Es UNA corrida, no una garantía de estabilidad.

| Job (SO) | Medida | Resultado [H] |
|---|---|---|
| verificar (Windows) | lint (`ruff`, `lint_schemas`) | verde; `lint_schemas`: 0 hallazgos |
| verificar (Windows) | pytest | **2136 pasadas**, 12 omitidas, 2 deseleccionadas (e2e) |
| verificar (Windows) | Vitest | **809 pruebas** en 36 archivos |
| verificar (Windows) | E2E Django | 2 pasadas, 7 omitidas |
| e2e-visor (Windows) | Playwright visor | **461 pasadas** |
| e2e-gestion (Windows) | Playwright gestión | **241 pasadas** |
| linux-pg (Ubuntu) | pytest incl. `pg` | **2138 pasadas**, 10 omitidas, 2 deseleccionadas |
| linux-pg (Ubuntu) | E2E Django · `makemigrations --check` | 2 pasadas, 7 omitidas · «No changes detected» |

- La causa de cada prueba omitida es NV (los logs no traen `-rs`).

## Encargo 67 (notas ancladas en SOFOS Viewer, ADR 0057): rama local, sin push ni PR (2027-01-01)
Rama `encargo-67-notas-viewer`: contrato `viewer-note-1`, notas sobre punto, elemento o medida con permisos por revisor, panel y pines en el visor, y avisos en las páginas de revisión. Correcciones de diseño C1 a C5 y cierre de revisión T1 a T4 aplicados (2027-01-02); falta que el dueño confirme que compartir una nota muestra su historial sin nombres (opción A). PostgreSQL, CI y uso con GlobalId de exportaciones reales son NV. Detalle: `docs/INFORME_ENCARGO67.md`.

## SOFOS Viewer en el servidor (2027-01-01)
- PR 55 (encargo 66) fusionado como `55b46c6`; el trabajo de CI (`conversion-linux`) fue aprobado [informado; no se consultó GitHub].
- Instalación en el servidor hecha el 2027-01-01 con `55b46c6`, publicada solo en la red privada [informado por quien instaló]. Detalle: `docs/INFORME_ENCARGO66.md`.
- La rama `viewer-clave-10` integra la clave de 10, la marca del ingreso y `encargo-66-informe-ensayo` (informe del ensayo, registro de la instalación y corrección de la prueba de la copia nocturna); sin push ni PR.
- Pendiente: actualizar el servidor con esta rama (tras fusionarla; `actualizar`, guía `DESPLIEGUE_VIEWER.md` §13), activar la copia nocturna y probar una conversión real de nube en el servidor (NV).

## Clave de 10 y marca en el ingreso de SOFOS Viewer: rama `viewer-clave-10`, sin push ni PR (2027-01-01)
Mínimo de contraseña del viewer = 10 (plataforma: 15) y marca en las pantallas de entrada y cuenta (ADR 0050, enmienda 2027-01-01). Diseño aprobado por Opus, con su corrección aplicada. Detalle: `docs/INFORME_ENCARGO66.md`.

## Encargo 66 (cargar proyecto): fusionado con el PR 55 (`55b46c6`); estado al 2026-12-31
Rama `encargo-66-cargar-proyecto`, con las ramas `-copia`, `-instalador`, `-potree` y `-juntos` fusionadas.

| Parte | Estado |
|---|---|
| T0, PotreeConverter en Linux | cumplida en WSL2 con `2.1.5+sofos.1`; job de CI aprobado [informado] |
| T1 a T8, proyectos, subida, conversión y cola | hecho y probado en Windows |
| T9, T10, T12, T13, instalación, guías y copia de originales | hecho; instalación ejecutada en el servidor el 2027-01-01; nada en el anfitrión |
| T11, ensayo en Ubuntu desechable | hecho el 2026-12-31 (WSL2), con los límites NV del informe |
| Adenda 2, unidad y centro del proyecto; adenda 3, ver archivos juntos (ADR 0056) | hecho, con las revisiones de Opus aplicadas |

Pendiente (NV): respaldo y restauración en el servidor, revisión de capturas y permiso «proceso por lotes» de la
cuenta de copia.
Detalle: `docs/INFORME_ENCARGO66.md`.
Corrección 2027-01-01: defectos de la prueba de la copia nocturna corregidos (la tarea comprueba la restricción de la clave y se prueba con la propia tarea). La activación real de la copia sigue pendiente (NV).

## Encargos 64 y 65 (templo integrado y correo de la oficina): rama local, sin push ni PR (2026-12-30)
Rama `encargo-64-viewer-emision`: el templo de fondo (E61) y el registro libre (E62) juntos, y el registro pide un correo del dominio de `JEJ_REGISTRO_DOMINIO` (declarado, sin verificar; sin la variable la aplicación no inicia con el registro encendido). Pruebas `pg` y CI no ejecutadas; falta la revisión de Opus de las capturas. Detalle: `docs/INFORME_ENCARGO65.md`. En esa rama está además integrado el encargo 63, con las correcciones de la revisión de diseño; informe del templo en `docs/INFORME_ENCARGO61.md`.

## Encargo 63 (despliegue de SOFOS Viewer): rama local, sin push ni PR (2026-12-30)
Rama `encargo-63-despliegue`: guiones para crear el disco de datos, instalar, publicar, actualizar y quitar el visor, y lista de pasos (`docs/operacion/INSTALAR_VIEWER_PASOS.md`). **Nada ejecutado en el servidor.** Local: 232 pruebas de `tests/docs` con dobles; `ruff`, suites completas y CI no ejecutados. Antes de instalar falta decidir HSTS. Detalle: `docs/INFORME_ENCARGO63.md`.

## Encargo 62 (registro libre en SOFOS Viewer): rama local, sin push ni PR (2026-12-30)
Rama `encargo-62-registro-libre`: con `JEJ_REGISTRO_LIBRE=1` una persona crea su cuenta, que no ve nada hasta que un Administrador la asigna o la rechaza. Local: viewer 149 pasadas; pytest completo, e2e, Vitest, Playwright, `pg` y CI no ejecutados. Falta la revisión de Opus de las capturas. Detalle: `docs/INFORME_ENCARGO62.md`.

## Encargo 60 (seguridad y reparaciones de SOFOS Viewer): rama local, sin push ni PR (2026-12-30)
Rama `encargo-60-seguridad-viewer`: servicio web en solo lectura, clave secreta mínima, comprobación al entregar y suma SHA-256 en el visor, espacio antes de copiar, plazos opcionales, registro de datos pedidos sin abrir, publicación sin depender del worker y tipos del manifiesto generados. En el viewer el segundo factor se puede apagar con `JEJ_SEGUNDO_FACTOR=0` (temporal, así viene el archivo de ejemplo; volver a `1` antes de datos reales o de publicar). Quedan dos pruebas de `e2e-prod` desactualizadas. Sin CI; pruebas `pg`, Linux, systemd y nginx no ejecutadas. Detalle y medidas locales: `docs/INFORME_ENCARGO60.md`.

## Encargo 59 (SOFOS Viewer integrado y correcciones): rama local, sin push ni PR (2026-12-30)
Rama `encargo-59-viewer-integrado`: reúne visor con relieve (51), aplicación independiente (56), comando de preparación (57) y despliegue (58), con las correcciones de la revisión visual y de la revisión independiente. Demostración con datos FIXTURE y recorrido en navegador: `docs/operacion/RECORRIDO_VIEWER.md`. Segunda revisión de Opus aplicada (C1 a C4, I1 a I4). Local: 2902 pytest, 889 Vitest, gestión 311 de 313 (2 por tiempo agotado); Playwright del visor completo incompleto y últimas dos corridas del recorrido fallidas con el equipo cargado (una pasada anterior). Sin CI; pruebas `pg` y guía de instalación no ejecutadas. Pendiente: repetir esas corridas y revisión de Opus de las capturas. Detalle y medidas locales: `docs/INFORME_ENCARGO59.md`.

## Encargo 56 (SOFOS Viewer independiente): implementado en rama local, sin push ni PR (2026-12-30)
Rama `encargo-56-viewer-independiente`: aplicación propia del visor (ADR 0054), emisiones a revisores, ver sin bajar, pantallas propias, respuesta del revisor (migración `visor/0004`) y sus correcciones de diseño. No cubre visor, preparación ni despliegue. Sin CI; `e2e-visor` y pruebas `pg` no ejecutadas. Pendiente: revisión de Opus de las capturas. Detalle y medidas locales: `docs/INFORME_ENCARGO56.md`.

## Encargo 35 (cuentas, membresías e invitaciones): implementado en rama local, sin push ni PR (2026-12-28)
Rama `encargo-35-cuentas` (sobre el 41): tipo de cuenta, clave temporal, segundo factor, revocación, invitaciones de un solo uso, «Personas», comandos `cuenta`, `membresia`, `proyecto` y `linea`, y correcciones de las revisiones de seguridad y de diseño. Local: 2581 pytest (7 fallas previas de `test_hook_reviewer.py`, también en `56246ad`), 813 Vitest, 294 E2E de gestión; pruebas `pg`, `e2e-visor` y CI no ejecutadas. **Condición para publicar (encargo 36):** los registros de acceso no deben guardar la query (código de invitación). Detalle: `docs/INFORME_ENCARGO35.md`.

## Encargo 34 (robustez y verdad documental): implementado en rama local, sin push ni PR (2026-12-24)
Siembras con `SIEMBRA_FX`, entradas hostiles, carreras, ajustes de producción y este documento. Las pruebas `pg` nuevas no se ejecutaron. Detalle y medidas locales: `docs/INFORME_ENCARGO34.md`. Fuera de alcance y pendientes de decisión del usuario: cuentas y membresías, `clasificacion_max`, operación (respaldo y despliegue) y la corrección de `CLAUDE.md` sobre el siguiente ADR libre (0055, según `docs/adr/README.md`).

## Encargo 41 (auditoría, E41, E41b y E41c): implementado en rama local, sin push ni PR (2026-12-28)
Registro de seguridad, `no-store`, páginas 400 y 500, textos acotados, consultas, CI, `DESIGN.md`, correcciones visuales V-01 a V-19 y ficha E41c (C1 a C7, R1 y R2). Pruebas `pg`, `e2e-visor` y CI no ejecutadas. Detalle y medidas: `docs/INFORME_ENCARGO41.md`.

## Encargo 42 (visor en línea y carpetas): implementado en rama local, sin push ni PR (2026-12-28)
Rama `encargo-42-visor-en-linea`, con el PR 46 (encargo 41) integrado. Paquetes de nube e IFC, visor de datos, pantalla «Archivos 3D» y entrega con permiso. El usuario aprobó en el chat los contratos `viewer-package-1` y `viewer-ifc-elements-1` («Sí, aprobar», transmitido por la sesión coordinadora). Detalle, medidas y límites: `docs/INFORME_ENCARGO42.md`; ficha: `docs/ux/FICHA_E42_VISOR.md`; ADR 0048 (aceptado el 2026-12-29).
- Decisión pendiente: caché de los datos del visor (`private, no-cache` hoy, o `no-store`).
- Condición previa a la carga web: límites de tiempo, memoria y tamaño para los conversores.
- Condición del encargo 36: proxy con `/_paquetes/` `internal`, `nosniff`, sin compresión y conservando el `ETag`.
- No hecho: T9 (CSP y E2E con ajustes de producción). No probado: `pg`, CI, GPU real, archivos reales.

## Encargos 23, 24, 27, 28 y 30 a 33: fusionados en `main`
| Encargo | PR | Informe | Pendiente declarado al cerrar |
|---|---|---|---|
| 33 vista del Mandante | 44 | `docs/INFORME_ENCARGO33.md` | Revisión de capturas por Opus; cada servidor necesita `JEJ_CLAVE_SEUDONIMO` |
| API sin documentación publicada | 43 | `docs/INFORME_API404.md` (404 a no miembro, PR 40) | |
| 32 declarar avance en pantalla | 42 | `docs/INFORME_ENCARGO32.md` | Revisión de diseño de Opus y puntos abiertos del informe |
| 30 pantallas de Seguimiento | 41 | `docs/INFORME_ENCARGO30.md` | Puntos abiertos del §6 |
| 31 ingreso, Inicio y Resumen | 39 | `docs/INFORME_ENCARGO31.md` | Segunda mirada de Opus; sombra de los paneles nuevos |
| 28 sistema visual D | 38 | `docs/INFORME_ENCARGO28.md` | Tablas cortadas a 1024 y 360; contraste del ejemplo de «Comando» |
| 27 estados tintados | 37 | `docs/INFORME_ENCARGO27.md` | Revisión de capturas por Opus |
| 24 marcos en el visor | 36 | `docs/INFORME_ENCARGO24.md` | La copia entrega `100.000`, que la línea de comandos rechaza |
| 23 patrones ECMA | 34 | `docs/INFORME_ENCARGO23.md` | |

## Histórico: confirmado [H] por encargo
Las líneas base y los «sin push ni PR» de cada entrada eran ciertos al cerrar ese encargo; la vigente es la sección «Línea base vigente».
- Encargo 1 (contratos, kernel, Django) cerrado: `docs/INFORME_ENCARGO1.md`. Encargo 2 (visor mínimo reconstruido) cerrado en la rama `encargo-2-visor-min`: `docs/INFORME_ENCARGO2.md`. Encargo 3 (tokens de diseño, tema claro/oscuro, marca, fuentes y a11y del visor) fusionado en `encargo-2-visor-min` mediante el PR #2: `docs/INFORME_ENCARGO3.md`, ADR 0024 (aceptado 2026-12-15). `main` contiene los encargos 1 a 4 (PR #3 fusionado el 2026-12-10).
- Encargo 4 (higiene: CI con e2e/build-visor/e2e-visor, README, vitest 5.1.2 con 0 vulnerabilidades, h1 y landmarks, axe sin violaciones, tareas `cov-py`/`cov-ts`): `docs/INFORME_ENCARGO4.md`. El job `e2e-visor` de CI pasa (arreglo: depende de `npm-ci`) y ya no tiene `continue-on-error`.
- Spike S1b cerrado: `docs/INFORME_SPIKE_S1B.md`. PostgreSQL con pool cumple p95 ≤ 200 ms hasta 5 M filas; SQLite IMMEDIATE hasta 1 M. Defecto abierto: `publicar` con dos ChangeSets sobre la misma base da `IntegrityError` en vez de `BaseDesactualizada` en PostgreSQL (va al encargo de correcciones).
- Encargo «Visor v2» cerrado (rama `encargo-9-visor-v2`, fusionado: PR 11): pestañas ARIA, árbol de estructura, coloreo por atributo, caja de sección, mediciones múltiples, comparación C1 con color+símbolo+texto, vistas del usuario, línea de versiones y modo presentación: `docs/INFORME_ENCARGO6.md`; funciones registradas en `docs/visor/CONTRATO_FUNCIONAL.md` (máximo `VERIFICADA_AUTO`). Nueva línea base: 168 pytest, **409 Vitest**, 2 E2E de Django y **111 E2E de Playwright**.
- El visor original NO es recuperable; el actual es una reconstrucción por contrato (ADR 0023, `docs/visor/CONTRATO_FUNCIONAL.md`).
- Línea base de verificación al cerrar el encargo 3: lint verde; 163 pruebas Python (pytest sin e2e), **151 Vitest**, 2 E2E de Django y **46 E2E de Playwright**. (Encargo 2: 85 Vitest y 29 E2E.)
- Encargo «Visor v3» (look & feel de ingeniería; rama `encargo-10-visor-v3`, fusionado en `main`: PR 12): cinta por pestañas, docks con «Mover a», rejilla de propiedades, tabla de datos, barra de estado por segmentos, tooltips propios, formato es-CL, densidad compacta/cómoda, paleta categórica derivada de Okabe-Ito con patrón en la leyenda, glosario y atajos generados: `docs/INFORME_ENCARGO7.md`, ADR 0027 (aceptado 2026-12-15), `docs/ux/VISOR_V3.md`. Nueva línea base del visor: **693 Vitest**, **388 E2E de Playwright** (revisión 7g; 7f: 381, 7e: 353), 341 pytest (1 omitido); cabecera del dock inferior con degradación definida (ícono, pestañas al «⋯», Comando >= 4 rem; informe 7, «Revisión 7f»); 7g: tarjeta de error de carga sin corte a raíz 24 (`safe center` + overflow; detalle y botones por scroll interno, informe 7 «Revisión 7g»); lienzo 692×644 a 1280×800 (modo lienzo con banda de cinta plegada >= 80,0 % en 6 combinaciones); `npm audit` 0. Revisado por Opus el 2026-12-14 (7g): **visor v3 cerrado a falta de fusión** y del E2E independiente del coordinador; D-6 con botones bajo el pliegue a 640×400 raíz 24 aceptado; degradación P2 del error de carga y pendientes en informe 7, «Cierre v3». No se afirma «sin regresiones» ni accesibilidad completa.
- Encargo H1 (motor hidráulico 1D de agua, rama `encargo-8-hid-agua`, fusionado: PR 10): `server/jej_hidraulica` (Python puro) con línea individual y red ramificada o mallada (GGA, Darcy-Weisbach con Colebrook-White), 6 contratos nuevos (`hid-common`, `fluid`, `material`, `component-catalog`, `hydraulic-case`, `hydraulic-result`; 20 esquemas en total), CLI `python -m jej_hidraulica`, sufijos SI en `lint_schemas`: `docs/INFORME_ENCARGO5.md`. **H1 cerrado.** Validado solo contra los oráculos listados (fluids, Hagen-Poiseuille, Hardy Cross propio, EPANET opcional); sin calibración; C-15 abierta. El hallazgo de la discontinuidad de f en el límite laminar se atendió en H1b (siguiente punto).
- Encargo H1b (continuidad de la fricción en la banda de transición, misma rama, fusionado: PR 10): `parametros.friccion_transicion` (`COLEBROOK_SIN_INTERPOLAR` | `HERMITE_CUBICA_RE`, con fuente; si falta, NO_EVALUADO), cúbica de Hermite en Re entre 64/Re y Colebrook, diagnóstico `NO_CONVERGIDO_CERCA_LIMITE_REGIMEN`, ADR 0026 (aceptado 2026-12-15): `docs/INFORME_H1B.md`. Con Hermite convergen las 6 combinaciones medidas (3 semillas × 2 rangos de demanda, 1000 tubos, tolerancia 1e-10); el método antiguo sigue NO_CONVERGIDO con demanda baja. No se afirma convergencia general ni igualdad con EPANET; oráculo WNTR escrito y no ejecutado.
- Ficha G1 (georreferencia por levantamiento, rama `encargo-11-mvp-base`, PR 13 abierto): ADR 0032 (PROPUESTO), contratos `survey-frame-1` y `frame-link-1`, cambios aditivos en cinco contratos, `georref_estado`, `vinculo`, `jej_topo.ingreso`, guardia de marcos en C1, marcos y vínculos en el paquete y recorte de coordenadas al mandante: `docs/INFORME_ENCARGO8_MVP_BASE.md` (cuarta parte). Falta el visor (T10, tras fusionar v3) y el asistente web (T11, con wireframe de Opus). Seguridad y ficha 11b: tercera parte del mismo informe.
- Ficha de rescate de Aero* (T1 a T7, misma rama, PR 13 abierto): ADR 0033 (PROPUESTO) y lector de georreferencia IFC como SUGERENCIA (`jej_topo/ifc_georef.py`, `worker/jej_worker/ifc_cabecera.py`, `ingreso.sugerir_declaracion_ifc`); nunca produce estado de georreferencia. Dirección aprobada y NO implementada: ODA (C-17 vigente: pedir DXF), IA (C-14 vigente: apagada), enlaces públicos acotados, cadena de hashes de auditoría, respaldo de p340. Informe: quinta parte de `docs/INFORME_ENCARGO8_MVP_BASE.md`.
- Línea base de verificación tras H1b: lint verde; **336 pruebas Python** (pytest sin e2e, +1 omitida: oráculo WNTR/EPANET opcional), **151 Vitest**, 2 E2E de Django; Playwright (46) no re-ejecutado. Antes de H1b: 290 / 151.
- Línea base de verificación tras H1: lint verde; **290 pruebas Python** (pytest sin e2e, +1 omitida: oráculo EPANET opcional), **151 Vitest**, 2 E2E de Django y 46 E2E de Playwright (no re-ejecutados; el encargo no toca el visor). Antes de H1: 163 / 151 / 2 / 46.
- Encargo «MVP-1», primera parte (rama `encargo-11-mvp-base`, PR 13 fusionado en main): ADR 0028 y 0010 (PROPUESTOS) y `docs/PROCEDENCIA.md`; contrato `project-package/1` (aprobado por el usuario, D6; 21 esquemas); `server/jej_paquete` (`python -m jej_paquete armar --fx` / `validar`, Python puro, `gen_visor_fx` ahora reutiliza su lógica con salida idéntica) y `server/jej_topo` (cabeceras LAS/LAZ/COPC y GeoTIFF portadas de AeroConvert; el CRS declarado queda `POR_VERIFICAR`, nunca validado): `docs/INFORME_ENCARGO8_MVP_BASE.md`. Línea base tras este encargo: lint verde; **408 pruebas Python** (+2 omitidas: WNTR y `pdal info`), **409 Vitest**, 2 E2E de Django; **111 Playwright** (con el puerto 5174 libre). Antes: 341 / 409 / 2. Nada se ejecutó en p340; T2 y T5 a T7 de la ficha quedan pendientes.
- Encargo «MVP-1», segunda parte (rama `encargo-11-mvp-base`, PR 13 fusionado en main): servidor S0 (matriz de roles única, bloqueo de login, `server/registro/`, PostgreSQL+pool, ADR 0002 aceptado) y seguimiento C4D Bloque A (contratos `issue/1`, `progress-cut/1`, kernel de incidencias, bandeja y avance C3, app `server/seguimiento/`, API `/api/v1/`, ADR 0029 PROPUESTO). Línea base: lint verde; **661 pruebas Python** (+2 omitidas), **409 Vitest**, 2 E2E de Django (antes 408 / 409 / 2). Sin UI (Bloque B pendiente tras el visor v3). Detalle: `docs/INFORME_ENCARGO8_MVP_BASE.md` (segunda parte).
- Encargo G-V1 (capa visual de gestión y pantalla piloto «Detalle del levantamiento», rama `encargo-13-gestion-visual`, PR 17 fusionado en main): ADR 0035 (PROPUESTO), `server/core/static/ui/gestion.css` y parciales, formato es-CL en Python y D-NUM (E/N/EL sin separador de miles); T9 y T10 aplicaron las dos revisiones visuales de Opus (la segunda sin P0/P1). Tras T10: lint verde, 1232 pruebas Python, 693 Vitest, 56 E2E de gestión (dos corridas seguidas verdes); no se afirma WCAG, alto contraste real ni «sin regresiones»: `docs/INFORME_ENCARGO13.md`.
- Encargo 20 (descargas GNSS; rama `encargo-20-gnss-descargas`, PR 26 fusionado en `main`, `806910a`): ADR 0044 (PROPUESTO) y bloque aditivo `descargas` en `worker/jej_worker/aerogeo_ingerir.py`, que valida cada registro como PROCEDENCIA (URL pública sin credenciales, SHA, cadena) y lo copia al candidato; el estado sigue `PENDIENTE_DECLARAR`. Límite: la procedencia vive solo en el candidato, sin persistencia, y valida forma, no autenticidad; descargas reales contra proveedores no probadas: `docs/INFORME_ENCARGO20.md`. Documento de rescate del proceso: `docs/topo/PROCESO_GNSS_AEROGEO.md` (PR 25).
- Encargo 21 (vuelo AeroGeo como candidato, fase 1 de servidor; fusionado en el PR 33, `c9ce80b`): ADR 0045 (PROPUESTO), contrato nuevo `aerogeo-flight-1` (29 esquemas; aprobado por el usuario, D-A1), `worker/jej_worker/aerogeo_vuelo.py` (ingesta de `fotos.csv` y manifiesto `vuelo-ppk` por SHA-256, todo o nada, lectura por nombre de columna, reutiliza `aerogeo_ingerir`), `server/jej_topo/vuelo_marco.py` (compatibilidad por igualdad declarada de EPSG), fixtures sintéticos 9900xx y `docs/topo/VUELO_AEROGEO_COLUMNAS.md`. Calidad por patrón (D-A5) con `calidad_listada`. Encargo 22, Parte A (D-E1, D-E2, 2026-12-21; dentro del PR 33): patrones del contrato endurecidos contra `\n` final y caracteres de control, y código `texto-con-control` en el worker; el mismo hueco en los patrones de `common-1` y demás contratos lo cierra el Encargo 23 en el validador (D-E4). Sin modelo Django, sin visor, sin datos reales. Informe: `docs/INFORME_ENCARGO21.md`. Verificado en local el 2026-12-21: 1476 pytest pasan / 11 omitidas, 693 Vitest, 2 e2e Django, 389 e2e-visor; no es una medida de CI. Ningún vuelo real se ingirió (NV).
- Decisiones del usuario del 2026-12-22 («Aprobar todo», reenviadas por la sesión principal; registradas en el Encargo 23, R0): ADR 0045 **aceptado** (D-E5; decidido, no implementado); Encargo 23 lanzado con la opción K (D-E4, D-F1; D-F2 mantener `/1`; D-F3 dejar el `(?!\n)` de `aerogeo-flight-1`); E24a aprobada (D-G1 a D-G5). El diff de T8 de E24b (`georef_fx_validada.json`) sigue exigiendo aprobación humana del diff concreto antes del commit. Fichas en `docs/ux/FICHA_E23_PATRONES_ECMA.md` y `docs/ux/FICHA_E24_VISOR_MARCOS.md`. Rama local `encargo-23-patrones-ecma` desde `origin/main` (`c9ce80b`, PR 33 fusionado), sin push ni PR. Encargo 23 hecho en esa rama (opción K): `contratos.py` valida `pattern` con `$` de ancla como `\Z` (ECMA-262), 105 pruebas nuevas, enmienda en ADR 0005, informe `docs/INFORME_ENCARGO23.md`. Verificado en local: 1597 pytest / 693 Vitest; no es una medida de CI.
- Encargo 24b (marcos de levantamiento en el visor): PR 36 fusionado en `main` (`97f9427`) el 2026-12-22. Según `b59cc7e`, `e2e-visor` completa pasó 459 de 459 sobre `4591c26` con el equipo libre (local, no es medida de CI). Detalle en `docs/INFORME_ENCARGO24.md` de `main`.
- Encargo 27 (estados tintados, «sin dato» neutro y cifras en Control; **fusionado en `main` con el PR 37, `949e07e`**; rama `encargo-27-estados-gestion`, desde `c9ce80b` con `origin/main` `6551f80` integrado): formas propias de estado, fondos por nivel, nivel `sin-dato` y tarjetas planas de cifras antes de la tabla del control; enmienda del ADR 0035. Sin `contracts/`, kernel ni visor. Medido en local el 2026-12-23 (`8e6a2da`): lint verde, 1628 pytest / 11 omitidas, 693 Vitest, 2 e2e Django, e2e-gestion 67/67 y e2e-visor 389/389. Antes hubo corridas rojas de e2e-visor: `a11y-v3` T14 queda con poco margen respecto de 60 s en este equipo (diagnóstico: entorno [E], no la rama; propuesta de ajuste pendiente de autorización). Falta la revisión de capturas por Opus. No es medida de CI. Informe: `docs/INFORME_ENCARGO27.md`.
- Encargo 28 (sistema visual D, corte 1; rama local `encargo-28-local`, **sin push ni PR**): implementado en rama local. El usuario eligió el 2026-12-23 la **variante A «chasis tinta»** para gestión (ADR 0046, enmienda); **la aprobación de las capturas finales sigue pendiente**. El visor sigue en D2 (IBM Plex y paleta D2). Sin `contracts/`, kernel ni `geo-core`. Verificado en local el 2026-12-23 (`7203307`): lint verde, 1715 pytest / 11 omitidas, 809 Vitest, 2 e2e Django, e2e-gestion 132/132 y e2e-visor 461/461; no es medida de CI. Abierto: tablas cortadas sin indicio a 1024 y 360 (otro corte) y contraste del texto de ejemplo de «Comando» habilitado. Informe: `docs/INFORME_ENCARGO28.md`.
- Skills de proceso (PR 27 fusionado): `avanzar-por-bloques` y `continuidad-de-proceso` (esta mantiene `knowledge/CONTINUIDAD.md`). Son guía de trabajo del agente, no cambian el producto ni la línea base.
- Marcos y SHA canónico: ADR 0004 y 0005 (`jej.canonico/2`). QA: `jej.reglas/2` (`publicable = falla == 0 y no_evaluado == 0`).

## Propuesto (no decidido)
- ADR propuestos vigentes: 0044 (conexión a proveedores GNSS; sigue «propuesto (2026-12-15; decide el usuario)» en `docs/adr/README.md`). El 2026-12-15 el usuario aceptó en bloque los 18 que estaban propuestos (0006, 0010, 0024 a 0036, 0040, 0042, 0043; ficha O-5; `docs/INFORME_ENCARGO19.md`). «Aceptado» es decidido, no implementado: ver «Estado de implementación» en cada ADR (0034, 0036) y las notas de pendiente (C-15 abierta en datos en 0032; tensión API 403 / HTML 404 del Mandante miembro en 0043). Índice en `docs/adr/README.md`.
- (Resuelto) ADR 0002 (Django ASGI + htmx + ninja + django-tasks-db, PostgreSQL con pool): **aceptado por el usuario el 2026-12-10** tras el spike S1b (`docs/adr/0002-pila-servidor.md`, `docs/INFORME_SPIKE_S1B.md`).

- ADR 0024 (tokens y marca del visor; Svelte 5 no se adopta hasta el spike S4).
- ADR 0025 (motores hidráulicos: `server/jej_hidraulica` en Python puro, resultados derivados del trazado, catálogos con procedencia, OpenFOAM como proceso separado). Hoja de ruta: H1 1D agua → H2 bombas/NPSH → H4 reología → H10 informe → H3 integración (tras S1b y revisión integral) → H5 pulpas → H6 transitorio → H7/H8 CFD → H9 optimización. Arquitectura y contratos de H1 aprobados por el usuario; H1 implementado (ver arriba), el ADR 0025 fue aceptado el 2026-12-15 (decidido, no implementado más allá de H1/H1b).

## Decisiones por delegación (2026-12-10: «seguir con lo recomendado»)
El usuario delegó estas decisiones en la recomendación del asistente; quedan registradas como adoptadas y reversibles:
- **Tolerancia FIXTURE de la comparación C1** (`c1_tol_pos_mm` del visor v2): se acepta mientras esté marcada FIXTURE con fuente «FIXTURE»; se reemplaza por un valor con fuente real cuando exista. No es un valor de ingeniería.
- **Licencias:** betaSigmaSlurryFoam NO se usa (sin licencia declarada) hasta tener permiso escrito del autor; MFiX se verifica (nombre y términos de la licencia) dentro del spike H7, antes de usarlo; ninguno se versiona en el repo.
- **Variante de OpenFOAM para el spike H7:** openfoam.org v14 en WSL2 (GPLv3, proceso separado). Se reevalúa la variante ESI solo si se consigue licencia para betaSigmaSlurryFoam (que apunta a ESI).
- **`PARTIR_TRAMO`:** se recomienda aprobarlo como operación de `changeset/1`, pero no se toca el contrato todavía: Opus redacta su ficha después de la revisión integral (ola A) y el usuario aprueba el cambio concreto.

## Decisiones del usuario sobre AeroBim y despliegue (2026-12-10)
- D2: permiso concedido para reutilizar código de los repos Aero* (MIT a nombre del usuario) cuando se necesite, con nota de procedencia.
- D3: pruebas primero en local con datos sintéticos; solo al final se mueve al servidor.
- D6: aprobado el contrato `project-package/1` (se crea en el encargo del MVP).
- D1: el servidor es la VM p340 donde corre AeroBim hoy; al terminar todo, AeroBim se retira de ahí y esta app queda en línea desde ese equipo. El retiro es destructivo: requiere respaldo, ventana, plan de reversa y confirmación explícita del usuario en ese momento. Ficha revisada de Opus pendiente.
(Rescatado el 2026-12-14 desde un cambio sin commit en la raíz; no estaba en `main`. Las etiquetas D1/D2/D3/D6 son las de esa fecha y no coinciden con las D1–D9 aprobadas el 2026-12-14.)

## Pendiente del usuario
- Validar la tolerancia FIXTURE `c1_tol_pos_mm` = 10 mm de la comparación C1 del visor v2 (`scripts/datos_fx/c1_tolerancia_fx.json`); la revisión de diseño del visor v2 por Opus sigue pendiente (se hará sobre v3).
- Revisión independiente de encargo-11-mvp-base (H7/H8, comentarios en código; valores sin cambiar): `CRONOGRAMA_MAX_VINCULOS` (200000), `DATA_UPLOAD_MAX_MEMORY_SIZE` (4 MiB) y `JEJ_REGISTRO_TAMANO_MAX_BYTES` (200 MiB, fuente AeroBim) son política operativa, decisión pendiente (FIXTURE) del usuario. `ESCALA_MIN/MAX` (0,9 a 1,1; fuente `georeference/1`), degeneración y `tol_abs_mm` de `vinculo.py` son umbrales numéricos, no de ingeniería.
- Revisión independiente (H1): el Mandante NO ve coordenadas del ancla hasta que el estado de georreferencia se derive de un marco persistido (`seguimiento.estado_georreferencia_verificado`, hoy None; depende de Topografía, `encargo-12-topo-ui`).
- Revisión independiente (H2): `contracts/fixtures/visor_fx/georef_fx_validada.json` (VALIDADO con epsg null) queda como excepción explícita a R2, fijada por prueba; se corrige con el visor (T10 de la ficha G1).
- C-15: **modelo por levantamiento definido (ADR 0032); datos por levantamiento pendientes.** Falta, por levantamiento real (incl. L1–L4): caso A/B/C, EPSG horizontal, datum vertical o geoide, documento que lo respalda y tolerancias de residuo con fuente. (Texto previo: EPSG, datum vertical y si los orígenes de L1–L4 son UTM de cuadrícula o plano topográfico local. **No se puede decidir por recomendación** (es un dato del levantamiento): hasta tenerlo, la georreferencia sigue «NO validada» en el visor y los resultados lo declaran en `que_no_demuestra`.)
- `PARTIR_TRAMO`: aprobación del cambio concreto de contrato (ver «Decisiones por delegación»); política de roles más allá de «revisor ≠ autor».
- (Resuelto 2026-12-10) ADR 0002 aceptado con PostgreSQL y pool.
- Revisión de diseño y desempeño (UX, rendimiento del visor y de los motores) cuando el producto esté más maduro, con carácter técnico y riguroso; el usuario pidió no hacerla todavía.
- Motor hidráulico: datos reales para calibrar (reometría, granulometría, curvas de bomba, presiones de planta); permiso del autor de betaSigmaSlurryFoam si se quiere usar.
- Parámetros reales de L2 con su fuente; insumos OpenPlant/DWG de L1–L4 (D2). **No se inventan:** todo valor de ingeniería sigue siendo FIXTURE marcado hasta que el usuario entregue la fuente.
- (Resuelto 2026-12-10) El «plan v2» se versionó con datos ficticios en `knowledge/archivo/PLAN_V2_2026-12-09.md`; las cifras de proyecto reales no están en el repo.

## No implementado
Ver «Límites y pendiente» en `docs/INFORME_ENCARGO2.md`, «Límites» en `docs/INFORME_ENCARGO3.md` y «Límites conocidos» en `docs/INFORME_ENCARGO1.md`. Pendiente de UX (ESPEC v01 P0/P1): plantillas Django, formato es-CL, atajos con foco en el lienzo, selector de color del lienzo, revisión manual con lectores de pantalla.

- 2026-12-14: el usuario aprobó los esquemas `progress-cut-1`, `project-parameters-1` y `schedule-csv-1` (este último con cambio rompiente en `consulta_elementos`); ver `docs/INFORME_ENCARGO8_MVP_BASE.md`, sección «Aprobación humana de contratos».
