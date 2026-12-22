# ADR 0035 — Capa visual de las pantallas de gestión (Django)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: `docs/ux/FICHA_GESTION_VISUAL.md` (G-V1, Opus 5.5), aprobada por el usuario con G1=c, G2 (m=3, mm=1), G3=a, G4 detalle, G5 cajetín con franja, G6 Blue Marble y G7 Mandante 403 hasta T13
- Relación: cita ADR 0004 (marco espacial), 0023 (visor reconstruido por contrato), 0027 (visor v3, interfaz de ingeniería) y 0034 (Topografía) sin contradecirlos

## Contexto
No existe ninguna pantalla de gestión: `server/config/urls.py` solo expone admin, health y la API, y no hay plantillas ni CSS propios. La única interfaz visible es el visor v3, con tokens, tipografía y glosario definidos en el ADR 0027. Topografía ya tiene modelos y servicios pero ninguna interfaz. Además hay una inconsistencia numérica: el visor muestra «489.573,214» (miles y 3 decimales fijos) y Topografía muestra el valor exacto con coma y sin miles. La regla 8 de la ficha de Topografía exige ida y vuelta con diferencia 0.

## Decisión
1. **0 hex nuevos.** Las pantallas de gestión usan la paleta Blue Marble existente (G6). Si luego se decide otra identidad («Taller + Terreno»), el cambio toca solo tokens.
2. **Extensión de tokens v3, no reemplazo.** Un único `tokens.css` compartido con el visor (ESPEC v01). Tipografía del ADR 0027: Inter para interfaz y cifras (`tnum`); JetBrains Mono solo en SHA, `jej_id` y `marco_id`; Space Grotesk solo en el lockup.
3. **Cajetín de certezas** (G5) como único elemento distintivo: rótulo de lámina al tope de la pantalla, con el estado de cada certeza (procedencia, marco, georreferencia).
4. **Franja achurada = «no verificado», con significado único.** Se usa para FIXTURE y para los estados de georreferencia no validados, y para nada más. Va siempre junto a ícono y palabra, de modo que no dependa del color. `EPSG_VALIDADO` no la lleva.
5. **Formato numérico es-CL (G1=c, G2).**
   - Lectura (tablas y cajetín): coma decimal, punto de miles, signo menos U+2212, decimales fijos: metros con 3 y milímetros con 1. **Enmienda D-NUM (2026-12-14, usuario):** las coordenadas E/N/EL se leen SIN separador de miles ("489573,214"; 3 decimales en m) en toda la plataforma, incluido el visor cuando se adapte; las demás magnitudes conservan miles. Implementado en `core.formato.coordenada` y el filtro `es_cl_coord`; el visor (`formato.ts`) aún no cambia. Ausente, `None` o `NaN`: «sin dato», nunca «nan».
   - Ingreso: un solo separador decimal, sin separador de miles. `1.234,5,6` y `1.234.567` se rechazan con «Use un solo separador decimal, sin separador de miles.»
   - Copia técnica: punto decimal, sin miles, valor exacto que vuelve al mismo float64 (diferencia 0).
   - La implementación Python reutiliza `server/topografia/textos.py` (lectura de ingreso y copia exacta) y reproduce los casos de `web-viewer/src/ui/formato.ts`.
6. **Pantalla piloto:** detalle del levantamiento (G4). Su construcción espera la fusión del PR 12 del visor v3 (G3=a). Mandante recibe 403 hasta T13 (G7).
7. **Fuera de alcance:** `contracts/`, `reglas.py`, `geo-core`, `jej_kernel/geo.py`, el visor, el worker y los marcos espaciales (ADR 0004): este ADR cambia solo la presentación, no el cálculo.

## Alternativas descartadas
- **Tarjetas con sombra por sección (kit SaaS genérico):** reemplazadas por una hoja plana con superficies y divisores de 1 px.
- **Acento nuevo «terreno» (cobre):** descartado; añadía un hex nuevo y la identidad sigue sin decidir.
- **Riel de navegación completo (ESPEC §3):** inventaba destinos que no existen (ADR 0027 §7). Queda solo una cabecera, a la espera de la ficha «Entrada y navegación».
- **Formato exacto sin miles en todo (Topografía actual) o miles fijos en todo, incluido el ingreso:** la primera pierde lectura de columnas largas; la segunda rompe la ida y vuelta exacta y el ingreso con un solo separador.

## Consecuencias
- Las cifras se ven igual en el visor y en gestión; el valor copiado o enviado es siempre exacto.
- Una pantalla de gestión nueva debe usar solo tokens; un test de CSS impedirá literales de color (T3).
- Los decimales por magnitud (m=3, mm=1) son criterio de presentación [S], no un valor de ingeniería; no afectan cálculo ni almacenamiento.
- No se afirma cumplimiento WCAG ni ausencia de regresiones del visor (ADR 0023).
- Reversible: solo presentación; no hay migraciones ni cambios de contrato.

## Enmiendas
Aditivas; la Decisión original no se borra. Fecha 2026-12-14 (ficha O-5).
- **§4 (franja achurada)**, enmendada por el ADR 0042: además de FIXTURE y georreferencia no validada, la franja se aplica a la declaración de avance sin verificar. No la llevan RESUELTA/CERRADA ni la integridad de documentos. Siempre con ícono y palabra.
- **§6 (Mandante 403)**, enmendada por el ADR 0040: el Mandante recibe 404 en una sección que no le corresponde (G7 pasa de 403 a 404) y, sin sesión, 302 a `/ingresar/` en lugar de 403. Las pruebas del piloto que esperan 403 cambian y se declaran.
- **Nota D-NUM / ADR 0027 §9:** la lectura de coordenadas E/N/EL sin separador de miles (enmienda D-NUM de §5) difiere de la agrupación de miles del ADR 0027 §9 para el visor; el visor sigue sin cambiar. Ver la nota correspondiente en el ADR 0027.

Enmienda del encargo 27 (2026-12-22; ficha `docs/ux/FICHA_E27_ESTADOS_GESTION.md`, según el encargo, el usuario aprobó en chat la propuesta visual D1 a D6). Aditiva.
- **Formas comunes de estado:** error = octágono, advertencia = triángulo, correcto = círculo con marca, información = rombo, FIXTURE = cuadro rayado y «sin dato» = círculo discontinuo. Cuatro son íconos propios (`server/core/iconos_propios/`); triángulo, marca y «copiar» siguen siendo Tabler. El visor conserva sus íconos actuales hasta su propio encargo: la diferencia es temporal.
- **Fondos por estado:** cada estado usa el fondo `--*-bg` ya existente en `tokens.css` (sin colores nuevos). Excepciones: FIXTURE queda sobre `--surface` con su franja y «sin dato» sobre `--surface-2`. Se aplica `background-color`, nunca la abreviada `background`, que con mayor precedencia que `.no-verificado` borraría la franja.
- **Nivel `sin-dato`:** la ausencia de dato no es «Información»: palabra «sin dato» (una sola vez), neutro, borde discontinuo y sin franja.
- **Tarjetas de cifras en Control (solo el control con vínculo; el caso A de comprobación no cambia):** el resultado y las magnitudes del control se leen antes de la tabla en tarjetas **planas**, con borde de 1 px y sin sombra. No reabre la alternativa descartada de tarjetas con sombra.
- «Correcto» solo compara con la tolerancia declarada (hoy FIXTURE); la pantalla sigue sin afirmar cumplimiento de ninguna norma.
