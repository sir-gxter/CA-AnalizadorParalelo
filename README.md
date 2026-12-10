# Analizador Paralelo de Opiniones y Sentimientos (Amazon Reviews 2023)

Sistema modular en Python para el procesamiento masivo y análisis de opiniones de clientes sobre el conjunto de datos **Amazon Reviews 2023**, desarrollado como Proyecto Final de la asignatura **Cómputo Avanzado**.

El sistema implementa exactamente el mismo flujo de análisis de lenguaje natural (NLP) bajo **tres paradigmas de ejecución** para evaluar su escalabilidad, eficiencia y costos de comunicación/sincronización:
1. **Secuencial (`ejecutores/secuencial.py`):** Flujo único de referencia.
2. **Memoria compartida con procesos (`ejecutores/multiprocesamiento.py`):** Paralelismo basado en `multiprocessing.Pool` (`imap_unordered`) con lectura concurrente por desplazamientos de bytes.
3. **Memoria distribuida con MPI (`ejecutores/mpi.py`):** Paralelismo mediante `mpi4py` demostrando `bcast`, `scatter`, `Reduce` (sobre buffers `NumPy`) y reducción distribuida en árbol binario (`_reducir_en_arbol_mpi`).

---

## Arquitectura y Estructura del Repositorio

Toda la lógica de análisis reside en un núcleo compartido (`nucleo/` y `configuracion/`) consumido de forma idéntica por los tres ejecutores, garantizando **equivalencia funcional exacta** (100% de coincidencia en conteos y métricas).

```text
FinalProjectCA/
├── configuracion/
│   └── diccionarios.py            # Palabras vacías, léxico de polaridad y aspectos por categoría
├── nucleo/
│   ├── preprocesamiento.py        # Limpieza HTML (<br>), minúsculas, tokenización y stopwords
│   ├── particionador.py           # Lectura binaria rápida (orjson) y corte de bytes alineado a \n
│   ├── analizador.py              # Conteo de n-gramas (islice), polaridad S(d), aspectos y tendencias
│   └── agregador.py               # Fusión determinista de acumuladores parciales
├── ejecutores/
│   ├── secuencial.py              # Estrategia 1: Ejecución secuencial de referencia
│   ├── multiprocesamiento.py      # Estrategia 2: Ejecución paralela con procesos
│   └── mpi.py                     # Estrategia 3: Ejecución distribuida con MPI (mpi4py)
├── data/
│   ├── raw/                       # Archivos fuente .jsonl.gz de Amazon Reviews 2023
│   ├── instances/                 # Instancias limpias I1 (50k), I2 (250k) e I3 (1M) por categoría
│   ├── preparar_instancias.py     # Generador de instancias filtradas desde .jsonl.gz
│   └── clean_instances.py         # Limpieza en streaming de etiquetas HTML residuales
├── experimentos/
│   ├── pruebas_rendimiento.py     # Benchmark automatizado (3 repeticiones; 1, 2, 4 y 8 trabajadores)
│   ├── graficar_resultados.py     # Generador de las 5 figuras de rendimiento y análisis (fig1-fig5)
│   └── prueba_12_trabajadores.py  # Prueba extendida de sobre-suscripción de hilos lógicos
├── results/
│   ├── toys_games/                # CSV crudos, resumen estadístico, JSON y gráficas (Toys & Games)
│   └── home_kitchen/              # CSV crudos, resumen estadístico, JSON y gráficas (Home & Kitchen)
├── requirements.txt
└── README.md