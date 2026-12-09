# Informe del encargo 1 — «Fundaciones locales y contrato de diseño»

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`) · Fecha: 2026-12-09 · Ficha: Opus 5.5 (plan v2 §13)
Repositorio: `D:\I+D\APP-INTERNA` (rama `main`, commits T1 → T15).

## Resultado
Verde en este PC: `pixi run lint` · `pixi run test` (103 Python + 24 TypeScript) · `pixi run e2e` (2) · `pixi run bench`.
Tiempos: `pixi install` 26 s; lint + test + e2e en 18 s. `pixi run dev` levanta Django ASGI + worker y `/health/` responde `{"ok": true}`.
**No se ha probado en un Windows limpio ni en el servidor.**

## Entregado
- `contracts/schemas/`: 11 esquemas (common, georeference, route-model, project-parameters, changeset, model-manifest, exchange, layer-map, drawing-view, comparison, schedule-csv) + lint de unidades (`scripts/lint_schemas.py`, con controles negativos).
- `contracts/fixtures/`: línea sintética FX-L1 (12 nodos, 1 válvula, 2 soportes), parámetros/georref FIXTURE, negativos por regla, v2 y C1 esperado, vistas y textos esperados del plano, cronograma CSV, golden de geo-core.
- `server/jej_kernel/` (Python puro): `geo`, `contratos`, `ruta`, `reglas` (R-PEND, R-COTA, R-VANO, R-CONT), `canonico`, `changeset`, `comparar` (C1), `dxf_e2`, `intercambio`, `plano_rapido`.
- `web-viewer/src/`: `geo-core/geo.ts`, `geo-core/canonico.ts` (mismo SHA que Python), `qa-rapida/pendiente.ts` (mismos veredictos que Python).
- Django: `accounts` (User, Membership), `core` (AuditEvent y SourceFile inmutables), `projects`, `design` (Line, ChangeSet, DesignVersion, ToolElementRef + servicios), `jej_worker.tasks.qa_changeset`; migraciones versionadas (`makemigrations --check` limpio).
- `bench/`: línea base. `docs/adr/`: 0002 (propuesto), 0004, 0005, 0012, 0016, 0017, 0018. `docs/INFORME_GATE_S0_S2.md`, `docs/ux/ESPEC_UX_UI_v01.md`.

## Línea base del bench (`bench/resultados/2026-12-09_d1fd388.json`; 5 repeticiones, sin umbrales)
| Caso | Mediana |
|---|---|
| geo_lote_1M (1 M puntos escena→proyectado, numpy) | 32,4 ms |
| qa_fx_x1000 (QA de las 4 reglas × 1000, ahora incluye el SHA del modelo) | 827 ms (antes 96,5 ms) |
| c1_sintetico_20k (10 000 nodos, 22 499 elementos, 1 % movido 50 mm; calcula 2 SHA) | 879 ms (antes 432,7 ms) |
| plano_planta_fx (planta DXF) | 10,3 ms |
El SHA canónico/2 (Python puro, formato entero por número) cuesta ~0,7 ms por modelo de 12 nodos: es un candidato natural de optimización medida (kernel o cache), no un problema de corrección.
Equipo: PC de desarrollo, 20 CPU lógicos, Python 3.12.16, numpy 2.4.6. Datos sintéticos.

## Desviaciones y decisiones tomadas (revisar con Opus)
1. **Ficha T13 inconsistente — RESUELTA por Opus (ver «Correcciones»).** Las operaciones de v2 dejaban el vano N01→SP2 en 70,003 m > 45 m (FIXTURE). Ahora SP3 va en S04/5,0 (vanos 35,00/35,00/40,00 m, QA 44/0/0); la variante antigua queda como control negativo que el E2E rechaza.
2. **S1 no quedó en verde** (p95 de lectura 570–700 ms con BD de 456 MB / 17 M filas; con BD limpia p95 57 ms). Según ficha §9.12 había que detener T11; T11–T12 se habían iniciado antes del resultado. Entregan modelos y servicios independientes del motor de BD. Detalle y recomendación (spike S1b) en `docs/INFORME_GATE_S0_S2.md`; ADR 0002 queda «propuesto».
3. **Forma canónica:** reemplazada por `jej.canonico/2` (ver «Correcciones»).
4. **R-CONT:** reemplazada por `jej.reglas/2` (ver «Correcciones»).
5. **Publicar:** el autor puede publicar su ChangeSet aprobado solo si conserva membresía con rol de diseño (política de Opus, `PERMISOS` como datos).
6. Lint de unidades: `base_version` agregado a la lista blanca. Ruff: se ignora E501 (tablas y fixtures).
7. pytest usa `--ds=config.settings.test` en `addopts` porque `pixi` fija `DJANGO_SETTINGS_MODULE=config.settings.local` en el entorno.
8. `ezdxf` resuelve a 1.4.2 en el entorno raíz (la ficha pedía 1.4.*).
9. El esquema `exchange/1` usa copias locales `componente_ex`/`soporte_ex` (corrección indicada en la ficha).

## Correcciones tras la revisión de Opus (T1–T4, 2026-12-09)
Opus 5.5 revisó el código y encontró dos defectos reales que este informe no había detectado; se corrigieron:
- **T1 `jej.canonico/2`:** el SHA canónico difería entre Python y TS en empates de redondeo (`round` vs `toFixed`) y en formato con exponente. Ahora el redondeo es escalado con medio-par explícito, la salida usa aritmética entera (sin exponentes ni ceros finales), se rechazan NaN/Inf y existen 14 casos de referencia compartidos (`contracts/fixtures/geo/canonico_casos.json`) verificados en ambos lenguajes. `sha_v1.txt` no cambió; se agregó `sha_v2.txt`. `canonico_version` se guarda en ChangeSet y DesignVersion.
- **T2 `jej.reglas/2`:** un trazado sin TIE_OUT (o con dos) devolvía `falla 0` y `publicable True`. Ahora R-CONT marca los nodos TIE_* (o solo los tramos fuera del camino y el último nodo alcanzado si el camino se corta), y **`publicable = falla == 0 y no_evaluado == 0`** (un NO_EVALUADO también bloquea). El informe de QA incluye `route_sha256` (cambio de contrato en `changeset-1`).
- **T3 fixture v2:** SP3 en S04/5,0; QA 44/0/0 con los parámetros de v1; SHA `c620591…`; el E2E ya no inventa parámetros y ejercita el rechazo (`rechazar`).
- **T4 servicios:** transiciones con `UPDATE` condicional (pk + versión + estado, exige 1 fila); `enviar_a_revision` refresca; `cid` por contador de línea bajo bloqueo; roles y línea de OPM validados al crear; la base debe ser de la misma línea; la QA se ata al modelo (`route_sha256`) y a los parámetros vigentes y se revalida al publicar (`QaObsoleta`); `on_commit` para encolar; ChangeSet fuera de BORRADOR y DesignVersion publicada son inmutables; DXF con límites de tamaño (50 MB) y de entidades (500 000).
Resultado: lint verde, **145 pruebas Python + 27 TS + 2 E2E**.
**Pendiente de aprobación humana:** `PARTIR_TRAMO` (T5, cambia el contrato `changeset/1`), PostgreSQL/S1b y el encargo 2.

## Límites conocidos (no implementado / no verificado)
- **Código del visor y del pipeline (`build_n.py`, `geo_final.json`, `l2_qa.py`) no está disponible:** no hay prueba de equivalencia con L2-B ni regeneración de GLB/IFC.
- DXF E2 probado solo con DXF generados con ezdxf, no con archivos de AutoCAD/BricsCAD/OpenPlant. IFC (E3), DGN y PCF fuera de alcance.
- Sin vistas htmx, API ninja, SSE, subida de archivos, Caddy en el encargo, OIDC, visor three.js, That Open, cadquery/HLR ni PDF.
- `PARTIR_TRAMO`, rebase, C2/C3, persistencia de cronograma, reservas, notificaciones y AI sin implementar.
- C-15 (EPSG, datum vertical, UTM vs PTL) abierta: geo-core solo hace aritmética; los parámetros de proyecto reales no existen (todo es FIXTURE).
- `npm audit` reporta avisos en dependencias de desarrollo (vitest/esbuild); no se revisaron.
- Los registros CRLF/LF de Git generan avisos en archivos de migración; `.gitattributes` normaliza a LF.

## Para la siguiente etapa (Opus)
Spike S1b y decisión del ADR 0002; corregir el fixture v2 o la regla R-VANO de la ficha; semántica de PARTIR_TRAMO/rebase; política de roles; recibir el código del visor/pipeline y los datos del piloto; resolver C-15.
