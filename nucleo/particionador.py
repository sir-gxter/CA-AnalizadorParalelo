"""Utilidades de particionado de archivos JSONL y detección de categoría."""

import json
from pathlib import Path
from configuracion.diccionarios import CATEGORIA_POR_DEFECTO

try:
    import orjson

    def cargar_json_linea(linea: bytes | str) -> dict:
        """Decodifica una línea JSONL usando orjson (más rápido que json estándar)."""
        return orjson.loads(linea)
except ImportError:

    def cargar_json_linea(linea: bytes | str) -> dict:
        """Decodifica una línea JSONL usando el módulo json estándar."""
        if isinstance(linea, bytes):
            linea = linea.decode("utf-8")
        return json.loads(linea)


def detectar_categoria(ruta_archivo: Path) -> str:
    """Lee la primera línea del archivo JSONL para identificar la categoría del conjunto de datos."""
    with open(ruta_archivo, "rb") as archivo:
        primera_linea = archivo.readline()
        if not primera_linea:
            return CATEGORIA_POR_DEFECTO
        return cargar_json_linea(primera_linea).get("category", CATEGORIA_POR_DEFECTO)


def calcular_fragmentos_en_bytes(
    ruta_archivo: Path,
    cantidad_fragmentos: int,
) -> list[tuple[int, int]]:
    """
    Divide un archivo .jsonl en `cantidad_fragmentos` rangos (byte_inicio, byte_fin)
    alineados exactamente a saltos de línea '\\n', sin cargar el archivo completo en memoria RAM.
    """
    tamano_archivo = ruta_archivo.stat().st_size
    if tamano_archivo == 0 or cantidad_fragmentos <= 0:
        return []

    tamano_aproximado = tamano_archivo // cantidad_fragmentos
    posiciones_corte = [0]

    with open(ruta_archivo, "rb") as archivo:
        for indice in range(1, cantidad_fragmentos):
            posicion_tentativa = indice * tamano_aproximado
            if posicion_tentativa >= tamano_archivo:
                posiciones_corte.append(tamano_archivo)
                continue
            archivo.seek(posicion_tentativa)
            archivo.readline()  # Avanza hasta terminar la línea actual para no partir un JSON a la mitad
            posiciones_corte.append(archivo.tell())

    posiciones_corte.append(tamano_archivo)

    return [
        (posiciones_corte[indice], posiciones_corte[indice + 1])
        for indice in range(cantidad_fragmentos)
    ]
