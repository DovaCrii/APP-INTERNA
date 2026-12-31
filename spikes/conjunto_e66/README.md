# Spike E66 T-D0: dos nubes y un IFC en la misma escena (desechable)

Datos 100 % sintéticos (FIXTURE), generados en memoria. Usa las clases reales `Escena`, `Nube` e `Ifc` de `web-viewer/src` sin modificarlas; el origen común se simula corriendo la caja del manifiesto que recibe cada capa.

## Reproducir
Requiere `web-viewer/node_modules` (`3d-tiles-renderer` 0.5.5, `three` 0.187.0), Chrome instalado y Node 26. Puerto 5298. Se detiene con menos de 8 GB de RAM libre.

```bash
node medir.mjs <carpeta_salida> software   # SwiftShader
node medir.mjs <carpeta_salida> gpu        # Direct3D11 de la GPU que asigne Windows
```

Deja `informe-<modo>.json` y capturas del relieve. Medidas del 2026-12-31: ver el mensaje del commit.

## Límites
- Los puntos FIXTURE están en la grilla de 2^-17 m a menos de 32 m del nodo: float32 los representa exactos. Se comprueba que el corrimiento entre archivos no agrega error, no el error float32 en nodos grandes (ya medido en `spikes/nube_potree`).
- La comprobación de posición no prueba que la declaración «mismo sistema» sea cierta.
