# ADR 0032 — Marcos de coordenadas por levantamiento (amplía ADR 0004)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: `docs/ux/FICHA_GEORREF_G1.md` (C-15 reabierta), aprobada por el usuario con todas las recomendaciones (D1 a D9)
- Relación: amplía ADR 0004 (marco espacial) sin contradecirlo; ver también ADR 0005 (identidad) y ADR 0028 (MVP con datos reales)

## Contexto
ADR 0004 fija la aritmética de marcos (GLB, escena, proyectado) y deja `factor_escala` y el CRS sin decidir (C-15). Cada levantamiento o servicio llega en uno de tres casos: **A** (EPSG declarado), **B** (sin georreferenciación) o **C** (coordenadas locales de referencia). No existe un marco único: el marco es POR LEVANTAMIENTO.

## Decisión
1. **Un marco por levantamiento** (`survey-frame/1`): caso A/B/C, unidades con fuente, CRS horizontal y vertical con la forma de `georeference/1`, sistema local nombrado y declaración (persona, fecha, canal, documento).
2. **Estados derivados** por función pura del kernel (`georref_estado.derivar_estado`), nunca editados a mano: PENDIENTE_DECLARAR, SIN_GEOREFERENCIA, LOCAL_DECLARADO, VINCULADO, EPSG_DECLARADO, EPSG_VALIDADO. Un documento cuyo estado difiere del derivado se rechaza.
3. **Permisos por estado** (`contracts/fixtures/georref/matriz_permisos.json`): E/N/EL absolutos solo en VINCULADO, EPSG_DECLARADO y EPSG_VALIDADO (con aviso salvo el último); medir distancias siempre; coordenadas al Mandante y exportación a SIG solo en EPSG_VALIDADO; comparar por coordenadas solo con el mismo marco, o igual CRS horizontal y vertical en estados absolutos (preliminar, solo interno), o con vínculo entre ambos.
4. **Vínculo** (`frame-link/1`): similitud 2D (Helmert de 4 parámetros) más Δh constante, por mínimos cuadrados con puntos de AJUSTE; residuos, RMS y máximos; comprobación con puntos independientes; rechazos: menos de 3 puntos, colineales o coincidentes, k fuera de (0,9; 1,1), tolerancia sin fuente.
5. **Composición**: el vínculo se compone en un `Marco` nuevo sin cambiar geo-core: `k' = kH·kL`, `θ' = θH + θL`, `origen' = H(origen L)`, `H0' = H0L + Δh`.
6. **Reglas**: R1 sin declaración no hay estado más allá de PENDIENTE_DECLARAR; R2 estado distinto del derivado, rechazo; R3 cambiar declaración, puntos o tolerancias crea un georeference nuevo y baja el estado; R4 comparar exige mismo marco, CRS o vínculo; R5 sin sugerencia automática de EPSG ni de zona; R6 un PTL fuera de `radio_validez_m` no se proyecta. Una incidencia congela el estado del momento de su creación.
7. **Tolerancias y mínimo de puntos** (D7): datos del usuario con fuente. Las pruebas usan FIXTURE.

## Consecuencias
- C-15: «resuelta en modelo, abierta en datos». El usuario debe indicar, por levantamiento real, el caso, el EPSG horizontal, el datum vertical o geoide y el documento que lo respalda.
- La plataforma NO valida EPSG ni datum: exige declararlos y los compara por igualdad. El vínculo no es una transformación geodésica rigurosa (un PTL no es una similitud exacta): los residuos y la comprobación independiente son obligatorios.
- `AeroGeo plano_local@1` entra por manifiesto y huella, no por código; la huella no autentica; la IA nunca confirma.
- Cambios aditivos en cinco contratos (georeference, issue, comparison, project-package, sketch) y dos contratos nuevos; los fixtures previos siguen válidos.
- Ningún fixture lleva códigos EPSG reales (WKT literal «FIXTURE: CRS sintético»).

## Alternativas descartadas
- Un marco único del proyecto: contradice que cada levantamiento llega con su propio sistema.
- Estado editable a mano: permite declarar «validado» sin evidencia.
- Sugerir EPSG por la zona o por la cabecera del LAS: una sugerencia aceptada en silencio es una declaración sin persona.
