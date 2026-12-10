"""
Genera las 5 gráficas comparativas de rendimiento y análisis de sentimientos
a partir de los CSV y el reporte JSON almacenados en la carpeta de resultados.
"""

import argparse
import csv
import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np


def cargar_resumen(carpeta_resultados: Path) -> list[dict]:
    """Lee el archivo summary_benchmarks.csv y convierte cada fila a tipos numéricos."""
    filas = []
    with open(carpeta_resultados / "summary_benchmarks.csv", "r", encoding="utf-8") as archivo:
        for registro in csv.DictReader(archivo):
            filas.append({
                "instancia": registro["instance"],
                "estrategia": registro["strategy"],
                "trabajadores": int(registro["workers"]),
                "promedio": float(registro["mean_total_s"]),
                "desviacion": float(registro["std_total_s"]),
                "aceleracion": float(registro["speedup"]),
                "eficiencia": float(registro["efficiency"]),
            })
    return filas


def cargar_desglose_fases(carpeta_resultados: Path) -> dict:
    """Lee raw_benchmarks.csv y promedia el tiempo de cada una de las 5 fases por configuración."""
    agrupado = {}
    with open(carpeta_resultados / "raw_benchmarks.csv", "r", encoding="utf-8") as archivo:
        for registro in csv.DictReader(archivo):
            clave = (registro["instance"], registro["strategy"], int(registro["workers"]))
            agrupado.setdefault(
                clave,
                {"inicio": [], "lectura": [], "computo": [], "comunicacion": [], "escritura": []},
            )
            agrupado[clave]["inicio"].append(float(registro.get("init_time_s", 0.0)))
            agrupado[clave]["lectura"].append(float(registro["io_time_s"]))
            agrupado[clave]["computo"].append(
                float(registro.get("compute_time_s", registro["compute_comm_time_s"]))
            )
            agrupado[clave]["comunicacion"].append(float(registro.get("comm_agg_time_s", 0.0)))
            agrupado[clave]["escritura"].append(float(registro.get("write_time_s", 0.0)))

    return {
        clave: {
            "inicio": float(np.mean(valores["inicio"])),
            "lectura": float(np.mean(valores["lectura"])),
            "computo": float(np.mean(valores["computo"])),
            "comunicacion": float(np.mean(valores["comunicacion"])),
            "escritura": float(np.mean(valores["escritura"])),
        }
        for clave, valores in agrupado.items()
    }


def graficar_tiempos_y_aceleracion(resumen: list[dict], carpeta_resultados: Path):
    """Genera la Figura 1 (tiempos de ejecución) y la Figura 2 (speedup)."""
    instancias = sorted(
        {fila["instancia"] for fila in resumen},
        key=lambda nombre: int(nombre.split("_")[0][1:]),
    )
    cantidad_instancias = len(instancias)

    # Figura 1: Tiempos totales con barras de error
    figura, ejes = plt.subplots(1, cantidad_instancias, figsize=(5 * cantidad_instancias, 4.2), sharey=False)
    if cantidad_instancias == 1:
        ejes = [ejes]

    for eje, instancia in zip(ejes, instancias):
        subconjunto = [fila for fila in resumen if fila["instancia"] == instancia]
        tiempo_secuencial = next(
            fila["promedio"] for fila in subconjunto if fila["estrategia"] == "sequential"
        )
        eje.axhline(
            tiempo_secuencial,
            color="black",
            linestyle="--",
            linewidth=1.3,
            label="Secuencial (ref)",
        )

        for estrategia, marcador, etiqueta in [
            ("multiprocessing", "o", "Multiprocesamiento"),
            ("mpi", "s", "MPI (mpi4py)"),
        ]:
            puntos = sorted(
                [fila for fila in subconjunto if fila["estrategia"] == estrategia],
                key=lambda fila: fila["trabajadores"],
            )
            valores_x = [punto["trabajadores"] for punto in puntos]
            valores_y = [punto["promedio"] for punto in puntos]
            barras_error = [punto["desviacion"] for punto in puntos]
            eje.errorbar(
                valores_x,
                valores_y,
                yerr=barras_error,
                marker=marcador,
                capsize=4,
                linewidth=1.8,
                label=etiqueta,
            )

        eje.set_title(f"Instancia {instancia}")
        eje.set_xlabel("Trabajadores / Procesos")
        eje.set_ylabel("Tiempo total promedio (s)")
        eje.set_xticks([1, 2, 4, 8])
        eje.grid(True, alpha=0.3)
        eje.legend()

    plt.tight_layout()
    plt.savefig(carpeta_resultados / "fig1_execution_times.png", dpi=200)
    plt.close()

    # Figura 2: Aceleración (Speedup)
    figura, ejes = plt.subplots(1, cantidad_instancias, figsize=(5 * cantidad_instancias, 4.2), sharey=True)
    if cantidad_instancias == 1:
        ejes = [ejes]

    for eje, instancia in zip(ejes, instancias):
        subconjunto = [fila for fila in resumen if fila["instancia"] == instancia]
        eje.plot([1, 2, 4, 8], [1, 2, 4, 8], "k:", linewidth=1.2, label="Speedup Ideal")

        for estrategia, marcador, etiqueta in [
            ("multiprocessing", "o", "Multiprocesamiento"),
            ("mpi", "s", "MPI (mpi4py)"),
        ]:
            puntos = sorted(
                [fila for fila in subconjunto if fila["estrategia"] == estrategia],
                key=lambda fila: fila["trabajadores"],
            )
            eje.plot(
                [punto["trabajadores"] for punto in puntos],
                [punto["aceleracion"] for punto in puntos],
                marker=marcador,
                linewidth=1.8,
                label=etiqueta,
            )

        eje.set_title(f"Speedup - {instancia}")
        eje.set_xlabel("Trabajadores / Procesos")
        eje.set_ylabel("Speedup (T_seq / T_par)")
        eje.set_xticks([1, 2, 4, 8])
        eje.grid(True, alpha=0.3)
        eje.legend()

    plt.tight_layout()
    plt.savefig(carpeta_resultados / "fig2_speedup.png", dpi=200)
    plt.close()


def graficar_lectura_vs_computo(desglose: dict, carpeta_resultados: Path):
    """Genera la Figura 3 comparando el tiempo de lectura I/O frente a cómputo y comunicación."""
    instancia_objetivo = (
        "I3_1M"
        if any(clave[0] == "I3_1M" for clave in desglose)
        else sorted({clave[0] for clave in desglose})[-1]
    )
    configuraciones = [
        ("sequential", 1, "Seq (1)"),
        ("multiprocessing", 2, "MP (2)"),
        ("multiprocessing", 4, "MP (4)"),
        ("multiprocessing", 8, "MP (8)"),
        ("mpi", 2, "MPI (2)"),
        ("mpi", 4, "MPI (4)"),
        ("mpi", 8, "MPI (8)"),
    ]
    etiquetas, valores_lectura, valores_computo = [], [], []
    for estrategia, trabajadores, etiqueta in configuraciones:
        if (instancia_objetivo, estrategia, trabajadores) in desglose:
            datos = desglose[(instancia_objetivo, estrategia, trabajadores)]
            etiquetas.append(etiqueta)
            valores_lectura.append(datos["lectura"])
            valores_computo.append(
                datos["inicio"] + datos["computo"] + datos["comunicacion"] + datos["escritura"]
            )

    posiciones_x = np.arange(len(etiquetas))
    figura, eje = plt.subplots(figsize=(8.5, 4.5))
    eje.bar(posiciones_x, valores_lectura, label="Lectura I/O (s)", color="#4C72B0")
    eje.bar(
        posiciones_x,
        valores_computo,
        bottom=valores_lectura,
        label="Cómputo + Comunicación (s)",
        color="#DD8452",
    )
    eje.set_xticks(posiciones_x)
    eje.set_xticklabels(etiquetas)
    eje.set_ylabel("Tiempo promedio (s)")
    eje.set_title(f"Desglose I/O vs Cómputo/Comunicación ({instancia_objetivo})")
    eje.legend()
    eje.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(carpeta_resultados / "fig3_io_vs_compute.png", dpi=200)
    plt.close()


def graficar_desglose_fases(desglose: dict, carpeta_resultados: Path):
    """Genera la Figura 5: desglose de las 5 fases (Arranque, Lectura, Cómputo, Com/Agg y Escritura)."""
    instancias = sorted(
        {clave[0] for clave in desglose},
        key=lambda nombre: int(nombre.split("_")[0][1:]),
    )
    cantidad_instancias = len(instancias)

    configuraciones = [
        ("sequential", 1, "Seq"),
        ("multiprocessing", 1, "MP\nw=1"),
        ("multiprocessing", 2, "MP\nw=2"),
        ("multiprocessing", 4, "MP\nw=4"),
        ("multiprocessing", 8, "MP\nw=8"),
        ("mpi", 1, "MPI\nw=1"),
        ("mpi", 2, "MPI\nw=2"),
        ("mpi", 4, "MPI\nw=4"),
        ("mpi", 8, "MPI\nw=8"),
    ]

    figura, ejes = plt.subplots(1, cantidad_instancias, figsize=(6 * cantidad_instancias, 4.8), sharey=False)
    if cantidad_instancias == 1:
        ejes = [ejes]

    figura.suptitle("Desglose de Fases por Estrategia y Trabajadores", fontsize=13)

    for indice, (eje, instancia) in enumerate(zip(ejes, instancias)):
        etiquetas = []
        serie_inicio, serie_lectura, serie_computo, serie_comunicacion, serie_escritura = (
            [], [], [], [], [],
        )
        for estrategia, trabajadores, etiqueta in configuraciones:
            if (instancia, estrategia, trabajadores) in desglose:
                datos = desglose[(instancia, estrategia, trabajadores)]
                etiquetas.append(etiqueta)
                serie_inicio.append(datos["inicio"])
                serie_lectura.append(datos["lectura"])
                serie_computo.append(datos["computo"])
                serie_comunicacion.append(datos["comunicacion"])
                serie_escritura.append(datos["escritura"])

        posiciones_x = np.arange(len(etiquetas))
        arreglo_inicio = np.array(serie_inicio)
        arreglo_lectura = np.array(serie_lectura)
        arreglo_computo = np.array(serie_computo)
        arreglo_comunicacion = np.array(serie_comunicacion)
        arreglo_escritura = np.array(serie_escritura)

        eje.bar(posiciones_x, arreglo_inicio, width=0.62, label="Arranque / Init", color="#A6769C")
        eje.bar(
            posiciones_x,
            arreglo_lectura,
            width=0.62,
            bottom=arreglo_inicio,
            label="Lectura",
            color="#4C72B0",
        )
        eje.bar(
            posiciones_x,
            arreglo_computo,
            width=0.62,
            bottom=arreglo_inicio + arreglo_lectura,
            label="Cómputo",
            color="#F28E2B",
        )
        eje.bar(
            posiciones_x,
            arreglo_comunicacion,
            width=0.62,
            bottom=arreglo_inicio + arreglo_lectura + arreglo_computo,
            label="Com. / Agregación",
            color="#59A14F",
        )
        eje.bar(
            posiciones_x,
            arreglo_escritura,
            width=0.62,
            bottom=arreglo_inicio + arreglo_lectura + arreglo_computo + arreglo_comunicacion,
            label="Escritura",
            color="#E15759",
        )

        titulo_corto = instancia.split("_")[0]
        eje.set_title(f"{titulo_corto} - Desglose de fases")
        eje.set_xticks(posiciones_x)
        eje.set_xticklabels(etiquetas, fontsize=8.5)
        eje.set_ylabel("Tiempo promedio (s)")
        eje.grid(True, axis="y", linestyle="--", alpha=0.35)
        if indice == 0:
            eje.legend(fontsize=8.5, loc="upper right")

    plt.tight_layout()
    plt.savefig(carpeta_resultados / "fig5_phase_breakdown.png", dpi=200)
    plt.close()


def graficar_resultados_pln(carpeta_resultados: Path):
    """Genera la Figura 4 con la distribución global de sentimientos y las menciones por aspecto."""
    with open(carpeta_resultados / "analysis_report.json", "r", encoding="utf-8") as archivo:
        reporte = json.load(archivo)

    instancia_objetivo = "I3_1M" if "I3_1M" in reporte else list(reporte.keys())[-1]
    datos = reporte[instancia_objetivo]

    figura, (eje_sentimientos, eje_aspectos) = plt.subplots(1, 2, figsize=(11, 4.5))

    # Subgráfica 1: Distribución global de sentimientos
    conteo_sentimientos = datos["sentiment_counts"]
    eje_sentimientos.bar(
        ["Negativa", "Neutral", "Positiva"],
        conteo_sentimientos,
        color=["#C44E52", "#8C8C8C", "#55A868"],
    )
    eje_sentimientos.set_title(f"Distribución de Sentimientos ({instancia_objetivo})")
    eje_sentimientos.set_ylabel("Número de reseñas")
    eje_sentimientos.grid(True, axis="y", alpha=0.3)

    # Subgráfica 2: Aspectos por sentimiento
    aspectos = list(datos["aspect_sentiments"].keys())
    negativas = [datos["aspect_sentiments"][aspecto][0] for aspecto in aspectos]
    neutrales = [datos["aspect_sentiments"][aspecto][1] for aspecto in aspectos]
    positivas = [datos["aspect_sentiments"][aspecto][2] for aspecto in aspectos]

    posiciones_x = np.arange(len(aspectos))
    eje_aspectos.bar(posiciones_x, negativas, label="Negativa", color="#C44E52")
    eje_aspectos.bar(posiciones_x, neutrales, bottom=negativas, label="Neutral", color="#8C8C8C")
    eje_aspectos.bar(
        posiciones_x,
        positivas,
        bottom=np.array(negativas) + np.array(neutrales),
        label="Positiva",
        color="#55A868",
    )
    eje_aspectos.set_xticks(posiciones_x)
    eje_aspectos.set_xticklabels(aspectos, rotation=20)
    eje_aspectos.set_title(f"Menciones y Polaridad por Aspecto ({instancia_objetivo})")
    eje_aspectos.set_ylabel("Reseñas que mencionan el aspecto")
    eje_aspectos.legend()
    eje_aspectos.grid(True, axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(carpeta_resultados / "fig4_sentiment_and_aspects.png", dpi=200)
    plt.close()


if __name__ == "__main__":
    analizador_argumentos = argparse.ArgumentParser(
        description="Genera todas las gráficas de rendimiento y PLN a partir de una carpeta de resultados."
    )
    analizador_argumentos.add_argument(
        "--carpeta-resultados",
        type=Path,
        default=Path("results/home_kitchen"),
        help="Carpeta que contiene summary_benchmarks.csv, raw_benchmarks.csv y analysis_report.json.",
    )
    argumentos = analizador_argumentos.parse_args()

    resumen = cargar_resumen(argumentos.carpeta_resultados)
    desglose = cargar_desglose_fases(argumentos.carpeta_resultados)
    graficar_tiempos_y_aceleracion(resumen, argumentos.carpeta_resultados)
    graficar_lectura_vs_computo(desglose, argumentos.carpeta_resultados)
    graficar_desglose_fases(desglose, argumentos.carpeta_resultados)
    graficar_resultados_pln(argumentos.carpeta_resultados)
    print(f"Gráficas generadas exitosamente en {argumentos.carpeta_resultados}/ (fig1 a fig5).")
