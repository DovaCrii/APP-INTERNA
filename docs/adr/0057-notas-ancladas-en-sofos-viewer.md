# ADR 0057 — Notas ancladas en SOFOS Viewer

- Estado: aceptado por el usuario (aprobación en el chat, relevada por el coordinador del encargo 67, sobre la ficha de notas ancladas v1: D0 = contrato `viewer-note-1`, D1=A, D2=A, D3=A); implementado en rama local, sin despliegue
- Fecha: 2027-01-01
- Origen: ficha «Notas ancladas v1» (Opus 5.6, 2027-01-01) y estudio aprobado el 2026-12-30. Las fichas son material de trabajo fuera del repositorio.
- Relación: enmienda «No decide» de 0054 (notas sobre el 3D); usa 0043 (aislamiento) y 0056 (declaración de sistema). No cambia 0004, 0048 ni 0051.

## Contexto
Quien revisa necesita señalar algo en un punto, un elemento IFC o una medida, y que la señal no se pierda al publicar otra versión. El viewer no modifica el modelo.

## Decisión
1. **La nota no modifica el modelo** y **pertenece a la versión donde se creó**. Su contenido sigue el contrato `viewer-note-1`; estado, autor, fechas, historial y permisos viven en la base. Enviada, no cambia.
2. **Estados:** Borrador → Abierta → Resuelta o Descartada; se puede reabrir. Quien publica resuelve, descarta o reabre cualquiera; el autor puede descartar la suya mientras siga Abierta y la revisión siga abierta.
3. **Visibilidad (una sola regla):** se ve la versión abierta según `visibilidad.ve`, si está disponible; entran sus notas y las de versiones anteriores no retiradas del mismo archivo, nunca las posteriores. Los borradores son solo del autor, sin conteo para nadie más. Quien revisa ve las propias y las compartidas, y solo si tiene destinatario en la versión de origen (aunque esté cerrada). Mandante, no miembro y nota no visible reciben el mismo 404. La plataforma no expone las rutas.
4. **Al compartir**, los demás revisores no ven el nombre del autor: «Compartida por quien publica».
5. **Continuidad mínima.** Elemento: se ubica si su GlobalId aparece una sola vez en la versión abierta; si no, «Sin ubicar». Punto o medida: se dibuja como «posición de la versión N» solo si ambas versiones están declaradas en el sistema del proyecto (traslado por la diferencia de `origen_local_m`, sin rotación, escala ni ajuste); si no, «Sin ubicar». Nada se cierra, mueve ni copia solo.
6. **Coordenadas:** X, Y, Z locales del paquete, en metros, float64, sin redondear. No son E/N/EL validados. Los largos de una medida se calculan y no se guardan.
7. La auditoría registra acción, uuid y versión, sin el texto. Los borradores no se auditan.

## Consecuencias
- Si la herramienta de autoría regenera los GlobalId, las notas de elemento quedan «Sin ubicar»: visible, no falso. **No verificado** con exportaciones reales.
- Un sistema mal declarado daría una posición creíble pero falsa: se exigen ambas declaraciones y se rotula.
- Las notas no se pueden regenerar: antes del uso real hace falta copia de respaldo fuera del servidor.
- La plataforma recibe tablas vacías por compartir la app `visor`.
- Efecto en coordenadas, unidades y precisión: guarda puntos locales en metros; no cambia el marco ni los datos del paquete. No cambia `reglas.py` ni `geo-core/`; `contracts/` solo suma `viewer-note-1`.

## Alternativas descartadas
- Mover o cerrar notas solas al publicar otra versión: daría una posición o un estado que nadie comprobó.
- Guardar E/N/EL: no están validados en el visor.
- Correlativo visible: revelaría cuántas notas hay; se usa `N-` más 6 hexadecimales del uuid.

## No decide
Propuestas de cambio de propiedades, BCF, hilos, adjuntos, correo, notas en «ver juntos» y reubicación en versiones nuevas (etapas posteriores).
