"""Funciones para crear acumuladores vacíos y combinar resultados parciales."""

from collections import Counter
from configuracion.diccionarios import ASPECTOS_POR_CATEGORIA, CATEGORIA_POR_DEFECTO


def crear_resultado_vacio(categoria: str = CATEGORIA_POR_DEFECTO) -> dict:
    """Inicializa una estructura vacía para acumular los resultados del análisis."""
    mapa_aspectos = ASPECTOS_POR_CATEGORIA.get(
        categoria,
        ASPECTOS_POR_CATEGORIA[CATEGORIA_POR_DEFECTO],
    )
    return {
        "categoria": categoria,
        "total_resenas": 0,
        "conteo_sentimientos": [0, 0, 0],
        "matriz_confusion": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
        "unigramas": Counter(),
        "bigramas": Counter(),
        "trigramas": Counter(),
        "sentimientos_por_aspecto": {aspecto: [0, 0, 0] for aspecto in mapa_aspectos},
        "tendencias": {},
    }


def combinar_resultados(acumulador: dict, resultado_parcial: dict) -> dict:
    """Suma los conteos de un `resultado_parcial` dentro del diccionario `acumulador`."""
    acumulador["total_resenas"] += resultado_parcial["total_resenas"]

    for indice_fila in range(3):
        acumulador["conteo_sentimientos"][indice_fila] += (
            resultado_parcial["conteo_sentimientos"][indice_fila]
        )
        for indice_columna in range(3):
            acumulador["matriz_confusion"][indice_fila][indice_columna] += (
                resultado_parcial["matriz_confusion"][indice_fila][indice_columna]
            )

    acumulador["unigramas"].update(resultado_parcial["unigramas"])
    acumulador["bigramas"].update(resultado_parcial["bigramas"])
    acumulador["trigramas"].update(resultado_parcial["trigramas"])

    for aspecto, conteos in resultado_parcial["sentimientos_por_aspecto"].items():
        if aspecto not in acumulador["sentimientos_por_aspecto"]:
            acumulador["sentimientos_por_aspecto"][aspecto] = [0, 0, 0]
        for indice_sentimiento in range(3):
            acumulador["sentimientos_por_aspecto"][aspecto][indice_sentimiento] += (
                conteos[indice_sentimiento]
            )

    for periodo, datos_periodo in resultado_parcial["tendencias"].items():
        if periodo not in acumulador["tendencias"]:
            acumulador["tendencias"][periodo] = {
                "sentimientos": [0, 0, 0],
                "aspectos": Counter(),
            }
        for indice_sentimiento in range(3):
            acumulador["tendencias"][periodo]["sentimientos"][indice_sentimiento] += (
                datos_periodo["sentimientos"][indice_sentimiento]
            )
        acumulador["tendencias"][periodo]["aspectos"].update(datos_periodo["aspectos"])

    return acumulador
