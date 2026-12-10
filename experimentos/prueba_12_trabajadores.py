"""
Prueba puntual de rendimiento con una cantidad específica de trabajadores (por defecto 12)
comparando Multiprocesamiento y MPI contra la referencia secuencial ya medida.
"""

import argparse
import csv
import statistics
from pathlib import Path

from ejecutores.multiprocesamiento import ejecutar_multiprocesamiento
from ejecutores.secuencial import ejecutar_secuencial
from experimentos.pruebas_rendimiento import (
    INSTANCIAS_PRINCIPALES,
    TAMANO_BLOQUE,
    ejecutar_subproceso_mpi,
    extraer_resumen_comparable,
    validar_equivalencia,
)


def cargar_promedios_secuenciales(ruta_csv_crudo: Path) -> dict[str, float]:
    """Lee el promedio secuencial ya medido en raw_benchmarks.csv para no repetir mediciones."""
    if not ruta_csv_crudo.exists():
        return {}
    tiempos_secuenciales = {}
    with open(ruta_csv_crudo, "r", encoding="utf-8") as archivo:
        for registro in csv.DictReader(archivo):
            if registro["strategy"] == "sequential":
                tiempos_secuenciales.setdefault(registro["instance"], []).append(
                    float(registro["total_time_s"])
                )
    return {
        instancia: statistics.mean(lista_tiempos)
        for instancia, lista_tiempos in tiempos_secuenciales.items()
    }


def principal():
    analizador_argumentos = argparse.ArgumentParser(
        description="Ejecuta una prueba puntual con N trabajadores (por defecto 12) para Multiprocesamiento y MPI."
    )
    analizador_argumentos.add_argument(
        "--carpeta-instancias",
        type=Path,
        default=Path("data/instances/toys_games"),
        help="Carpeta con las instancias JSONL a evaluar.",
    )
    analizador_argumentos.add_argument(
        "--carpeta-salida",
        type=Path,
        default=Path("results/toys_games"),
        help="Carpeta donde se guardarán los CSV de la prueba puntual.",
    )
    analizador_argumentos.add_argument(
        "--trabajadores",
        type=int,
        default=12,
        help="Cantidad de trabajadores / procesos MPI a evaluar.",
    )
    analizador_argumentos.add_argument(
        "--repeticiones",
        type=int,
        default=3,
        help="Número de repeticiones por estrategia.",
    )
    argumentos = analizador_argumentos.parse_args()

    argumentos.carpeta_salida.mkdir(parents=True, exist_ok=True)
    promedios_secuenciales = cargar_promedios_secuenciales(
        argumentos.carpeta_salida / "raw_benchmarks.csv"
    )

    filas_crudas = []
    filas_resumen = []

    for nombre_instancia, nombre_archivo in INSTANCIAS_PRINCIPALES:
        ruta_archivo = argumentos.carpeta_instancias / nombre_archivo
        if not ruta_archivo.exists():
            print(f"[AVISO] No existe {ruta_archivo}, omitiendo.")
            continue

        print(f"\n=== Instancia {nombre_instancia} | Prueba puntual trabajadores={argumentos.trabajadores} ===")
        resultado_secuencial, tiempos_secuencial = ejecutar_secuencial(
            ruta_archivo,
            tamano_bloque=TAMANO_BLOQUE,
        )
        resumen_referencia = extraer_resumen_comparable(resultado_secuencial)
        tiempo_referencia_secuencial = promedios_secuenciales.get(
            nombre_instancia,
            tiempos_secuencial["tiempo_total"],
        )

        # 1. Multiprocesamiento con N trabajadores
        tiempos_mp = []
        for repeticion in range(1, argumentos.repeticiones + 1):
            resultado_mp, tiempo_mp = ejecutar_multiprocesamiento(
                ruta_archivo,
                cantidad_trabajadores=argumentos.trabajadores,
                tamano_bloque=TAMANO_BLOQUE,
            )
            if repeticion == 1:
                validar_equivalencia(
                    resumen_referencia,
                    extraer_resumen_comparable(resultado_mp),
                    f"{nombre_instancia}-mp-w{argumentos.trabajadores}",
                )
            tiempos_mp.append(tiempo_mp["tiempo_total"])
            filas_crudas.append([
                nombre_instancia, "multiprocessing", argumentos.trabajadores, repeticion,
                round(tiempo_mp["tiempo_lectura"], 6),
                round(tiempo_mp["tiempo_computo_y_comunicacion"], 6),
                round(tiempo_mp["tiempo_total"], 6),
            ])
            print(
                f"  [multiprocesamiento | w={argumentos.trabajadores} | rep={repeticion}] "
                f"total={tiempo_mp['tiempo_total']:.3f}s (lectura={tiempo_mp['tiempo_lectura']:.3f}s)"
            )

        # 2. MPI con N procesos
        tiempos_mpi = []
        for repeticion in range(1, argumentos.repeticiones + 1):
            salida_mpi = ejecutar_subproceso_mpi(
                ruta_archivo,
                cantidad_procesos=argumentos.trabajadores,
                tamano_bloque=TAMANO_BLOQUE,
            )
            if repeticion == 1:
                validar_equivalencia(
                    resumen_referencia,
                    salida_mpi,
                    f"{nombre_instancia}-mpi-r{argumentos.trabajadores}",
                )
            tiempo_mpi = salida_mpi["tiempos"]
            tiempos_mpi.append(tiempo_mpi["tiempo_total"])
            filas_crudas.append([
                nombre_instancia, "mpi", argumentos.trabajadores, repeticion,
                round(tiempo_mpi["tiempo_lectura"], 6),
                round(tiempo_mpi["tiempo_computo_y_comunicacion"], 6),
                round(tiempo_mpi["tiempo_total"], 6),
            ])
            print(
                f"  [mpi | p={argumentos.trabajadores} | rep={repeticion}] "
                f"total={tiempo_mpi['tiempo_total']:.3f}s (lectura={tiempo_mpi['tiempo_lectura']:.3f}s)"
            )

        for estrategia, lista_tiempos in [("multiprocessing", tiempos_mp), ("mpi", tiempos_mpi)]:
            tiempo_promedio = statistics.mean(lista_tiempos)
            desviacion_estandar = (
                statistics.stdev(lista_tiempos) if len(lista_tiempos) > 1 else 0.0
            )
            aceleracion = (
                tiempo_referencia_secuencial / tiempo_promedio if tiempo_promedio > 0 else 0.0
            )
            eficiencia = aceleracion / argumentos.trabajadores
            filas_resumen.append([
                nombre_instancia, estrategia, argumentos.trabajadores,
                round(tiempo_promedio, 4), round(desviacion_estandar, 4),
                round(aceleracion, 4), round(eficiencia, 4),
            ])

    ruta_crudo = argumentos.carpeta_salida / f"raw_benchmarks_w{argumentos.trabajadores}.csv"
    with open(ruta_crudo, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow([
            "instance", "strategy", "workers", "repetition",
            "io_time_s", "compute_comm_time_s", "total_time_s",
        ])
        escritor.writerows(filas_crudas)

    ruta_resumen = argumentos.carpeta_salida / f"summary_benchmarks_w{argumentos.trabajadores}.csv"
    with open(ruta_resumen, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow([
            "instance", "strategy", "workers",
            "mean_total_s", "std_total_s", "speedup", "efficiency",
        ])
        escritor.writerows(filas_resumen)

    print(f"\nGuardado aparte en {ruta_crudo} y {ruta_resumen}.")


if __name__ == "__main__":
    principal()
