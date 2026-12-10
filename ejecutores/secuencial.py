"""Ejecutor secuencial de referencia (un solo proceso)."""

import time
from pathlib import Path
from nucleo.agregador import combinar_resultados, crear_resultado_vacio
from nucleo.analizador import analizar_bloque
from nucleo.particionador import cargar_json_linea, detectar_categoria


def iterar_bloques_resenas(ruta_archivo: Path, tamano_bloque: int):
    """Lee un archivo JSONL en binario y entrega bloques de `tamano_bloque` reseñas."""
    bloque_actual = []
    with open(ruta_archivo, "rb") as archivo:
        for linea in archivo:
            bloque_actual.append(cargar_json_linea(linea))
            if len(bloque_actual) == tamano_bloque:
                yield bloque_actual
                bloque_actual = []
    if bloque_actual:
        yield bloque_actual


def ejecutar_secuencial(
    ruta_archivo: str | Path,
    tamano_bloque: int = 10_000,
) -> tuple[dict, dict]:
    """
    Ejecuta el análisis completo de reseñas de forma secuencial y mide el tiempo
    de cada fase (inicialización, lectura, cómputo y agregación).
    """
    ruta_archivo = Path(ruta_archivo)
    inicio_total = time.perf_counter()

    inicio_preparacion = time.perf_counter()
    categoria = detectar_categoria(ruta_archivo)
    acumulador_global = crear_resultado_vacio(categoria)
    tiempo_inicializacion = time.perf_counter() - inicio_preparacion

    tiempo_lectura = 0.0
    tiempo_computo = 0.0
    tiempo_agregacion = 0.0

    lector_bloques = iterar_bloques_resenas(ruta_archivo, tamano_bloque)
    while True:
        inicio_lectura = time.perf_counter()
        try:
            bloque_resenas = next(lector_bloques)
        except StopIteration:
            tiempo_lectura += time.perf_counter() - inicio_lectura
            break
        tiempo_lectura += time.perf_counter() - inicio_lectura

        inicio_computo = time.perf_counter()
        resultado_parcial = analizar_bloque(bloque_resenas, categoria=categoria)
        tiempo_computo += time.perf_counter() - inicio_computo

        inicio_agregacion = time.perf_counter()
        combinar_resultados(acumulador_global, resultado_parcial)
        tiempo_agregacion += time.perf_counter() - inicio_agregacion

    tiempo_total = time.perf_counter() - inicio_total
    tiempos = {
        "estrategia": "sequential",
        "trabajadores": 1,
        "tiempo_inicializacion": tiempo_inicializacion,
        "tiempo_lectura": tiempo_lectura,
        "tiempo_computo": tiempo_computo,
        "tiempo_comunicacion_agregacion": tiempo_agregacion,
        "tiempo_escritura": 0.0,
        "tiempo_computo_y_comunicacion": tiempo_computo + tiempo_agregacion,
        "tiempo_total": tiempo_total,
    }
    return acumulador_global, tiempos
