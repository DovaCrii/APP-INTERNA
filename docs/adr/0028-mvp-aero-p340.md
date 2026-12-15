# ADR 0028 — MVP: APP-INTERNA absorbe lo mejor de los repositorios Aero* (AeroBim se retira de p340 solo al final)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: encargo «MVP-1: rescatar lo mejor de Aero* en tres frentes»; decisiones del usuario D2 (portar código MIT), D3 (todo local con datos sintéticos) y D6 (contrato `project-package/1`) del 2026-12-10.

## Contexto
Existen varios repositorios Aero* del mismo autor (AeroBim, AeroControl, AeroConvert, AeroGeo, AeroPlanner, AeroNexo, AeroLink) y una instancia de AeroBim en la VM p340. APP-INTERNA ya tiene kernel, motor hidráulico y visor reconstruido, pero no ingesta de nubes ni control 4D. Se quiere sumar lo mejor de Aero* con foco en TOPOGRAFÍA y MECÁNICA y en el eje CONTROL 4D Y SEGUIMIENTO, sin duplicar plataformas.

## Decisión
- APP-INTERNA conserva su servidor Django (ADR 0002) y su kernel Python puro; absorbe de Aero* solo piezas concretas, portadas con procedencia (ADR 0010, `docs/PROCEDENCIA.md`).
- Un solo motor 3D en el navegador: three (versión fijada en `docs/VERSIONES.md`). No se portan otros visores.
- IFC se verá más adelante mediante IfcConvert → GLB (proceso separado); no se carga IFC en el navegador en este MVP.
- ODA (conversión DWG) queda descartado (C-17).
- No se portan: las funciones de IA de AeroBim ni sus enlaces públicos; tampoco su georreferencia ni su calce. La única fuente de verdad espacial es `geo-core` (ADR 0004); los CRS leídos de cabeceras de archivos se marcan `POR_VERIFICAR` (C-15 sigue abierta).
- AeroConvert y AeroGeo siguen como herramientas separadas, integradas por manifiesto (el paquete `project-package/1` y el manifiesto del modelo), no por importación de código entre aplicaciones.
- Código de AeroBim, AeroControl, AeroConvert y AeroGeo (MIT, © del usuario) se puede portar con el aviso de procedencia al inicio de cada archivo. AeroPlanner exige conservar además el aviso de Ferran Basora. AeroNexo y AeroLink NO se portan: solo se toman ideas.
- Retiro de AeroBim de la VM p340: solo al final del MVP, con respaldo verificado (SHA) y copia fuera de la VM, ventana acordada, reversa documentada y confirmación explícita del usuario. Este encargo no ejecuta nada en p340.

## Consecuencias
- Cada archivo portado se registra en `docs/PROCEDENCIA.md` (repositorio, commit, ruta, aviso).
- Nuevos paquetes Python puro: `server/jej_paquete` (empaquetado del visor) y `server/jej_topo` (cabeceras de nubes y rásteres). Ninguno es importado por `jej_kernel` ni `jej_hidraulica`.
- Un contrato nuevo, `project-package/1`, aprobado por el usuario (D6). No se modifica ningún otro contrato.
- Hasta que el usuario confirme el retiro, p340 y AeroBim siguen como están; la decisión es reversible.

## Alternativas descartadas
- Migrar APP-INTERNA a la pila de AeroBim (pierde kernel, contratos y arnés de regresión).
- Mantener dos plataformas en paralelo (doble mantenimiento y dos fuentes de verdad espacial).
- Portar la georreferencia o el calce de AeroBim (contradice ADR 0004 y C-15).
