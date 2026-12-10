"""
Ejecuta el banco completo de pruebas de rendimiento (secuencial, multiprocesamiento y MPI),
verifica equivalencia funcional exacta entre estrategias y guarda los CSV y el reporte JSON.
"""

import argparse
import csv
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ejecutores.multiprocesamiento import ejecutar_multiprocesamiento
from ejecutores.secuencial import ejecutar_secuencial

INSTANCIAS_PRINCIPALES = [
    ("I1_50k", "I1_50k.jsonl"),
    ("I2_250k", "I2_250k.jsonl"),
    ("I3_1M", "I3_1M.jsonl"),
]
INSTANCIA_I4 = ("I4_5M", "I4_5M.jsonl")

CANTIDADES_TRABAJADORES = [1, 2, 4, 8]
REPETICIONES_POR_DEFECTO = 3
TAMANO_BLOQUE = 10_000


def calcular_metricas_clasificador(matriz_confusion: list[list[int]]) -> dict:
    """Calcula exactitud (accuracy), precisión, sensibilidad (recall) y F1 por clase desde la matriz 3x3."""
    clases = ["Negativa", "Neutral", "Positiva"]
    total_muestras = sum(sum(fila) for fila in matriz_confusion)
    aciertos_totales = sum(matriz_confusion[indice][indice] for indice in range(3))
    exactitud = aciertos_totales / total_muestras if total_muestras else 0.0

    metricas_por_clase = {}
    for indice, nombre_clase in enumerate(clases):
        verdaderos_positivos = matriz_confusion[indice][indice]
        falsos_positivos = sum(
            matriz_confusion[fila][indice] for fila in range(3) if fila != indice
        )
        falsos_negativos = sum(
            matriz_confusion[indice][columna] for columna in range(3) if columna != indice
        )
        precision = (
            verdaderos_positivos / (verdaderos_positivos + falsos_positivos)
            if (verdaderos_positivos + falsos_positivos)
            else 0.0
        )
        sensibilidad = (
            verdaderos_positivos / (verdaderos_positivos + falsos_negativos)
            if (verdaderos_positivos + falsos_negativos)
            else 0.0
        )
        puntaje_f1 = (
            (2 * precision * sensibilidad / (precision + sensibilidad))
            if (precision + sensibilidad)
            else 0.0
        )
        # Claves de salida conservadas por compatibilidad con analysis_report.json
        metricas_por_clase[nombre_clase] = {
            "precision": round(precision, 4),
            "recall": round(sensibilidad, 4),
            "f1": round(puntaje_f1, 4),
            "support": sum(matriz_confusion[indice]),
        }
    return {"accuracy": round(exactitud, 4), "per_class": metricas_por_clase}


def _ordenar_ngramas(elementos: list) -> list:
    """Ordena n-gramas por frecuencia descendente y luego alfabéticamente para desempatar."""
    return sorted(elementos, key=lambda par: (-par[1], par[0]))


def extraer_resumen_comparable(resultado: dict) -> dict:
    """Extrae un subconjunto determinista del resultado para validar equivalencia entre estrategias."""
    return {
        "total_resenas": resultado["total_resenas"],
        "conteo_sentimientos": resultado["conteo_sentimientos"],
        "matriz_confusion": resultado["matriz_confusion"],
        "principales_unigramas": _ordenar_ngramas(
            [list(elemento) for elemento in resultado["unigramas"].most_common(20)]
        ),
        "principales_bigramas": _ordenar_ngramas(
            [[list(elemento[0]), elemento[1]] for elemento in resultado["bigramas"].most_common(20)]
        ),
        "principales_trigramas": _ordenar_ngramas(
            [[list(elemento[0]), elemento[1]] for elemento in resultado["trigramas"].most_common(20)]
        ),
        "sentimientos_por_aspecto": resultado["sentimientos_por_aspecto"],
        "cantidad_periodos_tendencia": len(resultado["tendencias"]),
    }


def validar_equivalencia(resumen_referencia: dict, resumen_candidato: dict, etiqueta: str):
    """Comprueba que una ejecución paralela produjo exactamente los mismos resultados que la secuencial."""
    campos_a_validar = [
        "total_resenas",
        "conteo_sentimientos",
        "matriz_confusion",
        "principales_unigramas",
        "principales_bigramas",
        "principales_trigramas",
        "sentimientos_por_aspecto",
        "cantidad_periodos_tendencia",
    ]
    for campo in campos_a_validar:
        if resumen_referencia[campo] != resumen_candidato[campo]:
            raise AssertionError(
                f"Discrepancia funcional en [{etiqueta}] campo '{campo}':\n"
                f"  Referencia: {resumen_referencia[campo]}\n"
                f"  Obtenido:   {resumen_candidato[campo]}"
            )


def ejecutar_subproceso_mpi(
    ruta_archivo: Path,
    cantidad_procesos: int,
    tamano_bloque: int,
) -> dict:
    """Lanza el ejecutor MPI en un subproceso con `mpiexec` y devuelve su resumen JSON."""
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as archivo_temporal:
        ruta_temporal = Path(archivo_temporal.name)
    try:
        comando = [
            "mpiexec",
            "-n",
            str(cantidad_procesos),
            sys.executable,
            "-m",
            "ejecutores.mpi",
            "--archivo",
            str(ruta_archivo),
            "--tamano-bloque",
            str(tamano_bloque),
            "--salida-json",
            str(ruta_temporal),
        ]
        subprocess.run(comando, check=True, stdout=subprocess.DEVNULL)
        with open(ruta_temporal, "r", encoding="utf-8") as archivo:
            datos_mpi = json.load(archivo)
        datos_mpi["principales_unigramas"] = _ordenar_ngramas(datos_mpi["principales_unigramas"][:20])
        datos_mpi["principales_bigramas"] = _ordenar_ngramas(datos_mpi["principales_bigramas"][:20])
        datos_mpi["principales_trigramas"] = _ordenar_ngramas(datos_mpi["principales_trigramas"][:20])
        return datos_mpi
    finally:
        if ruta_temporal.exists():
            ruta_temporal.unlink()


def medir_tiempo_escritura(objeto_reporte: dict, ruta_destino: Path) -> float:
    """Mide cuánto tarda escribir el reporte JSON en disco."""
    inicio_escritura = time.perf_counter()
    with open(ruta_destino, "w", encoding="utf-8") as archivo:
        json.dump(objeto_reporte, archivo, ensure_ascii=False, indent=2)
    return time.perf_counter() - inicio_escritura


def principal():
    analizador_argumentos = argparse.ArgumentParser(
        description="Ejecuta pruebas de rendimiento (secuencial, multiprocesamiento y MPI) y genera reportes."
    )
    analizador_argumentos.add_argument(
        "--carpeta-instancias",
        type=Path,
        default=Path("data/instances/home_kitchen"),
        help="Carpeta que contiene los archivos JSONL de las instancias.",
    )
    analizador_argumentos.add_argument(
        "--carpeta-salida",
        type=Path,
        default=Path("results/home_kitchen"),
        help="Carpeta donde se guardarán los CSV y el reporte JSON.",
    )
    analizador_argumentos.add_argument(
        "--incluir-i4",
        action="store_true",
        help="Incluir también la instancia I4 (5 millones de reseñas).",
    )
    analizador_argumentos.add_argument(
        "--repeticiones",
        type=int,
        default=REPETICIONES_POR_DEFECTO,
        help="Número de repeticiones por configuración.",
    )
    argumentos = analizador_argumentos.parse_args()

    especificaciones_instancias = list(INSTANCIAS_PRINCIPALES)
    if argumentos.incluir_i4:
        especificaciones_instancias.append(INSTANCIA_I4)

    instancias = [
        (nombre_instancia, argumentos.carpeta_instancias / nombre_archivo)
        for nombre_instancia, nombre_archivo in especificaciones_instancias
    ]

    argumentos.carpeta_salida.mkdir(parents=True, exist_ok=True)
    ruta_csv_crudo = argumentos.carpeta_salida / "raw_benchmarks.csv"
    ruta_csv_resumen = argumentos.carpeta_salida / "summary_benchmarks.csv"
    ruta_reporte_json = argumentos.carpeta_salida / "analysis_report.json"

    filas_crudas = []
    reportes_analisis = {}

    for nombre_instancia, ruta_archivo in instancias:
        if not ruta_archivo.exists():
            print(f"[AVISO] No existe {ruta_archivo}, omitiendo.")
            continue

        print(f"\n=== Instancia {nombre_instancia} ({ruta_archivo}) ===")
        resumen_referencia = None

        # 1. Ejecución secuencial (referencia)
        for repeticion in range(1, argumentos.repeticiones + 1):
            resultado, tiempos = ejecutar_secuencial(ruta_archivo, tamano_bloque=TAMANO_BLOQUE)
            if resumen_referencia is None:
                resumen_referencia = extraer_resumen_comparable(resultado)
                tendencias_ordenadas = sorted(resultado["tendencias"].items())
                # Claves de salida conservadas por compatibilidad con results/*/analysis_report.json
                reportes_analisis[nombre_instancia] = {
                    "category": resultado.get("categoria", ""),
                    "total_reviews": resultado["total_resenas"],
                    "sentiment_counts": resultado["conteo_sentimientos"],
                    "confusion_matrix": resultado["matriz_confusion"],
                    "classifier_metrics": calcular_metricas_clasificador(resultado["matriz_confusion"]),
                    "top_20_unigrams": resultado["unigramas"].most_common(20),
                    "top_20_bigrams": [
                        (" ".join(claves), conteo)
                        for claves, conteo in resultado["bigramas"].most_common(20)
                    ],
                    "top_20_trigrams": [
                        (" ".join(claves), conteo)
                        for claves, conteo in resultado["trigramas"].most_common(20)
                    ],
                    "aspect_sentiments": resultado["sentimientos_por_aspecto"],
                    "trends_sample_last_12": [
                        {
                            "period": periodo,
                            "sentiments": datos_periodo["sentimientos"],
                            "top_aspects": datos_periodo["aspectos"].most_common(3),
                        }
                        for periodo, datos_periodo in tendencias_ordenadas[-12:]
                    ],
                }
            tiempo_escritura = medir_tiempo_escritura(
                reportes_analisis[nombre_instancia],
                ruta_reporte_json,
            )
            filas_crudas.append([
                nombre_instancia, "sequential", 1, repeticion,
                round(tiempos["tiempo_inicializacion"], 6),
                round(tiempos["tiempo_lectura"], 6),
                round(tiempos["tiempo_computo"], 6),
                round(tiempos["tiempo_comunicacion_agregacion"], 6),
                round(tiempo_escritura, 6),
                round(tiempos["tiempo_computo_y_comunicacion"], 6),
                round(tiempos["tiempo_total"] + tiempo_escritura, 6),
            ])
            print(
                f"  [secuencial | w=1 | rep={repeticion}] "
                f"total={tiempos['tiempo_total'] + tiempo_escritura:.3f}s "
                f"(lectura={tiempos['tiempo_lectura']:.3f}s)"
            )

        # 2. Ejecución con multiprocesamiento (1, 2, 4, 8 trabajadores)
        for trabajadores in CANTIDADES_TRABAJADORES:
            for repeticion in range(1, argumentos.repeticiones + 1):
                resultado, tiempos = ejecutar_multiprocesamiento(
                    ruta_archivo,
                    cantidad_trabajadores=trabajadores,
                    tamano_bloque=TAMANO_BLOQUE,
                )
                if repeticion == 1:
                    validar_equivalencia(
                        resumen_referencia,
                        extraer_resumen_comparable(resultado),
                        f"{nombre_instancia}-mp-w{trabajadores}",
                    )
                tiempo_escritura = medir_tiempo_escritura(
                    reportes_analisis[nombre_instancia],
                    ruta_reporte_json,
                )
                filas_crudas.append([
                    nombre_instancia, "multiprocessing", trabajadores, repeticion,
                    round(tiempos["tiempo_inicializacion"], 6),
                    round(tiempos["tiempo_lectura"], 6),
                    round(tiempos["tiempo_computo"], 6),
                    round(tiempos["tiempo_comunicacion_agregacion"], 6),
                    round(tiempo_escritura, 6),
                    round(tiempos["tiempo_computo_y_comunicacion"], 6),
                    round(tiempos["tiempo_total"] + tiempo_escritura, 6),
                ])
                print(
                    f"  [multiprocesamiento | w={trabajadores} | rep={repeticion}] "
                    f"total={tiempos['tiempo_total'] + tiempo_escritura:.3f}s "
                    f"(lectura={tiempos['tiempo_lectura']:.3f}s)"
                )

        # 3. Ejecución con MPI (1, 2, 4, 8 procesos)
        for procesos in CANTIDADES_TRABAJADORES:
            for repeticion in range(1, argumentos.repeticiones + 1):
                salida_mpi = ejecutar_subproceso_mpi(
                    ruta_archivo,
                    cantidad_procesos=procesos,
                    tamano_bloque=TAMANO_BLOQUE,
                )
                if repeticion == 1:
                    validar_equivalencia(
                        resumen_referencia,
                        salida_mpi,
                        f"{nombre_instancia}-mpi-r{procesos}",
                    )
                tiempos = salida_mpi["tiempos"]
                tiempo_escritura = medir_tiempo_escritura(
                    reportes_analisis[nombre_instancia],
                    ruta_reporte_json,
                )
                filas_crudas.append([
                    nombre_instancia, "mpi", procesos, repeticion,
                    round(tiempos["tiempo_inicializacion"], 6),
                    round(tiempos["tiempo_lectura"], 6),
                    round(tiempos["tiempo_computo"], 6),
                    round(tiempos["tiempo_comunicacion_agregacion"], 6),
                    round(tiempo_escritura, 6),
                    round(tiempos["tiempo_computo_y_comunicacion"], 6),
                    round(tiempos["tiempo_total"] + tiempo_escritura, 6),
                ])
                print(
                    f"  [mpi | p={procesos} | rep={repeticion}] "
                    f"total={tiempos['tiempo_total'] + tiempo_escritura:.3f}s "
                    f"(lectura={tiempos['tiempo_lectura']:.3f}s)"
                )

    # Escritura del CSV detallado (encabezados conservados por compatibilidad con graficar_resultados.py)
    with open(ruta_csv_crudo, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow([
            "instance", "strategy", "workers", "repetition",
            "init_time_s", "io_time_s", "compute_time_s", "comm_agg_time_s", "write_time_s",
            "compute_comm_time_s", "total_time_s",
        ])
        escritor.writerows(filas_crudas)

    # Cálculo de promedios, desviación estándar, speedup y eficiencia
    tiempos_agrupados = {}
    for fila in filas_crudas:
        clave = (fila[0], fila[1], fila[2])
        tiempos_agrupados.setdefault(clave, []).append(fila[10])

    promedios_secuenciales = {
        nombre_instancia: statistics.mean(lista_tiempos)
        for (nombre_instancia, estrategia, _), lista_tiempos in tiempos_agrupados.items()
        if estrategia == "sequential"
    }

    with open(ruta_csv_resumen, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow([
            "instance", "strategy", "workers",
            "mean_total_s", "std_total_s", "speedup", "efficiency",
        ])
        for (nombre_instancia, estrategia, trabajadores), lista_tiempos in tiempos_agrupados.items():
            tiempo_promedio = statistics.mean(lista_tiempos)
            desviacion_estandar = statistics.stdev(lista_tiempos) if len(lista_tiempos) > 1 else 0.0
            aceleracion = (
                promedios_secuenciales[nombre_instancia] / tiempo_promedio
                if tiempo_promedio > 0
                else 0.0
            )
            eficiencia = aceleracion / trabajadores
            escritor.writerow([
                nombre_instancia, estrategia, trabajadores,
                round(tiempo_promedio, 4), round(desviacion_estandar, 4),
                round(aceleracion, 4), round(eficiencia, 4),
            ])

    with open(ruta_reporte_json, "w", encoding="utf-8") as archivo:
        json.dump(reportes_analisis, archivo, ensure_ascii=False, indent=2)

    print("\nValidación funcional EXITOSA en todas las configuraciones.")
    print(
        f"Archivos generados en {argumentos.carpeta_salida}/: "
        "raw_benchmarks.csv, summary_benchmarks.csv, analysis_report.json"
    )


if __name__ == "__main__":
    principal()
