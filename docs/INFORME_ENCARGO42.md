# Informe del encargo 42: visor en línea y carpetas

Fecha: 2026-12-28. Modelo ejecutor: `claude-sonnet-5-6`. Rama `encargo-42-visor-en-linea`, creada desde `origin/main` y con `origin/main` (PR 46, encargo 41) integrado por merge. Sin push ni PR.

Ficha versionada: `docs/ux/FICHA_E42_VISOR.md`. Decisiones técnicas: ADR 0048 (propuesto).

## Hecho

| Tarea | Resultado |
|---|---|
| T0 a T2 | Spike de nube Potree 2 sintética, ADR 0048 y contratos `viewer-package-1` y `viewer-ifc-elements-1` con fixtures |
| T3 y T4 | Preparación de paquetes de nube (LAS, LAZ, E57) e IFC (3D Tiles 1.1) en `worker` |
| T8 y T8f | Visor de datos: navegar, medir, cortar, propiedades, estados e indicador de ejes |
| T5 a T7 | App `visor`: carpetas, archivos, versiones, comandos `visor`, pantalla «Archivos 3D» y entrega de datos con permiso |
| Lectura | Se valida estado y `Content-Range` antes de leer el cuerpo y se limitan los bytes |
| C1 a C6 | Correcciones de la revisión de diseño de Opus |
| Seguridad | Denegaciones registradas, producción exige las dos variables de paquetes, retiro concurrente, GLB con un solo bloque JSON y sin `uri` externa, extensiones limitadas y control negativo de la barra |

## Aprobación humana de `contracts/`

El usuario aprobó en el chat los contratos `viewer-package-1` y `viewer-ifc-elements-1` («Sí, aprobar»). Lo transmitió la sesión coordinadora. No se modificaron `geo-core` ni `server/jej_kernel/reglas.py`.

Otras decisiones del usuario usadas: tolerancia IFC de 1 mm y 20° (ADR 0048), descargas de PotreeConverter 2.1.5, `3d-tiles-renderer` 0.5.5, pye57 0.6.0 y pyquaternion 0.9.9, indicador de ejes y permiso `visor.ver` para los roles de `topo.ver` (sin Mandante).

## Efecto en coordenadas, unidades y precisión

- El paquete está en metros locales con `origen_local_m`; la escena usa mm relativos al centro de la caja. No hay georreferencia y la interfaz lo declara.
- La nube se guarda con paso 2^-17 m y la medición parte de los enteros del archivo en float64 (ADR 0048, «Guardado de la nube»).
- Las curvas IFC dependen de la tolerancia de triangulación declarada en el paquete.
- Los marcos existentes del modelo de línea no cambian.

## Pruebas

Corridas locales en Windows, sobre la rama con `origin/main` integrado. No hay CI de esta rama. Las corridas E2E están en `docs/PROTOCOLO_E2E.md`.

| Medida | Resultado |
|---|---|
| `ruff check` y `ruff format --check` | verde |
| `scripts/lint_schemas.py` | 0 hallazgos |
| `pytest -m "not e2e"` | 2564 pasadas, 24 omitidas, 2 deseleccionadas |
| `pytest -m e2e` | 2 pasadas, 10 omitidas |
| `pytest server/tests/topo` (entorno geo) | 404 pasadas, 1 omitida |
| `tsc --noEmit` y `vite build` | verde |
| Vitest | 839 pasadas en 38 archivos |
| Playwright de gestión | 297 de 297 |
| Playwright del visor | 500 de 500 |

## Desviaciones

- Sin entorno `pixi` propio: se usó el del árbol `e32` (Python) y el `geo` del árbol `topo`, sin `pixi run`.
- El E2E de gestión corre con una configuración temporal de Playwright (no versionada) que levanta `scripts/dev_fx.py` sin `pixi`.
- Fuera del listado de la ficha: `prod.py` (variables de paquetes), `web-viewer/src/visor-datos/armazon.ts`, `web-viewer/e2e-gestion/archivos-3d.spec.ts`.
- C4 necesitó además `block-size: auto` en las celdas de la lista angosta: con la altura fija de la tabla los datos se encimaban (visto en la captura).
- Glosario: la regla de E41c C4 (una fila por concepto) obligó a sumar los significados del visor a las filas existentes de Medir, Vista, Vistas, Modelo, Información y Versión.

## Decisión pendiente

- Caché de los datos del visor: hoy `Cache-Control: private, no-cache` (con `ETag`), que puede dejar datos del proyecto en el disco del navegador tras cerrar sesión. Alternativa: `no-store`, a costa de volver a descargar.

## Condiciones previas

- **Antes de permitir carga web:** ejecutar los conversores aislados en un subproceso con límites de tiempo, memoria y tamaño. Hoy solo convierte un operador en el PC de la oficina.
- **Encargo 36, antes de exponer a internet:** nginx con la ubicación `/_paquetes/` declarada `internal`, `nosniff`, sin compresión y conservando el `ETag` de Django; probar que el acceso directo responde 404.

## Límites

- No hecho: T9 (CSP y E2E con ajustes de producción) y configuración de proxy.
- No probado: PostgreSQL (`pg`), CI, `bench`, GPU real, red pública, p340, archivos reales ni tamaños del piloto.
- Cuando falla la carga del manifiesto, la cabecera del visor dice «Archivo» y no el nombre.
- El control de uso externo en GLB revisa `images` y `buffers`.
- No demuestra exactitud absoluta ni georreferencia.
