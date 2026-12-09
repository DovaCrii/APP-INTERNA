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

## Línea base del bench (`bench/resultados/2026-12-09_f0da3cb.json`; 5 repeticiones, sin umbrales)
| Caso | Mediana |
|---|---|
| geo_lote_1M (1 M puntos escena→proyectado, numpy) | 32,5 ms |
| qa_fx_x1000 (QA de las 4 reglas × 1000) | 96,5 ms |
| c1_sintetico_20k (10 000 nodos, 22 499 elementos, 1 % movido 50 mm) | 432,7 ms |
| plano_planta_fx (planta DXF) | 9,4 ms |
Equipo: PC de desarrollo, 20 CPU lógicos, Python 3.12.16, numpy 2.4.6. Datos sintéticos.

## Desviaciones y decisiones tomadas (revisar con Opus)
1. **Ficha T13 inconsistente.** Las operaciones de v2 quitan el soporte SP1 y dejan el vano N01→SP2 en 70,003 m > `vano_max_m` 45 (FIXTURE): R-VANO da FALLA y v2 no es publicable con los parámetros de v1. El E2E lo comprueba como control negativo y publica v2 con parámetros FIXTURE v2 (`vano_max_m = 75`), sin inventar valores de ingeniería.
2. **S1 no quedó en verde** (p95 de lectura 570–700 ms con BD de 456 MB / 17 M filas; con BD limpia p95 57 ms). Según ficha §9.12 había que detener T11; T11–T12 se habían iniciado antes del resultado. Entregan modelos y servicios independientes del motor de BD. Detalle y recomendación (spike S1b) en `docs/INFORME_GATE_S0_S2.md`; ADR 0002 queda «propuesto».
3. **Forma canónica:** los floats de valor entero se emiten como entero (necesario para que Python y TS den el mismo SHA).
4. **R-CONT:** CADENA_ROTA se asigna a los tramos fuera del camino desde el único TIE_IN; NODO_HUERFANO = nodo no referenciado por ningún tramo.
5. **Publicar:** además de los roles COORDINADOR/REVISOR/DIRECCION, lo puede hacer el autor del ChangeSet aprobado. La política de roles más allá de «revisor ≠ autor» sigue abierta (§9.9).
6. Lint de unidades: `base_version` agregado a la lista blanca. Ruff: se ignora E501 (tablas y fixtures).
7. pytest usa `--ds=config.settings.test` en `addopts` porque `pixi` fija `DJANGO_SETTINGS_MODULE=config.settings.local` en el entorno.
8. `ezdxf` resuelve a 1.4.2 en el entorno raíz (la ficha pedía 1.4.*).
9. El esquema `exchange/1` usa copias locales `componente_ex`/`soporte_ex` (corrección indicada en la ficha).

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
