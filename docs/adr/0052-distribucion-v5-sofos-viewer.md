# 0052. Distribución v5 del SOFOS Viewer

- Estado: aceptado por el usuario el 2026-12-29 (implementado en la rama local `encargo-59-viewer-integrado`, sin PR ni despliegue)
- Fecha: 2026-12-29

## Contexto
La distribución v4 repetía herramientas y alejaba la guía del trabajo. El usuario aprobó la maqueta navegable v5.

## Decisión
1. Ordenar por intención: qué veo (riel izquierdo), qué hago (barra inferior), desde dónde miro (arriba a la derecha).
2. La escena ocupa toda la pantalla; riel, barra y panel flotan sobre ella con superficies opacas.
3. Cada herramienta guía paso a paso sobre la barra; medidas, cortes y perfiles se listan en Resultados.
4. Fondo degradado y rejilla visual; la rejilla no es dato ni se puede elegir o medir.
5. En teléfono, hoja inferior y «⋯» en la cabecera.
6. En el producto solo aparecen funciones operativas.

## Reemplaza
ADR 0050 §2 (distribución v4) y, de su §6, el fondo liso; agrega tokens. Conserva marca, FIXTURE, versión, «Copiar enlace», línea de marco y ADR 0051.

## Consecuencias
Cambian selectores de pruebas, no sus criterios. Sin efecto en coordenadas.

## Descartadas
Dock vertical izquierdo; fondo liso.
