# 0053. Cálculo del perfil de una nube en el visor

- Estado: aceptado por el usuario el 2026-12-29 (decidido, no implementado)
- Fecha: 2026-12-29

## Contexto
El usuario necesita perfiles para revisar las nubes publicadas en el visor.

## Decisión
1. Primera versión: perfil recto A–A′, calculado en el navegador.
2. Usa todos los puntos publicados de la franja: sin interpolar, filtrar ni reducir, y sin entregar resultados parciales como completos.
3. El ancho de la franja lo declara el usuario; no hay valor sugerido.
4. Exportación CSV desde el inicio, marcada «BORRADOR – NO OFICIAL», con procedencia y estado de la georreferencia.
5. Proyección en metros locales y float64. La Z local no es cota.

## Fuera de alcance
Terreno, IFC, DXF, guardar perfiles, áreas y volúmenes. El perfil quebrado requiere una enmienda.

## Relación
Complementa el ADR 0036 y depende del ADR 0048.

## Enmienda 2026-12-30 (usuario; ADR 0054): sin CSV en SOFOS Viewer
El punto 4 (exportación CSV) queda suspendido y sin botón en SOFOS Viewer, porque es una descarga. Medir y ver el perfil en pantalla se mantiene.
