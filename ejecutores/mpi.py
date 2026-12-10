"""Ejecutor paralelo distribuido mediante paso de mensajes con MPI (mpi4py)."""

import argparse
import gc
import json
import time
from pathlib import Path
import numpy as np
from mpi4py import MPI
from nucleo.agregador import combinar_resultados, crear_resultado_vacio
from nucleo.analizador import analizar_bloque
from nucleo.particionador import (
    calcular_fragmentos_en_bytes,
    cargar_json_linea,
    detectar_categoria,
)


def _combinar_cargas_lexicas(destino: dict, origen: dict) -> dict:
    """Combina los contadores léxicos, aspectos y tendencias de `origen` dentro de `destino`."""
    destino["unigramas"].update(origen["unigramas"])
    destino["bigramas"].update(origen["bigramas"])
    destino["trigramas"].update(origen["trigramas"])

    for aspecto, conteos in origen["sentimientos_por_aspecto"].items():
        if aspecto not in destino["sentimientos_por_aspecto"]:
            destino["sentimientos_por_aspecto"][aspecto] = [0, 0, 0]
        for indice_sentimiento in range(3):
            destino["sentimientos_por_aspecto"][aspecto][indice_sentimiento] += (
                conteos[indice_sentimiento]
            )

    for periodo, datos_periodo in origen["tendencias"].items():
        if periodo not in destino["tendencias"]:
            destino["tendencias"][periodo] = {
                "sentimientos": [0, 0, 0],
                "aspectos": datos_periodo["aspectos"].copy(),
            }
        else:
            destino["tendencias"][periodo]["aspectos"].update(datos_periodo["aspectos"])
        for indice_sentimiento in range(3):
            destino["tendencias"][periodo]["sentimientos"][indice_sentimiento] += (
                datos_periodo["sentimientos"][indice_sentimiento]
            )

    return destino


def _reducir_en_arbol_mpi(comunicador, carga_local: dict, rango_proceso: int, total_procesos: int) -> dict:
    """
    Realiza una reducción en árbol binario hacia el proceso 0: en cada ronda,
    la mitad de los procesos activos envía su carga y la otra mitad la combina en paralelo.
    """
    paso = 1
    while paso < total_procesos:
        if rango_proceso % (2 * paso) == 0:
            emisor = rango_proceso + paso
            if emisor < total_procesos:
                carga_recibida = comunicador.recv(source=emisor, tag=paso)
                _combinar_cargas_lexicas(carga_local, carga_recibida)
                del carga_recibida
        elif rango_proceso % paso == 0:
            receptor = rango_proceso - paso
            comunicador.send(carga_local, dest=receptor, tag=paso)
            break
        paso *= 2
    return carga_local


def ejecutar_mpi(ruta_archivo: str | Path, tamano_bloque: int = 10_000):
    """
    Reparte el archivo JSONL en rangos de bytes entre todos los procesos MPI,
    procesa cada segmento de forma independiente y reduce los resultados hacia el proceso 0.
    """
    comunicador = MPI.COMM_WORLD
    rango_proceso = comunicador.Get_rank()
    total_procesos = comunicador.Get_size()

    ruta_archivo = Path(ruta_archivo)
    comunicador.Barrier()
    inicio_total = time.perf_counter()

    # Fase de inicialización: el proceso 0 detecta la categoría y calcula las particiones
    inicio_preparacion = time.perf_counter()
    categoria = None
    rangos_bytes = None
    if rango_proceso == 0:
        categoria = detectar_categoria(ruta_archivo)
        rangos_bytes = calcular_fragmentos_en_bytes(ruta_archivo, total_procesos)

    categoria = comunicador.bcast(categoria, root=0)
    mi_inicio, mi_fin = comunicador.scatter(rangos_bytes, root=0)
    tiempo_inicializacion = time.perf_counter() - inicio_preparacion

    acumulador_local = crear_resultado_vacio(categoria)
    tiempo_lectura = 0.0
    tiempo_computo = 0.0

    # Lectura y análisis del rango asignado a este proceso
    if mi_inicio < mi_fin:
        with open(ruta_archivo, "rb") as archivo:
            archivo.seek(mi_inicio)
            while archivo.tell() < mi_fin:
                inicio_lectura = time.perf_counter()
                bloque_resenas = []
                while len(bloque_resenas) < tamano_bloque and archivo.tell() < mi_fin:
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

    # Reducción numérica directa (MPI.SUM) para totales, sentimientos y matriz de confusión
    escalares_locales = np.array(
        [acumulador_local["total_resenas"]] + acumulador_local["conteo_sentimientos"],
        dtype=np.int64,
    )
    escalares_globales = np.zeros_like(escalares_locales) if rango_proceso == 0 else None
    comunicador.Reduce(escalares_locales, escalares_globales, op=MPI.SUM, root=0)

    matriz_local = np.array(acumulador_local["matriz_confusion"], dtype=np.int64)
    matriz_global = np.zeros_like(matriz_local) if rango_proceso == 0 else None
    comunicador.Reduce(matriz_local, matriz_global, op=MPI.SUM, root=0)

    # Reducción distribuida en árbol binario de estructuras léxicas hacia el proceso 0
    carga_lexica = {
        "unigramas": acumulador_local["unigramas"],
        "bigramas": acumulador_local["bigramas"],
        "trigramas": acumulador_local["trigramas"],
        "sentimientos_por_aspecto": acumulador_local["sentimientos_por_aspecto"],
        "tendencias": acumulador_local["tendencias"],
    }
    carga_reducida = _reducir_en_arbol_mpi(
        comunicador,
        carga_lexica,
        rango_proceso,
        total_procesos,
    )
    max_tiempo_inicializacion = comunicador.reduce(tiempo_inicializacion, op=MPI.MAX, root=0)
    max_tiempo_lectura = comunicador.reduce(tiempo_lectura, op=MPI.MAX, root=0)
    max_tiempo_computo = comunicador.reduce(tiempo_computo, op=MPI.MAX, root=0)

    if rango_proceso == 0:
        acumulador_global = crear_resultado_vacio(categoria)
        acumulador_global["total_resenas"] = int(escalares_globales[0])
        acumulador_global["conteo_sentimientos"] = escalares_globales[1:4].tolist()
        acumulador_global["matriz_confusion"] = matriz_global.tolist()
        acumulador_global["unigramas"] = carga_reducida["unigramas"]
        acumulador_global["bigramas"] = carga_reducida["bigramas"]
        acumulador_global["trigramas"] = carga_reducida["trigramas"]
        acumulador_global["sentimientos_por_aspecto"] = carga_reducida["sentimientos_por_aspecto"]
        acumulador_global["tendencias"] = carga_reducida["tendencias"]

        del carga_reducida, carga_lexica, acumulador_local
        gc.collect()
    else:
        del carga_lexica, acumulador_local
        gc.collect()

    comunicador.Barrier()
    tiempo_total = time.perf_counter() - inicio_total

    if rango_proceso == 0:
        tiempos = {
            "estrategia": "mpi",
            "trabajadores": total_procesos,
            "tiempo_inicializacion": float(max_tiempo_inicializacion),
            "tiempo_lectura": float(max_tiempo_lectura),
            "tiempo_computo": float(max_tiempo_computo),
            "tiempo_comunicacion_agregacion": max(
                0.0,
                tiempo_total
                - float(max_tiempo_inicializacion)
                - float(max_tiempo_lectura)
                - float(max_tiempo_computo),
            ),
            "tiempo_escritura": 0.0,
            "tiempo_computo_y_comunicacion": max(0.0, tiempo_total - float(max_tiempo_lectura)),
            "tiempo_total": tiempo_total,
        }
        return acumulador_global, tiempos

    return None, None


if __name__ == "__main__":
    analizador_argumentos = argparse.ArgumentParser(
        description="Ejecuta el analizador paralelo de opiniones usando MPI (mpi4py)."
    )
    analizador_argumentos.add_argument(
        "--archivo",
        default="data/instances/toys_games/I1_50k.jsonl",
        help="Ruta del archivo JSONL con las reseñas a analizar.",
    )
    analizador_argumentos.add_argument(
        "--tamano-bloque",
        type=int,
        default=10_000,
        help="Cantidad de reseñas leídas por bloque en cada proceso.",
    )
    analizador_argumentos.add_argument(
        "--salida-json",
        default="",
        help="Ruta opcional para guardar un resumen serializable en formato JSON.",
    )
    argumentos = analizador_argumentos.parse_args()

    resultado, tiempos = ejecutar_mpi(
        argumentos.archivo,
        tamano_bloque=argumentos.tamano_bloque,
    )
    if MPI.COMM_WORLD.Get_rank() == 0:
        print(f"Total procesadas: {resultado['total_resenas']:,}")
        print(f"Sentimientos [Neg, Neu, Pos]: {resultado['conteo_sentimientos']}")
        print(f"Tiempos (s): {tiempos}")
        if argumentos.salida_json:
            resumen_serializable = {
                "tiempos": tiempos,
                "total_resenas": resultado["total_resenas"],
                "conteo_sentimientos": resultado["conteo_sentimientos"],
                "matriz_confusion": resultado["matriz_confusion"],
                "principales_unigramas": resultado["unigramas"].most_common(50),
                "principales_bigramas": resultado["bigramas"].most_common(50),
                "principales_trigramas": resultado["trigramas"].most_common(50),
                "sentimientos_por_aspecto": resultado["sentimientos_por_aspecto"],
                "cantidad_periodos_tendencia": len(resultado["tendencias"]),
            }
            with open(argumentos.salida_json, "w", encoding="utf-8") as archivo_salida:
                json.dump(resumen_serializable, archivo_salida, ensure_ascii=False, indent=2)
