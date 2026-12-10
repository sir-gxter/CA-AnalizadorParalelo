"""Núcleo de análisis léxico de sentimientos, n-gramas, aspectos y tendencias temporales."""

from collections import Counter
from datetime import datetime, timezone
from itertools import islice
from configuracion.diccionarios import (
    ASPECTOS_POR_CATEGORIA,
    CATEGORIA_POR_DEFECTO,
    LEXICO_POLARIDAD,
)
from nucleo.preprocesamiento import normalizar_y_tokenizar

# Precompilamos cada término de aspecto como tupla de palabras para búsqueda rápida en unigramas/bigramas/trigramas
_ASPECTOS_COMPILADOS_POR_CATEGORIA = {
    categoria: {
        nombre_aspecto: [(termino, tuple(termino.split(" "))) for termino in terminos]
        for nombre_aspecto, terminos in mapa_aspectos.items()
    }
    for categoria, mapa_aspectos in ASPECTOS_POR_CATEGORIA.items()
}


def calificacion_a_etiqueta(calificacion: float) -> int:
    """
    Convierte la calificación numérica de la reseña (1 a 5 estrellas) en etiqueta de referencia:
    0 = Negativa (1-2 estrellas), 1 = Neutral (3 estrellas), 2 = Positiva (4-5 estrellas).
    """
    if calificacion <= 2.0:
        return 0
    if calificacion >= 4.0:
        return 2
    return 1


def puntaje_a_etiqueta(puntaje_polaridad: int) -> int:
    """
    Convierte el puntaje léxico acumulado S(d) en etiqueta de sentimiento:
    0 = Negativa (< 0), 1 = Neutral (= 0), 2 = Positiva (> 0).
    """
    if puntaje_polaridad < 0:
        return 0
    if puntaje_polaridad > 0:
        return 2
    return 1


def analizar_bloque(bloque_resenas: list[dict], categoria: str | None = None) -> dict:
    """
    Analiza un bloque de reseñas y devuelve un diccionario con los conteos parciales:
    sentimientos, matriz de confusión, n-gramas, menciones por aspecto y tendencias por mes.
    """
    if categoria is None:
        categoria = (
            bloque_resenas[0].get("category", CATEGORIA_POR_DEFECTO)
            if bloque_resenas
            else CATEGORIA_POR_DEFECTO
        )
    if categoria not in _ASPECTOS_COMPILADOS_POR_CATEGORIA:
        categoria = CATEGORIA_POR_DEFECTO

    aspectos_compilados = _ASPECTOS_COMPILADOS_POR_CATEGORIA[categoria]

    conteo_unigramas = Counter()
    conteo_bigramas = Counter()
    conteo_trigramas = Counter()

    # Índices de sentimiento: [0 = Negativa, 1 = Neutral, 2 = Positiva]
    conteo_sentimientos = [0, 0, 0]
    matriz_confusion = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
    sentimientos_por_aspecto = {aspecto: [0, 0, 0] for aspecto in aspectos_compilados}
    tendencias_mensuales = {}
    total_resenas = 0

    for resena in bloque_resenas:
        palabras = normalizar_y_tokenizar(resena["text"])
        total_resenas += 1

        cantidad_palabras = len(palabras)
        conteo_unigramas.update(palabras)
        lista_bigramas = (
            list(zip(palabras, islice(palabras, 1, None)))
            if cantidad_palabras >= 2
            else []
        )
        lista_trigramas = (
            list(zip(palabras, islice(palabras, 1, None), islice(palabras, 2, None)))
            if cantidad_palabras >= 3
            else []
        )

        if lista_bigramas:
            conteo_bigramas.update(lista_bigramas)
        if lista_trigramas:
            conteo_trigramas.update(lista_trigramas)

        # Clasificación léxica y comparación con la calificación real del usuario
        puntaje_polaridad = sum(LEXICO_POLARIDAD.get(palabra, 0) for palabra in palabras)
        etiqueta_predicha = puntaje_a_etiqueta(puntaje_polaridad)
        etiqueta_referencia = calificacion_a_etiqueta(resena["rating"])

        conteo_sentimientos[etiqueta_predicha] += 1
        matriz_confusion[etiqueta_referencia][etiqueta_predicha] += 1

        # Detección de aspectos mencionados (de 1, 2 o 3 palabras)
        conjunto_unigramas = set(palabras)
        conjunto_bigramas = set(lista_bigramas)
        conjunto_trigramas = set(lista_trigramas)
        aspectos_mencionados = []

        for nombre_aspecto, terminos_compilados in aspectos_compilados.items():
            aspecto_encontrado = False
            for _, tupla_palabras in terminos_compilados:
                longitud_termino = len(tupla_palabras)
                if longitud_termino == 1 and tupla_palabras[0] in conjunto_unigramas:
                    aspecto_encontrado = True
                    break
                elif longitud_termino == 2 and tupla_palabras in conjunto_bigramas:
                    aspecto_encontrado = True
                    break
                elif longitud_termino == 3 and tupla_palabras in conjunto_trigramas:
                    aspecto_encontrado = True
                    break

            if aspecto_encontrado:
                sentimientos_por_aspecto[nombre_aspecto][etiqueta_predicha] += 1
                aspectos_mencionados.append(nombre_aspecto)

        # Registro en la serie temporal por año-mes (UTC)
        fecha_utc = datetime.fromtimestamp(resena["timestamp"], tz=timezone.utc)
        periodo_mes = f"{fecha_utc.year:04d}-{fecha_utc.month:02d}"
        if periodo_mes not in tendencias_mensuales:
            tendencias_mensuales[periodo_mes] = {
                "sentimientos": [0, 0, 0],
                "aspectos": Counter(),
            }
        tendencias_mensuales[periodo_mes]["sentimientos"][etiqueta_predicha] += 1
        if aspectos_mencionados:
            tendencias_mensuales[periodo_mes]["aspectos"].update(aspectos_mencionados)

    return {
        "categoria": categoria,
        "total_resenas": total_resenas,
        "conteo_sentimientos": conteo_sentimientos,
        "matriz_confusion": matriz_confusion,
        "unigramas": conteo_unigramas,
        "bigramas": conteo_bigramas,
        "trigramas": conteo_trigramas,
        "sentimientos_por_aspecto": sentimientos_por_aspecto,
        "tendencias": tendencias_mensuales,
    }
