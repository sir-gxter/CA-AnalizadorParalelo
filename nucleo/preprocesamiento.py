"""Preprocesamiento y limpieza de texto para las reseñas."""

import re
from configuracion.diccionarios import PALABRAS_VACIAS

# Expresiones regulares precompiladas para acelerar la limpieza de millones de reseñas
_PATRON_ETIQUETAS_HTML = re.compile(r"<[^>]+>")
_PATRON_NO_ALFABETICO = re.compile(r"[^a-z\s]")
_PATRON_ESPACIOS_MULTIPLES = re.compile(r"\s+")


def normalizar_y_tokenizar(texto: str) -> list[str]:
    """
    Limpia el texto de una reseña y devuelve la lista de palabras útiles (tokens).

    Pasos aplicados:
    1. Convierte a minúsculas y elimina etiquetas HTML (como <br>, <br/>, <br />).
    2. Reemplaza puntuación y caracteres no alfabéticos por espacios.
    3. Compacta espacios consecutivos y elimina espacios en los extremos.
    4. Separa por espacios y descarta las palabras vacías (stopwords).
    """
    texto_limpio = _PATRON_ETIQUETAS_HTML.sub(" ", texto.lower())
    texto_limpio = _PATRON_NO_ALFABETICO.sub(" ", texto_limpio)
    texto_limpio = _PATRON_ESPACIOS_MULTIPLES.sub(" ", texto_limpio).strip()

    if not texto_limpio:
        return []

    return [
        palabra
        for palabra in texto_limpio.split(" ")
        if palabra and palabra not in PALABRAS_VACIAS
    ]
