"""Lectura de cabeceras de nubes de puntos y rásteres (ADR 0028). Python puro, sin Django ni GDAL/PDAL.

Solo lee cabeceras: nunca un punto ni un píxel. El CRS que declara un archivo se devuelve siempre
como DECLARADO y POR_VERIFICAR: este paquete no valida EPSG ni datum (C-15 abierta).
"""

VERSION = "0.1.0"
