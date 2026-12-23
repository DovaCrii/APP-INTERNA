# Ficha D2: barra lateral de gestión (se suma a E28)

> APROBADA por el usuario el 2026-12-22 en su versión ajustada (U7 = A). Autor: Opus 5.6.
> La parte A es la versión ajustada y MANDA sobre la parte B (primera versión) donde difieran.

# Parte A. Versión ajustada (vigente)

## 1. Auditoría

| Brecha | Causa | Corrección |
|---|---|---|
| **Nombres cortados:** «Nube FX patio n…» y «Ortomosaico FX …» | Código y nombre en una sola línea, con sangría | Nombre primero, hasta 3 líneas y sin sangría |
| **Código, nombre y estado compiten** | Peso y tamaño casi iguales | Nombre 14 px; debajo, código y tipo de archivo en mono 13 px |
| **«NO validada» en cada fila** | Estado repetido por elemento | Se agrupa por estado: el aviso va una vez, completo y con conteo |
| **Texto chico** | 13 px en enlaces y 12 en secundarios | 14 px en enlaces y 13 en secundarios |
| **Contraste bajo en enlaces** | En reposo usaban el gris secundario: 7,5 claro, 7,6 oscuro | Texto principal: **12,7** y **11,2**. El gris queda para datos secundarios |
| **Resumen y Plegar se confunden** | Ambos son un rectángulo dividido | Hoja con líneas; doble flecha sin marco |
| **Topografía parece un gráfico** | Línea quebrada sobre un eje | Dos cerros |
| **Iconos débiles** | 16 px | 20 px, trazo de 1,75 |
| **Plegada no se entiende** | Solo iconos; el rótulo exigía pasar el cursor | 72 px, con rótulo siempre visible bajo cada icono |
| **Personas queda suelta** | Iba después del árbol y tras una línea | Se une a las secciones |
| **Las secciones se desplazan** | El árbol se abría entre ellas | Secciones fijas; los levantamientos van después, en su propio grupo |
| **Ficha de proyecto pesada** | Tarjeta con sombra y botón de ancho completo, más llamativa que la página actual | Bloque sin tarjeta, con «Cambiar» junto al rótulo |
| **Ritmo irregular** | Tres márgenes izquierdos y filas de 32 y 44 px | Dos columnas de texto, filas de 36 px y 16 px entre grupos |

**Se mantienen:** IBM Plex, tokens D2, 208 px desplegada y la marca de página actual.

## 2. Maqueta

- **«Ver anterior»** alterna con la versión de las capturas, en el mismo contexto y rol.
- **«Datos: extendidos»** agrega nombres largos y un levantamiento validado.

(La maqueta está en el archivo .html adjunto.)

Para verla con Plex, Sonnet debe copiar a `fuentes\` los cinco `woff2` latinos de los paquetes de E28 T2: Sans 400, 500 y 600, y Mono 400 y 500.

## 3. Cambios respecto de la propuesta anterior

- **Plegada:** pasa de 48 a 72 px. La ficha V2 tenía aprobado `--w-menu-riel: 3rem`; ahora sería `4.5rem`. Es la única medida aprobada que cambia.
- **Visor:** no lleva barra plegada. Se abre con «Menú» en la cabecera, como en móvil. Una barra de 72 px dejaría la escena en 81,2 %, bajo el 82 % exigido; sin ella sube a 86,0 % [E].
- **Corte 1:** solo muestra proyecto y levantamientos. Desaparece «Topografía» como título sin enlace, y no se puede plegar porque aún no hay secciones.
- **Rótulo plegado:** 12 px, única excepción al mínimo de 13. «Topografía» cabe en 72 px [E].

La enmienda propuesta al ADR 0040 no cambia.

## 4. Ficha: puntos que cambian

**4.2 Hechos.** Se agrega:
- [H] `Levantamiento.tipo` y `ETIQUETA_TIPO` ya entregan el tipo que acompaña al código.
- [E] Anchos de texto en Plex. Se miden en S2.

**4.3 Decisión del usuario**

| # | Opciones | Recomendación | Bloquea |
|---|---|---|---|
| **U7** | A: esta versión, plegada de 72 px y enmienda al ADR 0040 · B: igual, con plegada de 48 px solo con iconos | **A** | S1 a S3 |

**S1 · Catálogo y datos**
- `arbol_levantamientos()` pasa a `levantamientos_por_georreferencia()`. Entrega dos grupos, «NO validada» y «Validada», cada uno por `-creado_en, -pk` y con nombre, código y tipo.
- El conteo es el total real del grupo, aunque se muestren menos filas. El máximo de seis se aplica a la suma de ambos.
- Orden de secciones: Resumen, Topografía, Visor 3D, Personas.
- **Negativos nuevos:** un levantamiento sin marco queda en «NO validada»; un grupo vacío no se muestra.

**S2 · Plantilla y estilo**
- **Token:** `--w-menu-riel: 4.5rem`.
- **Archivo:** `core/_menu_levantamientos.html` se organiza por grupos. Los iconos nuevos se eligen de Tabler, con las siluetas de la maqueta.
- **Criterio:**
  - Enlaces 14/20 y secundarios 13/18; nada bajo 13 px, salvo el rótulo plegado.
  - Enlaces ≥ 11:1 y secundarios ≥ 7:1 sobre `--surface-3`.
  - Iconos de 20 px y filas ≥ 36 px.
  - «Nube FX patio norte» y «Ortomosaico FX acceso» se leen completos a 208 px.
  - Dos nombres que solo difieren al final se distinguen en tres líneas.
- **Negativos:** volver a `white-space: nowrap` hace fallar la prueba de nombres; repetir un trazo entre dos iconos falla.

**S3 · Plegado, móvil y teclado**
- Se elimina el rótulo emergente y su manejo con Esc: el texto está siempre visible.
- Plegar aparece solo si hay secciones con enlace. De 960 a 1279 px parte plegada, salvo en el corte 1.
- La lista se desplaza por separado; Ayuda y Plegar quedan siempre visibles.
- **Criterio nuevo:** ningún rótulo plegado se corta con Plex ni con la fuente de respaldo.

**S4 · Visor** (corte 7)
- Sin barra fija. «Menú» abre el mismo panel modal sobre el lienzo; Esc cierra y devuelve el foco.
- **Criterio:** el lienzo mide lo mismo con el panel abierto y cerrado; picking ±1 mm sin cambios.

**4.6 Detenerse y volver a Opus si**
- Se retira la condición sobre «Topografía» sin enlace.
- Se agrega: con Plex cargada, un nombre de los datos de prueba supera tres líneas o un rótulo plegado se corta.

**4.7 Capturas.** Repetir las tres revisadas con Plex confirmada en la barra superior, más datos extendidos, visor con panel abierto y 360 px.




# Parte B. Ficha base

## 1. Diseño

**Idea:** la barra es el árbol del proyecto, como el explorador de un CAD. Se lee de lo general a lo particular: plataforma, proyecto, levantamiento.

| Zona | Contenido | Cuándo aparece |
|---|---|---|
| **1. Plataforma** | Inicio. Para Dirección global, además «Administración»: Avisos y Cuentas | Siempre que la ruta exista |
| **2. Proyecto activo** | Ficha con nombre, código y su rol. «Cambiar proyecto» si tiene más de uno | Dentro de un proyecto |
| **3. Secciones** | Resumen, Topografía, Visor 3D y, separada, Personas | Según ruta y rol |
| **4. Levantamientos** | Árbol bajo Topografía: código, nombre y «NO validada» o «Validada» | En Topografía o en un levantamiento |
| **5. Pie** | Ayuda y Plegar menú | Siempre; Ayuda, cuando exista |

- **Sin duplicar:** Resumen, Georreferencia, Control y Derivados siguen como pestañas de la página. El árbol sirve para cambiar de levantamiento.
- **Página actual:** fondo de panel, barra de acento de 3 px, peso 600 y `aria-current="page"`. La sección que la contiene lleva solo ícono de acento y peso 600.
- **Espacio libre:** en Inicio queda vacío a propósito. Llenarlo exigiría inventar contenido. En un proyecto lo ocupa el árbol.
- **Pie:** no lleva versión ni estado del servidor, porque hoy no existe ese dato. El entorno ya está en la cabecera.
- **Color:** los pares de texto quedan ≥ 5:1 sobre la barra, también al pasar el cursor [E].

### Qué ve cada rol

| Rol | Secciones |
|---|---|
| Topógrafo, Modelador, Especialista, Revisor, Coordinador, Dirección | Resumen, Topografía con árbol, Visor 3D |
| Administrador | Lo anterior y Personas |
| Mandante | Resumen, con «Modo lectura · Mandante» |
| Sin proyectos | Solo Inicio y Ayuda |
| Dirección global sin membresía | Inicio, Administración y Ayuda |

En 403 y 404 se muestran solo las zonas 1 y 5, para no revelar el proyecto.

### Cuándo aparece cada destino

| Etapa | Destinos |
|---|---|
| **Corte 1 (E28)** | Árbol de levantamientos. «Topografía» es un título, porque su lista aún no existe |
| **Cortes 2 a 4** | Inicio, Resumen, Topografía y Personas; Avisos y Ayuda cuando se construyan |
| **Cortes 5 a 7** | Cuentas y Visor 3D |
| **Oculto** | Seguimiento 4D, Documentos, Hidráulica y búsqueda |

### Ancho, plegado y visor

| Ancho | Comportamiento |
|---|---|
| ≥ 1280 px | 208 px; se puede plegar a 48 y se recuerda la elección |
| 960 a 1279 px | Plegada a 48 px por defecto |
| < 960 px, incluido 360 | Botón «Menú» que abre un panel de 306 px a 360, con filas de 44 px |
| Visor | Parte siempre plegada. Al desplegarla se superpone y **no cambia el tamaño del lienzo** |

El teclado usa Tab, Enter y Esc, como la [navegación desplegable del W3C](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/) (act. 20-01-2026). Son enlaces normales, sin `role="menu"` ni atajos de una tecla.

## 2. Maqueta

La barra superior es de revisión. «Etapa» muestra qué destinos existirían en cada corte.

(La maqueta está en el archivo .html adjunto.)

## 3. Qué cambia respecto de lo aprobado

| Aprobado | Propuesta | Motivo |
|---|---|---|
| E28 T4: nombre y código del proyecto, más «Levantamiento actual» | Ficha de proyecto y árbol de levantamientos | Da destinos reales desde el corte 1 |
| Maqueta D: «Seguimiento 4D, futuro» | Oculto | El ADR 0040 §4 prohíbe anunciar lo inexistente |
| Maqueta D: «Levantamientos» | «Resumen» y «Topografía» | Nombres del ADR 0040 |
| Ficha V2: selector de proyecto en la cabecera | En la barra lateral | La cabecera D2 ya lleva migas y usuario |
| Ficha V2: Inicio sin menú; Ayuda en la cabecera | Barra también en Inicio; Ayuda en su pie | Misma estructura en toda la aplicación |
| Ficha V2: grupos «Modelo» y «Terreno» | Sin grupos; Topografía antes que Visor | Cada grupo tendría un solo elemento |
| Ficha V2: panel móvil bajo 768 px | Bajo 960 px | Unifica con E28 T4 |

**Sin cambios:** 208 px, tokens D2, cabecera, línea de marco, pestañas y matriz de roles.

**Enmienda propuesta al ADR 0040:** «La barra lateral es común a toda la gestión: plataforma, proyecto y levantamientos. El selector de proyecto y Ayuda van en ella. Se mantienen §3, §4 y §5».

## 4. Ficha: se suma a E28 (Opus 5.6 · 2026-12-22)

### 4.1 Objetivo y alcance
Reemplaza el punto «Menú» y el comportamiento bajo 60rem de E28 T4. **Fuera:** rutas nuevas, permisos nuevos, pestañas del levantamiento y código del visor.

### 4.2 Hechos
- [H] La única ruta HTML de producto es `proyectos/<codigo>/topografia/<pk>/` (`server/config/urls.py:19`, `server/topografia/vistas.py`).
- [H] `visor.ver` no está en `server/accounts/roles.py`; consultarlo lanza `AccionDesconocida`. Por eso se revisa primero la ruta y después el rol.
- [H] `estado_georref()` ya reduce los estados a validada o no validada. El árbol usa esa misma regla.
- [S] El máximo de 6 levantamientos visibles es un valor de interfaz, FIXTURE.

### 4.3 Decisión del usuario

| # | Opciones | Recomendación | Bloquea |
|---|---|---|---|
| **U7** | A: esta barra y la enmienda al ADR 0040 · B: el menú simple de E28 T4 | **A** | S1 a S3 |

### 4.4 Tareas

**S1 · Catálogo y datos** (tras E28 T3)
- **Archivos:** `server/core/modulos.py`, `server/topografia/{presentacion,vistas}.py`, nuevo `server/tests/django/test_barra_lateral.py`, `docs/adr/0040-entrada-y-navegacion.md`.
- **Cambio:** el catálogo define zona, orden, ruta y acción. `arbol_levantamientos()` entrega los no archivados por `-creado_en, -pk`.
- **Límite:** seis visibles, siempre con el actual incluido. Si hay más, «Ver todos ({n})» aparece solo cuando exista la lista. Si el actual está archivado, se muestra con «Archivado».
- **Criterio:** matriz de 8 roles, sin membresía y Dirección global, contra una tabla escrita a mano. Mismo número de consultas con 1 y con 10 levantamientos.
- **Negativos:**
  - Una ruta inexistente no genera enlace ni error 500.
  - El Mandante no recibe Topografía, Visor ni Personas.
  - Solo `EPSG_VALIDADO` muestra «Validada».
  - Un levantamiento de otro proyecto no aparece.
- **Comando:** `pixi run python -m pytest server/tests/django/test_barra_lateral.py -q`

**S2 · Plantilla y estilo** (S1)
- **Archivos:** `server/core/templates/core/_menu.html`, nuevo `core/_menu_levantamientos.html`, `base.html`, `gestion.css`, `tokens.css` (`--w-menu-riel: 3rem`), `server/tests/ui/test_css_gestion.py`.
- **Criterio:**
  - 208 px desplegada y 48 plegada; una sola `aria-current="page"` dentro de la barra.
  - Texto ≥ 4,5 en reposo, al pasar el cursor y activo; cero hex nuevos fuera de `tokens.css`.
  - Los nombres cortados con puntos suspensivos se leen completos en la página del levantamiento.
- **Negativo:** 403 y 404 no contienen nombre, código ni levantamientos del proyecto.
- **Comando:** `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui -q`

**S3 · Plegado, móvil y teclado** (S2)
- **Archivos:** `server/core/static/ui/gestion.js`, nuevo `web-viewer/e2e-gestion/barra-lateral.spec.ts`.
- **Comportamiento:**
  - La preferencia se guarda en `localStorage["jej.menu/1"]` y se aplica antes de pintar.
  - Bajo 60rem, el mismo `<nav>` pasa a un `<dialog>` modal de `min(20rem, 85vw)`. Esc cierra y devuelve el foco a «Menú».
  - Plegada, cada ícono conserva su nombre accesible y lo muestra con cursor o foco; Esc lo oculta.
  - Sin JS, la barra queda desplegada y apilada bajo 60rem.
- **Criterio:** sin desborde a 360, 640, 1024 y 1280, ni con zoom de 200 %; filas ≥ 44 px en táctil; axe sin violaciones en ambos temas; elemento activo distinguible en `forced-colors`.
- **Negativos:** un valor inválido en `localStorage` no rompe la página; con el panel abierto, Tab no llega al contenido; quitar el nombre de un ícono hace fallar la prueba.
- **Comando:** `pixi run e2e-gestion`

**S4 · Visor** (corte 7, no ahora)
- Barra plegada al entrar, sin alterar la preferencia de gestión. Desplegada, se superpone al lienzo.
- **Criterio:** mismo tamaño de lienzo antes y después; picking ±1 mm sin cambios.

### 4.5 Pruebas, coordenadas y contratos
- Cambian el orden de Tab en `levantamiento.spec.ts` y el ancho útil en `correcciones-t9.spec.ts`, ya previstos en E28 §2.6. Cualquier otra falla se informa.
- Sin efecto en coordenadas, unidades ni precisión. No toca `contracts/`, `reglas.py` ni `geo-core`.

### 4.6 Detenerse y volver a Opus si
- El estado de georreferencia obliga a una consulta por levantamiento.
- El plegado produce un salto visible al cargar.
- «Topografía» sin enlace confunde en las capturas del corte 1.

### 4.7 Cierre
El mismo de E28: `/verificar-cambios`, `reviewer`, capturas para Opus e informe. Agregar capturas de barra desplegada, plegada y panel a 360 px, con Topógrafo, Administrador y Mandante. En el corte 1, solo las que tengan ruta real.



**Archivos de referencia**
- `docs\ux\FICHA_E28_SISTEMA_VISUAL_D.md`
- `docs\ux\FICHA_ENTRADA_NAVEGACION_V2.md`
- `docs\adr\0040-entrada-y-navegacion.md`
- `server\accounts\roles.py`
- `server\config\urls.py`
- `server\core\templates\base.html`
- `server\topografia\presentacion.py`
