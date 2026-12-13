# Sistema de alerta temprana de brotes post-inundación

Predice qué provincias del Ecuador tendrán un brote de dengue o leptospirosis con **2, 3 y 4 semanas de anticipación**. Cruza los casos del MSP con lluvia, temperatura, humedad y población. El resultado se ve en un dashboard con mapa de riesgo y ranking de provincias.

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

En el dashboard pulsa **Iniciar simulación**, en la barra de arriba. Los datos de 2025 y 2026 entran por Kafka semana a semana y el mapa cambia en vivo.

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
| `docs` | Plan inicial, tareas pendientes y guion del video |

## Datos

| Fuente | Qué aporta | Periodo |
|---|---|---|
| Gaceta ETV del MSP, SE 48 de 2026 | Casos semanales de dengue, 22 provincias | 2021 a SE 48 de 2026 |
| Boletines de Eventos Zoonóticos del MSP | Casos semanales de leptospirosis, 24 provincias | mediados de 2022 a SE 48 de 2026, con huecos |
| CHIRPS, vía HDX | Lluvia por provincia | 2020 a SE 47 de 2026 |
| Open-Meteo (ERA5) | Temperatura y humedad | 2020 a SE 47 de 2026 |
| INEC y HDX | Límites, población y área | corte fijo |
| Sentinel-1, vía Google Earth Engine | Agua estancada por provincia | 2020 a SE 47 de 2026 |

- Los casos se leen de las **curvas vectoriales** del PDF, no de una imagen. El total de 2026 da 54.304 casos frente a los 54.363 oficiales. La diferencia son sobre todo Carchi y Tungurahua, sin curva publicada.
- La lluvia CHIRPS viene por decadías (unos 10 días) y se reparte entre las semanas.
- El agua se detecta con radar (VH menor a −20 dB) bajo 1500 m y cerca de ríos, sin contar ríos ni lagos permanentes. Incluye arrozales y camaroneras. Aporta alrededor del 2 % de la importancia del modelo: pesan mucho más los casos recientes.
- La leptospirosis sale de restar los acumulados por provincia de dos boletines seguidos (`src/ingestion/extraer_leptospirosis.py`). Los totales de 2026 coinciden con la tabla oficial del boletín SE 48 en 20 de 22 provincias. Las semanas sin boletín quedan vacías, no en 0.
- Son datos preliminares: el MSP corrige semanas pasadas en gacetas posteriores. **Fecha de corte:** 5 de diciembre de 2026 (gaceta ETV de la SE 48, publicada el 8 de diciembre) y boletín zoonótico de la SE 48, publicado el 11 de diciembre de 2026.
- **Por qué el dengue empieza en 2021 y no en 2020:** la gaceta de cierre de 2020 (`Vectores-SE-53.pdf`) trae solo la curva semanal nacional y el total anual por provincia (16.570 casos); no publica la serie provincia × semana. Los boletines semanales de 2020 que siguen en el portal tienen grandes huecos (faltan casi todas las semanas de abril a septiembre). Repartir el total anual con la curva nacional inventaría datos, así que 2020 se usa solo para lluvia, clima y agua, y el canal endémico empieza en 2021. El año 2020 además fue atípico por la pandemia: hubo menos consultas y menos notificación.
- OPS/PLISA y OpenDengue, que el enunciado propone como complemento opcional, no se usaron: el modelo se queda con la fuente oficial primaria (MSP) para no mezclar definiciones de caso ni fechas de corte distintas. Sirven como referencia en el informe para comparar los totales nacionales.

## Modelo

**Brote:** semana con más casos que el canal endémico (media histórica más 2 desviaciones estándar). Se exige además un mínimo: más de 5 casos para el dengue y más de 1 para la leptospirosis, porque donde casi no hay casos el canal baja a 0 o 1 y un caso aislado contaría como brote. El canal usa solo años anteriores al que se predice.

**Validación temporal:** en dengue se ajusta con 2022 y valida en 2023, y se ajusta con 2022–2023 y valida en 2024. La leptospirosis tiene boletines solo desde mediados de 2022, así que su primer canal sale de 2022: se ajusta con 2023 y valida en 2024. Allí se eligen algoritmo (mayor AUC) y umbral de aviso (mayor F2). La prueba final es 2025–2026 y no interviene en ninguna decisión. El año 2021 solo forma el primer canal; para 2020 el MSP no publica casos por provincia y semana (ver «Datos»).

Resultados del dengue en la prueba 2025–2026:

| Anticipación | Modelo | Recall | Precisión | F1 | F2 | AUC |
|---|---|---|---|---|---|---|
| 2 semanas | **Random Forest** | 0,86 | 0,65 | 0,74 | 0,81 | 0,94 |
| | GBT | 0,90 | 0,57 | 0,70 | 0,81 | 0,94 |
| | Regla simple | 0,78 | 0,78 | 0,78 | 0,78 | 0,94 |
| 3 semanas | **Random Forest** | 0,92 | 0,49 | 0,64 | 0,78 | 0,93 |
| | GBT | 0,92 | 0,47 | 0,62 | 0,77 | 0,93 |
| | Regla simple | 0,77 | 0,77 | 0,77 | 0,77 | 0,93 |
| 4 semanas | **Random Forest** | 0,94 | 0,33 | 0,49 | 0,69 | 0,92 |
| | GBT | 0,97 | 0,30 | 0,46 | 0,67 | 0,93 |
| | Regla simple | 0,76 | 0,72 | 0,74 | 0,76 | 0,92 |

Resultados de la leptospirosis en la prueba 2025–2026:

| Anticipación | Modelo | Recall | Precisión | F1 | F2 | AUC |
|---|---|---|---|---|---|---|
| 2 semanas | **Random Forest** | 0,43 | 0,18 | 0,26 | 0,34 | 0,70 |
| | GBT | 0,35 | 0,15 | 0,21 | 0,28 | 0,51 |
| | Regla simple | 0,18 | 0,29 | 0,23 | 0,20 | 0,65 |
| 3 semanas | **Random Forest** | 0,35 | 0,21 | 0,26 | 0,31 | 0,72 |
| | GBT | 0,47 | 0,15 | 0,23 | 0,33 | 0,57 |
| | Regla simple | 0,19 | 0,30 | 0,24 | 0,21 | 0,65 |
| 4 semanas | **Random Forest** | 0,25 | 0,19 | 0,22 | 0,24 | 0,71 |
| | GBT | 0,39 | 0,15 | 0,22 | 0,30 | 0,55 |
| | Regla simple | 0,21 | 0,31 | 0,25 | 0,23 | 0,65 |

En negrita, el modelo en uso. La regla simple es «si ya hay brote, seguirá habiendo».

**Por qué manda el recall:** un brote sin aviso deja enfermos sin atención; una falsa alarma cuesta una visita de control. Los modelos siempre detectan más brotes que la regla simple, a cambio de más falsas alarmas. En F2 la superan a 2 semanas y empatan a 3. A 4 semanas la regla simple tiene mejor F2: el modelo avisa de casi todo, pero con muchas falsas alarmas.

**La leptospirosis es mucho más difícil de predecir.** Hay pocos casos por provincia (casi siempre 0 a 3 por semana) y solo dos años completos para entrenar, así que el modelo acierta menos de la mitad de los brotes. Aun así detecta el doble que la regla simple a 2 semanas y separa mejor las semanas de riesgo (AUC 0,70 frente a 0,65). Con más años de boletines debería mejorar.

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
