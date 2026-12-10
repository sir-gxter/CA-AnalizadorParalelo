"""Genera las instancias limpias en formato JSONL a partir de los archivos comprimidos crudos."""

import gzip
import json
from pathlib import Path

# Lista de conjuntos de datos: (nombre_categoria, archivo_comprimido_origen, carpeta_destino)
CONJUNTOS_DATOS = [
    ("Home_and_Kitchen", Path("data/raw/Home_and_Kitchen.jsonl.gz"), Path("data/instances/home_kitchen")),
    ("Toys_and_Games", Path("data/raw/Toys_and_Games.jsonl.gz"), Path("data/instances/toys_games")),
]

# Tamaños de instancia a generar (nombre de archivo -> número máximo de reseñas)
INSTANCIAS = {
    "I1_50k.jsonl": 50_000,
    "I2_250k.jsonl": 250_000,
    "I3_1M.jsonl": 1_000_000,
    "I4_5M.jsonl": 5_000_000,
}


def normalizar_marca_tiempo(marca_tiempo):
    """Convierte una marca de tiempo (en segundos o milisegundos) a entero en segundos UTC."""
    if marca_tiempo is None:
        return None
    try:
        marca_entera = int(marca_tiempo)
    except (ValueError, TypeError):
        return None
    # Si viene en milisegundos (más de 10 dígitos), la convertimos a segundos
    if marca_entera > 10_000_000_000:
        marca_entera //= 1000
    return marca_entera


def construir_instancias(nombre_categoria: str, archivo_crudo: Path, carpeta_salida: Path):
    """Lee el archivo .jsonl.gz original, limpia los registros y escribe las 4 instancias."""
    if not archivo_crudo.exists():
        raise FileNotFoundError(f"No se encontró {archivo_crudo}. Muévelo a data/raw/ primero.")

    print(f"\n=== Generando instancias para {nombre_categoria} ===")
    carpeta_salida.mkdir(parents=True, exist_ok=True)
    maximo_requerido = max(INSTANCIAS.values())

    escritores = {
        nombre_archivo: (limite_resenas, open(carpeta_salida / nombre_archivo, "w", encoding="utf-8"))
        for nombre_archivo, limite_resenas in INSTANCIAS.items()
    }

    resenas_escritas = 0
    try:
        with gzip.open(archivo_crudo, "rt", encoding="utf-8") as archivo_origen:
            for linea in archivo_origen:
                if resenas_escritas >= maximo_requerido:
                    break

                registro_crudo = json.loads(linea)
                texto = registro_crudo.get("text")
                calificacion = registro_crudo.get("rating")
                marca_tiempo = normalizar_marca_tiempo(
                    registro_crudo.get("timestamp") or registro_crudo.get("sort_timestamp")
                )

                if not texto or not isinstance(texto, str) or calificacion is None or marca_tiempo is None:
                    continue

                # Los nombres de campo del JSONL se mantienen en inglés por compatibilidad con el dataset
                registro_limpio = {
                    "text": texto,
                    "rating": float(calificacion),
                    "timestamp": marca_tiempo,
                    "asin": registro_crudo.get("asin", ""),
                    "parent_asin": registro_crudo.get("parent_asin", ""),
                    "category": nombre_categoria,
                }
                linea_serializada = json.dumps(registro_limpio, ensure_ascii=False) + "\n"

                resenas_escritas += 1
                for limite_resenas, archivo_destino in escritores.values():
                    if resenas_escritas <= limite_resenas:
                        archivo_destino.write(linea_serializada)

                if resenas_escritas % 1_000_000 == 0:
                    print(f"[{nombre_categoria}] Procesados {resenas_escritas:,} registros...")
    finally:
        for _, archivo_destino in escritores.values():
            archivo_destino.close()

    print(f"Listo: {resenas_escritas:,} registros guardados en {carpeta_salida}/")


if __name__ == "__main__":
    for nombre_categoria, archivo_crudo, carpeta_salida in CONJUNTOS_DATOS:
        construir_instancias(nombre_categoria, archivo_crudo, carpeta_salida)
