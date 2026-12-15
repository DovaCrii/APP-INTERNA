# ADR 0033 — Rescate ampliado de Aero*

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: `docs/ux/FICHA_RESCATE_AERO.md`, aprobada por el usuario con todas las recomendaciones de Opus
- Relación: enmienda ADR 0028 (líneas 14 y 15) y ADR 0010 (línea 17); cita ADR 0004 y ADR 0032 sin contradecirlas

## Contexto
ADR 0028 descartó ODA (C-17) y excluyó la georreferencia y el calce de AeroBim. Tras revisar los repositorios Aero* se aprueba una dirección más amplia, con una sola pieza implementada ahora: el lector de georreferencia de IFC como SUGERENCIA.

## Decisión
**Implementado ahora (T2 a T7)**
1. Se porta de AeroBim solo el lector IFC de georreferencia (`services/api/apps/documents/ifc.py`), en Python, corrigiendo el defecto de signo de `_grados` (el signo de una medida IFC compuesta vale para todos los componentes distintos de cero, no solo el primero). Lo leído es una SUGERENCIA: el estado de georreferencia sigue siendo `PENDIENTE_DECLARAR` hasta que una persona declare (ADR 0032, R1 y R5); el archivo no valida ningún vínculo.
2. Un IFC con `IfcMapConversion` se sugiere como caso C (geometría local) con vínculo declarado en el archivo, que exige puntos de comprobación. Sin valores por defecto: escala ausente es `None`, no 1; las unidades se exigen, no se suponen metros.
3. `server/jej_topo` no importa `ifcopenshell`. La lectura con ifcopenshell (LGPL, enlace dinámico, ADR 0010) vive en `worker/jej_worker/ifc_cabecera.py`.
4. NO se portan `calce.ts`, `matriz.ts` ni `georreferencia.ts` (TypeScript): la única fuente de verdad espacial sigue siendo geo-core (ADR 0004). La idea del panel de pares de puntos se reimplementa en el paso 3 del asistente G1 (T11).

**Aprobado como dirección, SIN implementar** (cada bloque requiere su ficha y su ADR)
- ODA: se mantiene C-17 (pedir DXF). Adaptador opcional en etapa 2 solo si el usuario lee y acepta el acuerdo (ODA Community User Agreement; texto literal NV, no verificado) con un ADR que amplíe el 0010 al freeware propietario.
- IA: apagada en el MVP (C-14). Etapas 2 y 3: solo endpoint local o de LAN en lista blanca, con ADR de política; nunca un proveedor externo sin política escrita; la IA nunca confirma (403).
- Enlaces públicos: etapa 2 y acotados: solo GLB derivado o vista del Mandante (nunca IFC ni nube cruda), sin E/N/EL salvo EPSG_VALIDADO, testigo guardado solo como huella, caducidad y revocación (valores de caducidad: política del usuario con fuente, pendiente). Exige un ADR que enmiende 0029 y 0030.
- AeroNexo: se reimplementan ideas (cadena de hashes `prev_sha` en `AuditEvent`; campos `realizacion_epoca` y `modelo_geoide` como cambio aditivo en etapa 2 con aprobación). No se porta código ni se licencia (sin LICENSE).
- AeroLink: solo el procedimiento de respaldo con restauración comprobada para el retiro de p340 (documento y guion). Nada se ejecuta en p340 sin confirmación.
- AeroPlanner: fuera (la geodesia esférica contradice ADR 0004; las teselas externas filtran ubicación).

## Enmiendas
- ADR 0028 línea 15: ya no se excluye en bloque «su georreferencia ni su calce»; se admite el lector IFC como sugerencia; calce y matrices TypeScript siguen sin portarse.
- ADR 0010 línea 17: AeroNexo y AeroLink siguen sin portarse; se aclara que solo se toman ideas y, de AeroLink, un procedimiento documentado.

## Consecuencias
- Un IFC con georreferencia aporta una sugerencia con aviso; nunca VINCULADO ni EPSG_VALIDADO. Que la semántica de `Scale` en IFC4.3 esté resuelta es NV: sin escala declarada no hay parámetros.
- Cambio de `docs/PROCEDENCIA.md` con cada archivo portado.
- Nada de esto afirma exactitud absoluta.

## Alternativas descartadas
- Portar el calce en TypeScript: duplicaría la aritmética de marcos fuera de geo-core.
- Tomar la georreferencia del IFC como estado: contradice R1 y R5 de G1.
