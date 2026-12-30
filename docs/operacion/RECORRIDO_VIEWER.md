# Demostración y recorrido de SOFOS Viewer en el equipo (datos FIXTURE)

Todo es sintético: el patio de `scripts/gen_patio_fx.py` (una nube de 1 000 000 de puntos y dos IFC). Los
paquetes van **fuera del repositorio**. El servidor atiende solo en 127.0.0.1 y borra su propia base en cada
arranque. Necesita Chrome instalado, `PotreeConverter` y el entorno `geo`.

## 1. Preparar los paquetes (una vez)

```powershell
$env:PYTHONPATH = "$PWD\server;$PWD\worker"
pixi run python scripts/viewer_fx.py paquetes --salida <carpeta fuera del repo> --geo-python <python del entorno geo> `
  --convertidor <ruta de PotreeConverter.exe> --version-convertidor <versión>
```

El orden es **paquetes, recorrido y demostración**: el recorrido (paso 3) guarda las miniaturas reales en
`<la misma carpeta>/miniaturas/` y la demostración las carga sola. Para conservarlas, use una carpeta durable
(no una temporal).

## 2. Demostración

```powershell
pixi run build-visor
pixi run python scripts/viewer_fx.py servir --paquetes <la misma carpeta>      # http://127.0.0.1:8795/
pixi run python scripts/viewer_fx.py codigo <usuario>                          # código del segundo factor
```

El arranque muestra las cuentas y la contraseña de esa corrida. Si falta un PNG en `miniaturas/`, avisa y esa
versión queda «Sin miniatura» hasta que `fx-publicador` la abra. `Ctrl+C` detiene.

## 3. Recorrido automático

```powershell
$env:JEJ_VIEWER_PAQUETES = "<la misma carpeta>"
$env:JEJ_CAPTURAS = "<carpeta de capturas>"      # opcional
pixi run e2e-viewer
```

Sin `JEJ_VIEWER_PAQUETES` la prueba se omite (no es un éxito). `JEJ_PYTHON` cambia el Python del servidor y
`JEJ_VIEWER_PUERTO` el puerto.
