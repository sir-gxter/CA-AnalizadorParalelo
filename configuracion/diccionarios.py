"""
Diccionarios léxicos y configuración de aspectos para el análisis de opiniones.

Nota importante:
Las palabras vacías (stopwords), el léxico de polaridad y los términos de cada
aspecto se mantienen en inglés porque las reseñas originales de Amazon están
escritas en inglés.
"""

# Palabras vacías (stopwords) en inglés que se descartan durante el preprocesamiento
PALABRAS_VACIAS = frozenset({
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when",
    "at", "by", "for", "with", "about", "against", "between", "into",
    "through", "during", "before", "after", "above", "below", "to", "from",
    "up", "down", "in", "out", "on", "off", "over", "under", "again",
    "further", "once", "here", "there", "where", "why", "how", "all", "any",
    "both", "each", "few", "more", "most", "other", "some", "such", "only",
    "own", "same", "so", "than", "too", "s", "t", "can", "will", "just",
    "don", "should", "now", "i", "me", "my", "myself", "we", "our", "ours",
    "ourselves", "you", "your", "yours", "yourself", "yourselves", "he",
    "him", "his", "himself", "she", "her", "hers", "herself", "it", "its",
    "itself", "they", "them", "their", "theirs", "themselves", "what",
    "which", "who", "whom", "this", "that", "these", "those", "am", "is",
    "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "having", "do", "does", "did", "doing", "as", "until", "while", "of",
    "because", "ve", "ll", "re", "m", "d",
})

# Diccionario de polaridad léxica: asigna un peso entero a cada palabra relevante
LEXICO_POLARIDAD = {
    # Positivas fuertes (+2)
    "excellent": 2, "amazing": 2, "awesome": 2, "fantastic": 2,
    "wonderful": 2, "perfect": 2, "outstanding": 2, "superb": 2,
    "brilliant": 2, "love": 2, "loved": 2, "best": 2, "flawless": 2,
    "incredible": 2, "impressed": 2,
    # Positivas moderadas (+1)
    "good": 1, "great": 1, "nice": 1, "happy": 1, "pleased": 1,
    "satisfied": 1, "reliable": 1, "fast": 1, "easy": 1, "sturdy": 1,
    "solid": 1, "clean": 1, "clear": 1, "smooth": 1, "worth": 1,
    "recommend": 1, "recommended": 1, "works": 1, "working": 1,
    "comfortable": 1, "durable": 1, "bright": 1, "sharp": 1, "crisp": 1,
    "responsive": 1, "quiet": 1, "affordable": 1, "useful": 1,
    "convenient": 1, "fine": 1, "well": 1, "like": 1,
    # Negativas moderadas (-1)
    "bad": -1, "poor": -1, "slow": -1, "hard": -1, "difficult": -1,
    "expensive": -1, "overpriced": -1, "cheap": -1, "flimsy": -1,
    "weak": -1, "noisy": -1, "loud": -1, "dim": -1, "blurry": -1,
    "lag": -1, "laggy": -1, "issue": -1, "issues": -1, "problem": -1,
    "problems": -1, "disappointed": -1, "disappointing": -1, "return": -1,
    "returned": -1, "stopped": -1, "fail": -1, "failed": -1, "loose": -1,
    "heavy": -1, "short": -1, "drain": -1, "drains": -1, "hot": -1,
    "overheating": -1, "confusing": -1,
    # Negativas fuertes (-2)
    "terrible": -2, "horrible": -2, "awful": -2, "worst": -2,
    "useless": -2, "broken": -2, "defective": -2, "garbage": -2,
    "trash": -2, "junk": -2, "waste": -2, "dead": -2, "hate": -2,
    "hated": -2, "unusable": -2, "scam": -2, "worthless": -2,
    "pathetic": -2, "disaster": -2, "ruined": -2,
}

# Aspectos y palabras clave asociadas para la categoría Hogar y Cocina (Home_and_Kitchen)
# Las claves de aspecto se conservan por compatibilidad con los reportes JSON generados
ASPECTOS_HOGAR_Y_COCINA = {
    "quality": ["quality", "well made", "poorly made", "craftsmanship", "build"],
    "price": ["price", "cost", "value", "worth", "expensive", "cheap", "affordable"],
    "material": ["material", "plastic", "metal", "stainless steel", "wood", "glass", "fabric", "silicone"],
    "ease_of_use": ["ease of use", "easy to use", "easy to clean", "easy to assemble", "simple to use", "user friendly"],
    "durability": ["durability", "durable", "sturdy", "broke", "broken", "lasted", "long lasting", "flimsy"],
}

# Aspectos y palabras clave asociadas para la categoría Juguetes y Juegos (Toys_and_Games)
ASPECTOS_JUGUETES_Y_JUEGOS = {
    "quality": ["quality", "well made", "poorly made", "craftsmanship", "sturdy", "durable", "flimsy"],
    "fun": ["fun", "entertaining", "enjoy", "enjoyed", "love playing", "hours of fun", "boring"],
    "recommended_age": ["recommended age", "age", "years old", "year old", "toddler", "toddlers", "kids", "children"],
    "material": ["material", "plastic", "wood", "wooden", "metal", "plush", "cardboard", "silicone"],
    "safety": ["safety", "safe", "choking", "sharp", "toxic", "non toxic", "bpa free", "hazard"],
}

# Mapa de categoría del conjunto de datos a su diccionario de aspectos
ASPECTOS_POR_CATEGORIA = {
    "Home_and_Kitchen": ASPECTOS_HOGAR_Y_COCINA,
    "Toys_and_Games": ASPECTOS_JUGUETES_Y_JUEGOS,
}

CATEGORIA_POR_DEFECTO = "Home_and_Kitchen"
