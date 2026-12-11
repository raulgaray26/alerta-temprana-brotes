# Sistema de alerta temprana de brotes post-inundación

Predice qué provincias del Ecuador tendrán un brote de dengue con **2, 3 y 4 semanas de anticipación**. Cruza los casos del MSP con lluvia, temperatura, humedad y población. El resultado se ve en un dashboard con mapa de riesgo y ranking de provincias.

Proyecto final de Procesamiento Masivo de Datos. Es un prototipo académico, no una alerta oficial.

## Puesta en marcha

Necesitas Docker Desktop con unos 8 GB de memoria. No hacen falta cuentas ni claves.

```bash
docker compose up --build -d
```

La primera vez tarda unos 8 minutos, más las descargas: construye las imágenes, carga los datos en HDFS y entrena los modelos. Después abre:

| Qué | Dirección |
|---|---|
| **Dashboard** | http://localhost:3000 |
| HDFS (carpetas) | http://localhost:9870/explorer.html#/ |
| Spark (clúster) | http://localhost:8080 |
| Spark Streaming (jobs) | http://localhost:4040 |

En el dashboard pulsa **Iniciar simulación**. Los datos de 2025 y 2026 entran por Kafka semana a semana y el mapa cambia en vivo.

Para apagar todo sin perder nada: `docker compose down`.

## Cómo funciona

```text
Gacetas MSP (PDF) ─┐
CHIRPS, lluvia ────┼─► data/curado/*.csv ─► HDFS /raw ─► Spark batch ─► HDFS /processed ─► MLlib ─► HDFS /models
Open-Meteo ────────┤                                                                              │
Sentinel-1 ────────┘                                                                              ▼
            Productores ─► Kafka: casos-reportados, clima ─► Spark Structured Streaming ─► Kafka: alertas-riesgo
                                                                       │                              │
                                                                       ▼                              ▼
                                                               HDFS /processed                 Dashboard (React)
```

| Carpeta | Contenido |
|---|---|
| `src/ingestion` | Descarga y limpieza de cada fuente |
| `src/batch`, `src/features` | Limpieza, integración y variables del modelo en Spark |
| `src/ml` | Entrenamiento y comparación de Random Forest y GBT |
| `src/producers` | Productores de Kafka que repiten la historia como tiempo real |
| `src/streaming` | Cálculo del riesgo en vivo |
| `src/dashboard` | API (FastAPI) y web (React) |
| `contracts` | Formato de cada mensaje |
| `docs` | Plan inicial y tareas pendientes |

## Datos

| Fuente | Qué aporta | Periodo |
|---|---|---|
| Gaceta ETV del MSP, SE 48 de 2026 | Casos semanales de dengue, 22 provincias | 2021 a SE 48 de 2026 |
| CHIRPS, vía HDX | Lluvia por provincia | 2020 a SE 47 de 2026 |
| Open-Meteo (ERA5) | Temperatura y humedad | 2020 a SE 47 de 2026 |
| INEC y HDX | Límites, población y área | corte fijo |
| Sentinel-1, vía Google Earth Engine | Agua estancada por provincia | 2020 a SE 47 de 2026 |

- Los casos se leen de las **curvas vectoriales** del PDF, no de una imagen. El total de 2026 da 54.304 casos frente a los 54.363 oficiales. La diferencia son sobre todo Carchi y Tungurahua, sin curva publicada.
- La lluvia CHIRPS viene por decadías (unos 10 días) y se reparte entre las semanas.
- El agua se detecta con radar (VH menor a −20 dB) bajo 1500 m y cerca de ríos, sin contar ríos ni lagos permanentes. Incluye arrozales y camaroneras. Aporta alrededor del 2 % de la importancia del modelo: pesan mucho más los casos recientes.
- Son datos preliminares: el MSP corrige semanas pasadas en gacetas posteriores.

## Modelo

**Brote:** semana con más casos que el canal endémico (media histórica más 2 desviaciones estándar). Para el dengue se exige además superar 5 casos, porque en provincias casi sin dengue el canal baja a 1 o 2 y un caso aislado contaría como brote. El canal usa solo años anteriores al que se predice.

**Validación temporal:** se ajusta con 2022 y valida en 2023; se ajusta con 2022–2023 y valida en 2024. Allí se eligen algoritmo (mayor AUC) y umbral de aviso (mayor F2). La prueba final es 2025–2026 y no interviene en ninguna decisión. El año 2021 solo forma el primer canal; 2020 no aparece en la gaceta.

Resultados en la prueba 2025–2026:

| Anticipación | Modelo | Recall | Precisión | F1 | F2 | AUC |
|---|---|---|---|---|---|---|
| 2 semanas | **Random Forest** | 0,85 | 0,69 | 0,76 | 0,81 | 0,94 |
| | GBT | 0,90 | 0,57 | 0,70 | 0,81 | 0,94 |
| | Regla simple | 0,78 | 0,78 | 0,78 | 0,78 | 0,94 |
| 3 semanas | **Random Forest** | 0,91 | 0,49 | 0,63 | 0,77 | 0,93 |
| | GBT | 0,92 | 0,47 | 0,62 | 0,77 | 0,93 |
| | Regla simple | 0,77 | 0,77 | 0,77 | 0,77 | 0,93 |
| 4 semanas | **Random Forest** | 0,93 | 0,35 | 0,51 | 0,70 | 0,92 |
| | GBT | 0,97 | 0,30 | 0,46 | 0,67 | 0,93 |
| | Regla simple | 0,76 | 0,72 | 0,74 | 0,76 | 0,92 |

En negrita, el modelo en uso. La regla simple es «si ya hay brote, seguirá habiendo».

**Por qué manda el recall:** un brote sin aviso deja enfermos sin atención; una falsa alarma cuesta una visita de control. Los modelos siempre detectan más brotes que la regla simple, a cambio de más falsas alarmas. En F2 la superan a 2 semanas y empatan a 3. A 4 semanas la regla simple tiene mejor F2: el modelo avisa de casi todo, pero con muchas falsas alarmas.

## Pruebas

```bash
bash scripts/smoke-test.sh
docker compose --profile tools run --rm contract-tests
```

## Reentrenar con datos nuevos

Los modelos solo se entrenan una vez. Para repetirlo tras cambiar algo en `data/curado`:

```bash
docker compose up --build -d
docker compose run --rm --no-deps --use-aliases preparar bash -c 'spark-submit $SPARK_OPCIONES --conf spark.driver.host=preparar src/ml/entrenar.py --forzar'
docker compose restart streaming
```
