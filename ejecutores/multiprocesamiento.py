"""Ejecutor paralelo en memoria compartida utilizando multiprocessing.Pool."""

import gc
import time
from multiprocessing import Pool
from pathlib import Path
from nucleo.agregador import combinar_resultados, crear_resultado_vacio
from nucleo.analizador import analizar_bloque
from nucleo.particionador import (
    calcular_fragmentos_en_bytes,
    cargar_json_linea,
    detectar_categoria,
)


def _procesar_rango_bytes(
    parametros: tuple[Path, int, int, int, str],
) -> tuple[dict, float, float]:
    """
    Función ejecutada por cada proceso trabajador: lee únicamente su segmento
    de bytes asignado, analiza bloques de reseñas y devuelve el resultado local
    junto con sus tiempos de lectura y cómputo.
    """
    ruta_archivo, byte_inicio, byte_fin, tamano_bloque, categoria = parametros
    acumulador_local = crear_resultado_vacio(categoria)
    if byte_inicio >= byte_fin:
        return acumulador_local, 0.0, 0.0

    tiempo_lectura = 0.0
    tiempo_computo = 0.0

    with open(ruta_archivo, "rb") as archivo:
        archivo.seek(byte_inicio)
        while archivo.tell() < byte_fin:
            inicio_lectura = time.perf_counter()
            bloque_resenas = []
            while len(bloque_resenas) < tamano_bloque and archivo.tell() < byte_fin:
                linea_bytes = archivo.readline()
                if not linea_bytes:
                    break
                bloque_resenas.append(cargar_json_linea(linea_bytes))
            tiempo_lectura += time.perf_counter() - inicio_lectura

            if bloque_resenas:
                inicio_computo = time.perf_counter()
                resultado_parcial = analizar_bloque(bloque_resenas, categoria=categoria)
                combinar_resultados(acumulador_local, resultado_parcial)
                tiempo_computo += time.perf_counter() - inicio_computo
                del bloque_resenas, resultado_parcial

    return acumulador_local, tiempo_lectura, tiempo_computo


def ejecutar_multiprocesamiento(
    ruta_archivo: str | Path,
    cantidad_trabajadores: int = 4,
    tamano_bloque: int = 10_000,
) -> tuple[dict, dict]:
    """
    Divide el archivo en fragmentos de bytes y los procesa en paralelo usando un
    grupo (Pool) de procesos trabajadores.
    """
    ruta_archivo = Path(ruta_archivo)
    inicio_total = time.perf_counter()

    inicio_preparacion = time.perf_counter()
    categoria = detectar_categoria(ruta_archivo)
    acumulador_global = crear_resultado_vacio(categoria)
    cantidad_tareas = cantidad_trabajadores * 4
    rangos_bytes = calcular_fragmentos_en_bytes(ruta_archivo, cantidad_tareas)
    lista_tareas = [
        (ruta_archivo, byte_inicio, byte_fin, tamano_bloque, categoria)
        for byte_inicio, byte_fin in rangos_bytes
    ]
    grupo_procesos = Pool(processes=cantidad_trabajadores)
    tiempo_inicializacion = time.perf_counter() - inicio_preparacion

    tiempos_lectura_trabajadores = []
    tiempos_computo_trabajadores = []
    tiempo_agregacion = 0.0

    try:
        for resultado_parcial, lectura_worker, computo_worker in grupo_procesos.imap_unordered(
            _procesar_rango_bytes,
            lista_tareas,
            chunksize=1,
        ):
            inicio_agregacion = time.perf_counter()
            combinar_resultados(acumulador_global, resultado_parcial)
            tiempo_agregacion += time.perf_counter() - inicio_agregacion
            tiempos_lectura_trabajadores.append(lectura_worker)
            tiempos_computo_trabajadores.append(computo_worker)
            del resultado_parcial
    finally:
        grupo_procesos.close()
        grupo_procesos.join()

    gc.collect()
    tiempo_total = time.perf_counter() - inicio_total
    lectura_promedio = (
        sum(tiempos_lectura_trabajadores) / cantidad_trabajadores
        if cantidad_trabajadores > 0
        else 0.0
    )
    computo_promedio = (
        sum(tiempos_computo_trabajadores) / cantidad_trabajadores
        if cantidad_trabajadores > 0
        else 0.0
    )
    tiempo_comunicacion_agregacion = max(
        0.0,
        tiempo_total - tiempo_inicializacion - lectura_promedio - computo_promedio,
    )

    tiempos = {
        "estrategia": "multiprocessing",
        "trabajadores": cantidad_trabajadores,
        "tiempo_inicializacion": tiempo_inicializacion,
        "tiempo_lectura": lectura_promedio,
        "tiempo_computo": computo_promedio,
        "tiempo_comunicacion_agregacion": tiempo_comunicacion_agregacion,
        "tiempo_escritura": 0.0,
        "tiempo_computo_y_comunicacion": max(0.0, tiempo_total - lectura_promedio),
        "tiempo_total": tiempo_total,
    }
    return acumulador_global, tiempos
