# Sistema de alerta temprana de brotes post-inundación

**Dengue y leptospirosis · Ecuador · Proyecto final de procesamiento masivo de datos**

## 1. Propósito y alcance

Construir un sistema distribuido que integre datos epidemiológicos, climáticos, satelitales y poblacionales para estimar el riesgo de brotes de dengue y leptospirosis por provincia, con **2, 3 y 4 semanas epidemiológicas de anticipación**. El resultado debe permitir priorizar las provincias que requieren intervención mediante un dashboard y un ranking de riesgo.

El proyecto trabajará a nivel provincial (24 provincias). La unidad de análisis es **provincia × semana epidemiológica**; para el modelado se añade la enfermedad y, para las predicciones, el horizonte de anticipación.

- Entrenamiento y validación interna: 2020–2024.
- Prueba temporal final: 2025–2026, hasta la fecha de corte real de los datos disponibles.
- Tecnologías obligatorias: Docker Compose, HDFS, Kafka, Spark, Spark Structured Streaming y Spark MLlib.
- Entregables incluidos en esta fase: repositorio GitHub, código, infraestructura reproducible, pipeline funcional, modelos evaluados y dashboard.
- Fuera del alcance actual: informe académico, video, análisis cantonal opcional y despliegue productivo real para el MSP. No implementar estas tareas por ahora.

El sistema es un prototipo académico de apoyo a decisiones, no un sistema clínico ni una declaración oficial de brotes.

## 2. Equipo y reparto de responsabilidades

El equipo tiene exactamente dos integrantes. **Raúl es el líder técnico y administrador del repositorio**. El nombre del segundo integrante queda pendiente de completar; se lo identifica como Integrante 2.

La división busca equilibrar esfuerzo y dificultad, no simplemente el número de archivos. Cada integrante desarrolla, prueba y documenta su propio código. La responsabilidad sobre la integración final es compartida.

| Área | Raúl — líder | Integrante 2 |
|---|---|---|
| Infraestructura y repositorio | Responsable | Revisión y prueba de instalación |
| Ingesta ambiental | CHIRPS, Sentinel-1, Open-Meteo | Revisión de contratos |
| Ingesta epidemiológica y demográfica | Revisión de contratos | MSP dengue y leptospirosis, población y catálogo provincial |
| Kafka | Configuración, tópicos, productor de clima | Productor de casos reportados |
| Spark batch | Aporta datos y revisa integración | Limpieza, integración y generación de variables |
| Spark MLlib | Revisión de interfaz y consumo | Etiquetado, entrenamiento, validación y evaluación |
| Spark Structured Streaming | Responsable | Entrega funciones de variables y modelos reutilizables |
| Dashboard | Responsable | Entrega datasets históricos y métricas |
| Pruebas | Infraestructura, ambiente, streaming y dashboard | Epidemiología, batch y modelos |
| Integración final | Compartida | Compartida |

### 2.1 Raúl — infraestructura, datos ambientales y sistema en tiempo real

- **R1. Inicialización:** crear el repositorio GitHub, invitar al integrante, establecer estructura inicial, `.gitignore`, `.env.example`, reglas de colaboración y contratos mínimos de datos.
- **R2. Infraestructura:** desarrollar Docker Compose para HDFS (NameNode/DataNode), Kafka, Spark (master/worker o equivalente distribuido), inicialización de HDFS y tópicos, servicios de aplicación y dashboard. Configurar volúmenes, red, healthchecks y dependencias.
- **R3. Datos ambientales:** obtener lluvia CHIRPS, temperatura y humedad Open-Meteo y estimaciones de superficie inundada/agua estancada mediante Sentinel-1 SAR y Google Earth Engine. Agregar a provincia-semana, documentar método espacial, cobertura y calidad, y conservar originales o exportaciones reproducibles.
- **R4. Kafka:** crear los tópicos obligatorios, implementar el productor de `clima` y el mecanismo de replay histórico coordinado con el productor de casos. El clima incluirá las variables ambientales satelitales ya agregadas.
- **R5. Streaming:** consumir `clima` y `casos-reportados` con Spark Structured Streaming, reutilizar la lógica de variables y los modelos del Integrante 2, calcular el riesgo y publicar en `alertas-riesgo`. Gestionar checkpoint, estado histórico, duplicados y datos faltantes.
- **R6. Dashboard:** desarrollar una interfaz con mapa provincial, gráfica de casos frente a lluvia y ranking filtrable por enfermedad y horizonte. Consumir las alertas generadas y los históricos procesados; no inventar datos para suplir resultados ausentes. Aplicar el sistema visual inspirado en Apple Design de la sección 9 y evaluar skills/plugins de diseño antes de implementar la interfaz.

**Resultado esperado:** un clúster reproducible, datos ambientales reales y un flujo de alertas que llega hasta el dashboard.

### 2.2 Integrante 2 — epidemiología, procesamiento batch y modelos

- **I1. Datos MSP:** localizar y descargar las gacetas de dengue y leptospirosis de 2020–2026; crear un extractor reproducible con pdfplumber, Camelot o similar. Gestionar variaciones de formato, distinguir casos semanales de acumulados, evitar duplicaciones por revisiones y registrar la fecha de corte.
- **I2. Cartografía y demografía:** obtener códigos provinciales, límites administrativos y población/área para calcular densidad poblacional. Entregar el catálogo y GeoJSON a Raúl temprano, sin esperar a finalizar todas las gacetas. Documentar año y fuente de la población, áreas y correspondencias.
- **I3. Kafka:** implementar el productor `casos-reportados` con los casos normalizados y el contrato de eventos común. Usar el mecanismo de replay coordinado por Raúl.
- **I4. Spark batch:** limpiar y unir las fuentes por provincia y semana, crear el calendario completo, tratar faltantes y calcular las variables predictoras. Guardar datasets Parquet particionados. Entregar funciones de transformación reutilizables por el streaming.
- **I5. Modelo predictivo:** construir el canal endémico y las etiquetas, entrenar y comparar Random Forest y GBT con Spark MLlib, aplicar validación temporal, evaluar Recall, F1 y AUC, seleccionar modelos y umbrales con datos de validación, y guardar los artefactos en HDFS.
- **I6. Entrega analítica:** exportar métricas, históricos de casos/lluvia, metadatos de modelos y contratos de inferencia para que Raúl pueda conectar el streaming y el dashboard sin reimplementar la lógica estadística.

**Resultado esperado:** datos epidemiológicos trazables, una tabla integrada de calidad y modelos reproducibles listos para inferencia.

### 2.3 Equilibrio estimado de carga

| Bloque | Raúl | Integrante 2 |
|---|---:|---:|
| Repositorio, infraestructura e inicialización | 20% | — |
| Ingesta ambiental / epidemiológica y demográfica | 30% | 35% |
| Kafka y streaming / Kafka y batch | 30% | 25% |
| Dashboard / modelado y evaluación | 15% | 35% |
| Integración y revisión final | 5% | 5% |
| Total de la carga individual | 100% | 100% |

Estos porcentajes son una estimación orientativa de la distribución interna de cada integrante, no horas medidas ni una garantía de igualdad. Revisar el reparto al terminar la primera muestra real de las gacetas y de Sentinel-1, que son los principales riesgos de esfuerzo. Si una fuente presenta dificultades extraordinarias, redistribuir tareas concretas mediante issues sin duplicar responsables.

## 3. Arquitectura propuesta

```mermaid
flowchart TD
    MSP[MSP: gacetas PDF] --> EP[Ingesta epidemiológica]
    ENV[CHIRPS / Sentinel-1 / Open-Meteo] --> CL[Ingesta ambiental]
    GEO[INEC / HDX] --> DIM[Catálogo provincial y población]
    EP --> RAW[HDFS /raw]
    CL --> RAW
    DIM --> RAW
    RAW --> BATCH[Spark batch]
    BATCH --> PROC[HDFS /processed: Parquet]
    PROC --> ML[Spark MLlib: RF y GBT]
    ML --> MOD[HDFS /models]
    PROC --> REP[Replay histórico]
    REP --> KC[Kafka: casos-reportados]
    REP --> KL[Kafka: clima]
    KC --> SS[Spark Structured Streaming]
    KL --> SS
    MOD --> SS
    PROC --> SS
    SS --> KA[Kafka: alertas-riesgo]
    KA --> SINK[Consumidor / persistencia de alertas]
    SINK --> DASH[Dashboard]
    PROC --> DASH
```

Se distinguen dos flujos: **batch**, para construir históricos y entrenar modelos, y **streaming**, para reproducir eventos como si llegaran en tiempo real, generar pronósticos con modelos previamente entrenados y publicar alertas. El streaming no reentrena el modelo por cada mensaje.

Stack propuesto: Python, PySpark, Spark MLlib, Kafka, HDFS, pdfplumber/Camelot, Google Earth Engine, Streamlit y Plotly. Usar GeoJSON para el mapa. La elección de librerías de visualización y el lenguaje no fueron impuestos por el enunciado; se proponen para reducir complejidad en un equipo de dos. Fijar versiones compatibles de Java, Hadoop, Spark, Python y el conector Spark-Kafka tras verificar el clúster; evitar etiquetas `latest`.

## 4. Fuentes y estrategia de ingesta

| Fuente | Datos | Responsable |
|---|---|---|
| [MSP — ejemplo de gaceta ETV 2026](https://www.salud.gob.ec/wp-content/uploads/2026/11/ETV_Gaceta_45.pdf) | Dengue por provincia y semana | Integrante 2 |
| [MSP — ejemplo de eventos zoonóticos 2025](https://www.salud.gob.ec/wp-content/uploads/2025/06/Eventos_Zoo_DNVE-SE-01-25_2025.pdf) | Leptospirosis | Integrante 2 |
| [Sentinel-1 GRD](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S1_GRD) · [Guía UN-SPIDER](https://un-spider.org/advisory-support/recommended-practices/recommended-practice-google-earth-engine-flood-mapping/step-by-step) | Superficie inundada/agua detectada con SAR | Raúl |
| [CHIRPS UCSB](https://www.chc.ucsb.edu/data/chirps) · [ERDDAP](https://coastwatch.pfeg.noaa.gov/erddap/griddap/chirps20GlobalDailyP05.html) · [GEE](https://developers.google.com/earth-engine/datasets/catalog/UCSB-CHG_CHIRPS_DAILY) | Lluvia diaria | Raúl |
| [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) | Temperatura y humedad | Raúl |
| [INEC Geoportal](https://www.ecuadorencifras.gob.ec/documentos/web-inec/Geografia_Estadistica/Micrositio_geoportal/index.html) · [HDX](https://data.humdata.org/dataset/ab3c7592-3b0c-41cd-999a-2919a6b243f2) | Límites, población, área y códigos | Integrante 2 |
| [OPS/PLISA](https://www.paho.org/plisa) · [OpenDengue](https://opendengue.org/data.html) | Contraste y validación complementaria | Integrante 2 |

### Reglas de adquisición

- Crear un manifiesto por fuente con URL, fecha de descarga, periodo, fecha de publicación/corte, versión, estado de extracción y, cuando sea posible, checksum. Conservar los PDF originales y no sobrescribir revisiones sin trazabilidad.
- No asumir que las URL de las gacetas siguen un único patrón. El nombre cambió con los años. Verificar que las tablas realmente contienen la granularidad requerida; no extraer únicamente cifras acumuladas como si fueran semanales.
- Si solo existen acumulados comparables, documentar y validar las diferencias entre cortes. Las revisiones negativas o cambios de definición no se convierten automáticamente en cero. Si no se puede reconstruir una semana, marcarla como faltante. Esto es especialmente importante para leptospirosis.
- Sentinel-1: usar preferentemente VH, una metodología reproducible de clasificación/cambio de agua, máscaras y comparación con agua permanente según corresponda. Registrar cobertura válida y fechas de adquisición. Calcular la superficie en un método de área apropiado. El indicador es una aproximación satelital, no una medición directa de criaderos. No asignar 0% a semanas sin observación válida.
- CHIRPS: agregar lluvia diaria a semana y provincia con método espacial documentado. Para periodos recientes, contemplar UCSB/ERDDAP si la copia de Earth Engine aún no está actualizada.
- Open-Meteo: definir puntos o malla representativos y el método de agregación provincial; si se usa un solo punto, declararlo como aproximación y no como promedio espacial observado. Registrar fechas y unidades.
- Usar población de una referencia temporal explícita (o series anuales disponibles) y área provincial en km². No utilizar una proyección publicada después de la fecha de predicción sin documentar esa limitación.
- Las credenciales de Earth Engine son externas al repositorio. No subir tokens, claves ni archivos de autenticación. Si la cuenta no está habilitada, utilizar fixtures solo para desarrollar y mantener un issue abierto para la ingesta real.

## 5. Estructura del repositorio

Raúl debe crear el siguiente esqueleto antes de que comience el trabajo en paralelo. Los nombres son una convención propuesta; los cambios posteriores requieren coordinación.

```text
alerta-temprana-brotes/
├── README.md
├── docker-compose.yml
├── .env.example
├── .gitignore
├── requirements.txt
├── docker/
│   ├── spark/Dockerfile
│   └── app/Dockerfile
├── config/
│   ├── pipeline.yml
│   └── sources.yml
├── contracts/
│   ├── casos-reportados.schema.json
│   ├── clima.schema.json
│   ├── alertas-riesgo.schema.json
│   └── model-input.schema.json
├── scripts/
│   ├── init-hdfs.sh
│   ├── init-kafka.sh
│   └── smoke-test.sh
├── src/
│   ├── common/                 # Calendario, claves, configuración, validación
│   ├── ingestion/
│   │   ├── epidemiology/       # MSP PDF (Integrante 2)
│   │   ├── geography/          # INEC/HDX (Integrante 2)
│   │   └── environment/        # CHIRPS, SAR, Open-Meteo (Raúl)
│   ├── producers/
│   │   ├── cases.py            # Integrante 2
│   │   ├── climate.py          # Raúl
│   │   └── replay.py           # Raúl, interfaz compartida
│   ├── batch/                  # Integrante 2
│   ├── features/               # Integrante 2; reutilizado en streaming
│   ├── ml/                     # Integrante 2
│   ├── streaming/              # Raúl
│   └── dashboard/              # Raúl
├── data/
│   ├── fixtures/               # Muestra sintética pequeña, versionable
│   └── local/                  # Descargas, excluidas de Git
└── tests/
    ├── unit/
    └── integration/
```

Los directorios vacíos pueden tener `.gitkeep`. Los contratos y configuraciones compartidas no deben quedar como archivos vacíos: definir una primera versión revisada por ambos. La carpeta `data/local/`, modelos pesados, volúmenes, credenciales, cachés y descargas grandes no se versionan.

## 6. Contratos de datos compartidos

### 6.1 Convenciones

- `provincia_id`: código oficial INEC de dos caracteres (`"09"`, por ejemplo); siempre string, no entero. Usar catálogo común en lugar de unir por nombres escritos a mano.
- `anio` y `semana_epi`: enteros del calendario epidemiológico utilizado por el MSP; construir y validar un calendario con fecha de inicio y fin. No asumir que equivale a semanas ISO ni sumar semanas mediante aritmética de enteros al cambiar de año.
- `enfermedad`: `dengue` o `leptospirosis`.
- `event_id`: identificador determinista que incluya tipo, clave natural y versión de fuente. Un replay del mismo registro conserva su identificador.
- `disponible_desde`: fecha/hora en que el dato podía utilizarse, según publicación, adquisición/procesamiento o proxy documentado; no confundirla con la fecha de ocurrencia. Timestamps ISO 8601, normalizados a UTC; calendario local según la fuente.
- `version_fuente` y `fuente`: trazabilidad del dato. `es_sintetico`: booleano obligatorio para separar fixtures y datos reales.
- `null` significa dato desconocido/no disponible; `0` significa cero observado y comprobado. No son intercambiables.
- Validar rangos, unicidad, unidades y tipos. Registros inválidos quedan en cuarentena con motivo; no se descartan silenciosamente.

### 6.2 Esquemas lógicos iniciales

| Dataset / tópico | Clave natural | Campos mínimos adicionales |
|---|---|---|
| `casos-reportados` | provincia_id, anio, semana_epi, enfermedad | casos_semana (int nullable), fuente, version_fuente, disponible_desde, event_id, es_sintetico |
| `clima` | provincia_id, anio, semana_epi | lluvia_mm, temperatura_c, humedad_pct, agua_pct, cobertura_sar_pct, fuente/version por variable y disponibilidad por variable, event_id, es_sintetico |
| `provincias` | provincia_id, anio_referencia | provincia_nombre, poblacion, area_km2, densidad_hab_km2, fuente, disponible_desde |
| `features` | provincia_id, anio, semana_epi, enfermedad | lluvia_lag_1..4, agua_pct, temperatura_c, humedad_pct, casos_lag_1..4, densidad_hab_km2, calidad de datos, fecha_emision |
| `alertas-riesgo` | provincia_id, enfermedad, semana de emisión, horizonte, versión_modelo | anio_objetivo, semana_epi_objetivo, horizonte_semanas, probabilidad_brote, nivel_riesgo, fecha_emision, version_modelo, event_id, es_sintetico |

Los datasets normalizados pueden contener revisiones; para el consumo analítico debe existir una regla explícita de selección de la versión disponible a la fecha de emisión. El tópico `clima` puede emitir actualizaciones parciales por variable; el consumidor combina por clave, versión y disponibilidad, y no convierte valores desconocidos en cero. Las unidades de los porcentajes son 0–100; la probabilidad es 0–1.

Ejemplo **sintético** de evento epidemiológico (no representa datos del MSP):

```json
{
  "event_id": "demo-casos-09-2025-10-dengue-v1",
  "provincia_id": "09",
  "anio": 2025,
  "semana_epi": 10,
  "enfermedad": "dengue",
  "casos_semana": 35,
  "fuente": "fixture",
  "version_fuente": "v1",
  "disponible_desde": "2025-03-15T12:00:00Z",
  "es_sintetico": true
}
```

### 6.3 Almacenamiento en HDFS

```text
/raw/
  msp/dengue/
  msp/leptospirosis/
  chirps/
  sentinel1/
  open_meteo/
  geography/
  population/
/processed/
  casos/anio=YYYY/semana_epi=WW/
  clima/anio=YYYY/semana_epi=WW/
  features/anio=YYYY/semana_epi=WW/
  training/anio=YYYY/semana_epi=WW/
  alertas/anio=YYYY/semana_epi=WW/
  provincias/
  cuarentena/
  checkpoints/
/models/
  dengue/h2/<version>/
  dengue/h3/<version>/
  dengue/h4/<version>/
  leptospirosis/h2/<version>/
  leptospirosis/h3/<version>/
  leptospirosis/h4/<version>/
```

Los datasets tabulares semanales procesados se almacenan en Parquet con `partitionBy("anio", "semana_epi")`. En alertas y features, esas particiones representan la semana de emisión; la semana objetivo es un campo separado. Catálogos estáticos y checkpoints no requieren partición semanal. Guardar ambos algoritmos evaluados y metadatos de selección por enfermedad y horizonte; cada ruta de modelo puede contener subdirectorios `rf`, `gbt` y un manifiesto del modelo elegido.

Mantener fixtures y ejecuciones reales en raíces separadas configurables, por ejemplo `/demo/raw`, `/demo/processed` y `/demo/models` frente a las rutas reales obligatorias. Nunca mezclar sus registros ni métricas.

## 7. Pipeline batch y modelado (Integrante 2)

### 7.1 Construcción de variables

Usar una grilla completa provincia-semana-enfermedad para distinguir semanas faltantes. Integrar por claves normalizadas y construir rezagos sobre el calendario, no sobre la posición de filas dispersas.

| Variable | Definición |
|---|---|
| `lluvia_lag_1` … `lluvia_lag_4` | Lluvia total en mm de cada una de las cuatro semanas anteriores a la de emisión |
| `agua_pct` | Porcentaje del área provincial clasificada como agua relevante para inundación/estancamiento según el método SAR; considerar cobertura válida |
| `temperatura_c`, `humedad_pct` | Promedios semanales de observaciones disponibles al emitir |
| `casos_lag_1` … `casos_lag_4` | Casos de la misma enfermedad y provincia en semanas anteriores, según disponibilidad |
| `densidad_hab_km2` | Población / área en km² |

Se pueden añadir sumas móviles de lluvia, estacionalidad, indicadores de datos faltantes o tendencias. Cualquier imputación, escalado, selección de variables o transformación aprendida se ajusta solo en el conjunto de entrenamiento correspondiente. Guardar un orden y tipo de variables explícito en `model-input.schema.json`.

### 7.2 Etiqueta de brote y prevención de fuga temporal

Para cada provincia, enfermedad y semana epidemiológica objetivo, construir un canal endémico de referencia con los casos históricos disponibles en el periodo de ajuste:

```text
umbral = media_historica + 2 * desviacion_estandar_historica
brote  = 1 si casos_semana_objetivo > umbral
brote  = 0 si casos_semana_objetivo <= umbral
```

Propuesta inicial: calcular la referencia por provincia, enfermedad y semana estacional usando observaciones de años anteriores; usar una ventana estacional de ±2 semanas solo si se adopta explícitamente y se valida su cobertura. Definir desviación estándar, mínimo de observaciones, tratamiento de semana 53 y política de escasez de datos en configuración. No calcular un umbral con una única observación ni convertir referencias insuficientes en etiquetas negativas. Las primeras semanas/años sin referencia suficiente pueden excluirse del entrenamiento etiquetado, manteniéndose como histórico para rezagos. Registrar el porcentaje de etiquetas no calculables y sus causas.

Para una predicción emitida en la semana `t`, el objetivo es si ocurre un brote en `t+h`, con `h` en {2, 3, 4}. Los casos de `t+h` son exclusivamente etiquetas, jamás variables de entrada. Las variables deben estar disponibles en la fecha de emisión; registrar los retrasos del MSP y las fuentes ambientales. Si no se dispone de versiones históricas de publicación, declarar que la evaluación es retrospectiva con limitación de disponibilidad, no una simulación prospectiva exacta.

### 7.3 Entrenamiento y evaluación temporal

1. Construir históricos 2020–2024 y reservar 2025–2026 como prueba final. No usar partición aleatoria (`randomSplit`).
2. Validar con ventanas temporales expansivas dentro de 2020–2024, por ejemplo ajuste hasta 2022 y validación 2023; ajuste hasta 2023 y validación 2024, sujeto a suficiencia real de etiquetas.
3. Ajustar referencias endémicas y transformaciones únicamente con historia disponible en cada corte; para las etiquetas de entrenamiento usar referencias de años previos a la semana etiquetada. Para la evaluación final congelar la referencia de entrenamiento 2020–2024 y no ajustarla con 2025–2026.
4. Excluir de cada conjunto de entrenamiento las filas cuyo objetivo cae fuera de su corte; separar por fecha objetivo y documentar fechas de emisión. El replay de prueba usa modelos ya ajustados, con una emisión posterior al corte real de entrenamiento. No evaluar como prospectivas emisiones previas a ese corte.
5. Comparar Random Forest y Gradient-Boosted Trees de Spark MLlib para cada enfermedad y horizonte. Propuesta inicial: modelos independientes por enfermedad y horizonte, 12 candidatos finales (2 algoritmos × 2 enfermedades × 3 horizontes), además de los ajustes de validación.
6. Evaluar Recall, F1 y ROC-AUC; incluir precisión, matriz de confusión, distribución de clases y, si es posible, PR-AUC. Si falta alguna clase, informar métricas no definidas en lugar de inventar números.
7. Priorizar Recall de la clase brote porque los falsos negativos pueden retrasar acciones preventivas; analizar también falsos positivos y capacidad de intervención. Seleccionar modelo y umbrales en validación, nunca con el test final.
8. Reajustar el modelo elegido con datos de entrenamiento disponibles, evaluar una sola vez el holdout final y guardar artefactos. Semanas objetivo sin datos publicados o aún futuras no se incluyen en métricas.

El manifiesto del modelo debe identificar algoritmo, enfermedad, horizonte, orden de variables, versión, fecha de corte, umbrales de riesgo, métricas, referencia endémica y ruta HDFS. Entregar también la función de preparación de variables para uso batch y streaming.

## 8. Kafka y streaming (Raúl, con productor de casos del Integrante 2)

Tópicos obligatorios: `casos-reportados`, `clima`, `alertas-riesgo`. Las claves Kafka para entradas de provincia-semana pueden incluir la enfermedad en casos; para alertas incluir enfermedad, semana de emisión y horizonte. Definir particiones y factor de replicación compatibles con el número de brokers del clúster.

El replay usa datos normalizados históricos, un reloj lógico común y velocidad configurable. Reproduce la disponibilidad cronológica de los eventos, no simplemente el orden de los archivos. Ambos productores deben compartir el mismo intervalo y fecha de corte, y el replay debe indicar explícitamente si usa fixtures.

El streaming debe:

1. Leer y validar JSON de los dos tópicos de entrada con esquemas explícitos.
2. Consolidar entradas por provincia-semana y enfermedad, respetando disponibilidad y versiones. Almacenar estado/histórico de las últimas semanas y dimensiones necesarias para los rezagos.
3. Ejecutar inferencia en microbatches (por ejemplo, `foreachBatch` con histórico persistido y funciones compartidas), usando solo datos disponibles hasta la emisión. No cargar todo el histórico futuro para generar variables.
4. Cargar desde HDFS los modelos y metadatos seleccionados; emitir predicciones para los tres horizontes configurados cuando las entradas cumplan las condiciones de calidad.
5. Publicar los resultados en `alertas-riesgo`, con niveles bajo, medio y alto determinados por umbrales configurados y definidos mediante validación. No presentar probabilidades como calibradas si no se comprobó su calibración.
6. Mantener checkpoints persistentes, manejar llegadas tardías/revisiones y duplicados. Diseñar el consumidor de alertas para tolerar entrega al menos una vez e identificar la última versión válida; no prometer exactly-once extremo a extremo.
7. Persistir las alertas consumidas desde Kafka en HDFS `/processed/alertas` y hacerlas accesibles al dashboard, mediante un snapshot/servicio de lectura. El dashboard no reemplaza el tópico obligatorio.

Si faltan datos/modelos para una provincia, enfermedad u horizonte, reportar estado sin predicción y el motivo. No asignar automáticamente riesgo bajo. Definir política de actualización de alertas tardías y de cierre de semana en `config/pipeline.yml`.

## 9. Dashboard (Raúl)

El dashboard debe funcionar localmente y mostrar:

- Mapa de Ecuador por provincia con niveles bajo, medio y alto, y un estado diferenciado para provincias sin datos/predicción. Usar el GeoJSON y código provincial suministrados por el Integrante 2.
- Evolución semanal de casos frente a lluvia, con unidades y escalas identificadas; filtro de provincia, enfermedad y rango temporal.
- Ranking descendente de riesgo por enfermedad y horizonte (2, 3 o 4 semanas), mostrando probabilidad estimada, semana objetivo y nivel. No combinar probabilidades de enfermedades diferentes en un ranking global sin una regla de comparabilidad justificada.
- Fecha de corte, última alerta válida, versión de modelo y modo real/demo visibles. Mostrar ausencia de alertas o modelos como estado del sistema, no como un gráfico con valores inventados.

La interfaz consume alertas persistidas desde Kafka y series históricas procesadas. No ejecuta entrenamiento ni calcula un segundo modelo de riesgo independiente.

### 9.1 Dirección visual obligatoria — Apple-inspired design

**Preferencia explícita de Raúl:** los dashboards y demás interfaces visuales del proyecto deben tener una estética minimalista, moderna, sobria y de alta calidad, inspirada en los principios de Apple Design y sus Human Interface Guidelines (HIG). Se busca una interfaz editorial y analítica, no una plantilla genérica de dashboard generado por IA. La inspiración se limita a principios de diseño; no copiar pantallas de Apple, logotipos, recursos propietarios ni depender de fuentes con licencias no verificadas.

| Elemento | Criterio de diseño |
|---|---|
| Composición | Retícula consistente, alineaciones precisas, abundante espacio en blanco y jerarquía clara. Agrupar por significado, no encerrar cada elemento en una tarjeta. |
| Tipografía | Sans serif de sistema, limpia y legible (`-apple-system`, `BlinkMacSystemFont`, `Inter` si está disponible legalmente, `Segoe UI`, `sans-serif`). Títulos sobrios, cifras destacadas y números tabulares en tablas. |
| Paleta | Modo claro como punto de partida: fondo gris muy claro, superficies blancas, texto casi negro, secundarios grises y un único acento de interfaz. Reservar colores semánticos para riesgo y estados. |
| Superficies | Bordes finos, radios moderados y sombras discretas solo cuando aporten jerarquía. Evitar el exceso de tarjetas, píldoras y vidrio esmerilado. |
| Iconografía | Iconos lineales de una sola familia, tamaño y grosor consistentes; usar una biblioteca compatible y con licencia apropiada. No utilizar emojis como iconos funcionales. |
| Movimiento | Transiciones breves y funcionales, si aportan información. Respetar la preferencia de movimiento reducido; evitar animaciones decorativas. |
| Visualización | Mapas y gráficos limpios, leyendas explícitas, ejes legibles, cuadrículas suaves y etiquetas útiles. Priorizar la interpretación de los datos sobre el impacto visual. |
| Accesibilidad | Contraste suficiente (objetivo WCAG 2.2 AA), foco visible, navegación por teclado cuando el componente lo permita y estados que no dependan únicamente del color. |

Tokens de partida **orientativos** (no imponerlos si una revisión de contraste o composición exige ajustes):

```text
background:   #F5F5F7
surface:      #FFFFFF
text:         #1D1D1F
text-muted:   #636366
border:       #D2D2D7
accent:       #0066CC
spacing:      4 / 8 / 12 / 16 / 24 / 32 / 48 px
radius:       8 / 12 / 16 px
```

**Evitar expresamente:** degradados morados o azules como decoración, fondos con brillos neón, glassmorphism generalizado, estética futurista innecesaria, encabezados promocionales gigantes, tarjetas KPI repetitivas, diseños bento arbitrarios, bordes redondeados en exceso, etiquetas en mayúsculas por todas partes, ilustraciones de relleno, iconos redundantes y textos publicitarios generados por IA. No confundir minimalismo con reducir información epidemiológica necesaria.

### 9.2 Composición y experiencia de uso

- Encabezado compacto con el nombre del sistema y la fecha de corte; estado de actualización y modo real/demo visibles, sin hero promocional.
- Controles principales para enfermedad, horizonte y periodo, con selección clara. Mantener los filtros coherentes entre vistas y evitar controles duplicados.
- El mapa provincial y el ranking de intervención son el foco de la vista principal: dar mayor espacio al mapa y disponer el ranking a su lado cuando el ancho lo permita. En pantallas estrechas, apilar de forma natural, sin desbordamiento horizontal.
- Mostrar un conjunto reducido de indicadores relevantes solo si aportan contexto (por ejemplo, provincias con riesgo alto y cobertura de predicciones). No duplicar cifras presentes en el ranking sin necesidad.
- Colocar la evolución de casos y lluvia en una sección secundaria, con escalas y unidades explícitas y una selección de provincia coherente con el mapa.
- Usar colores semánticos consistentes: verde para bajo, ámbar para medio, rojo para alto y gris neutro para ausencia de predicción, acompañados de etiquetas o símbolos accesibles. Diferenciar selección, hover y riesgo; mostrar valores exactos mediante leyendas, tablas o tooltips.
- Diseñar estados de carga, vacío, error, datos incompletos y datos desactualizados. No usar riesgo bajo como sustituto de información faltante. Señalar claramente que la alerta es una estimación académica, no un diagnóstico ni una alerta oficial.
- Priorizar una interfaz de escritorio cuidada, adaptable a portátil y pantallas pequeñas. No sacrificar accesibilidad ni funcionalidad en nombre de la estética.

### 9.3 Protocolo obligatorio para IA — skills, plugins y revisión de diseño

Antes de generar código de frontend o modificar sustancialmente la interfaz, el agente debe:

1. **Inspeccionar el entorno:** comprobar el stack de visualización existente y qué skills, plugins, extensiones, herramientas MCP o integraciones de diseño están realmente disponibles. Consultar su documentación o instrucciones y verificar compatibilidad con el entorno y el stack. No inventar nombres, comandos de instalación ni afirmar que una herramienta está instalada si no se comprobó.
2. **Recomendar herramientas concretas a Raúl:** identificar al menos una opción de diseño frontend/UI/UX que ayude a obtener una interfaz con dirección visual propia, no una plantilla genérica. Cuando resulte útil, añadir una herramienta de revisión visual en navegador (por ejemplo, Playwright o una integración equivalente) y de accesibilidad. Para cada recomendación indicar nombre exacto, función, motivo de elección, disponibilidad (instalada, instalable verificada o no confirmada) y enlace oficial si se ha podido verificar. Priorizar una opción principal y evitar acumular herramientas innecesarias.
3. **Aplicar el skill de diseño adecuado si está disponible:** buscar capacidades de `frontend design`, `UI/UX design`, `design systems` o revisión visual; estos términos son categorías de búsqueda, no nombres de plugins garantizados. Utilizar la documentación oficial Apple Human Interface Guidelines como referencia conceptual, adaptada al contexto de un dashboard web. Si no existe una herramienta adecuada, explicarlo y aplicar manualmente este sistema visual; la ausencia de un plugin no debe bloquear el proyecto. No instalar dependencias ni herramientas externas, conectar cuentas, compartir datos del proyecto con terceros o cambiar de framework sin autorización de Raúl.
4. **Definir antes de programar:** proponer una composición (wireframe o esquema breve), tipografía, tokens, componentes, estados y tratamiento de gráficos/mapa. Centralizar los estilos y documentar las decisiones en `src/dashboard/` (por ejemplo, un `DESIGN.md` y un archivo de tema), evitando estilos dispersos. No generar imágenes decorativas como sustituto de componentes funcionales.
5. **Implementar sobre el stack acordado:** Streamlit + Plotly sigue siendo la propuesta inicial. Personalizar el tema, la configuración de gráficos y los componentes mediante mecanismos soportados; evitar selectores CSS internos frágiles. Si las limitaciones de Streamlit impiden alcanzar el diseño, presentar a Raúl una alternativa justificada (por ejemplo, frontend web independiente con una capa de lectura de alertas), con coste de implementación, mantenimiento e impacto en Docker Compose. No migrar de forma unilateral ni duplicar la lógica predictiva.
6. **Revisar visualmente y probar:** ejecutar la aplicación cuando el entorno lo permita, inspeccionar capturas en tamaños representativos (por ejemplo, 1440, 1024 y 390 px), revisar consistencia, contraste, legibilidad, interacción y estados con datos reales o fixtures identificados. Iterar antes de cerrar el issue. Si el agente no dispone de navegador, capturas o herramientas de prueba, registrar la limitación y dejar la comprobación pendiente; no declarar una revisión que no se realizó.

El objetivo de los skills/plugins es elevar la calidad del diseño y facilitar su verificación, no sustituir los contratos de datos, la funcionalidad del dashboard ni las restricciones de seguridad y reproducibilidad del proyecto. Mantener el diseño como parte de R6 (Raúl), sin trasladar nuevas responsabilidades al Integrante 2.

## 10. Plan de trabajo y dependencias

No se han definido fechas de entrega. Los hitos se ordenan por dependencias, no por semanas ficticias.

| Hito | Raúl | Integrante 2 | Criterio de salida |
|---|---|---|---|
| H0 · Base común | Crear repo, estructura y Compose inicial | Revisar contratos y proponer calendario provincial | Ambos pueden clonar y ejecutar la base |
| H1 · Vertical mínima | Clúster, tópicos y clima de fixture | Catálogo/GeoJSON inicial, casos de fixture y prueba de extracción PDF | Eventos compatibles y HDFS operativo |
| H2 · Datos reales | Ingesta ambiental, SAR y replay | Extracción MSP, población y normalización | Muestras reales de ambas fuentes; cobertura y faltantes medidos |
| H3 · Procesamiento | Streaming y dashboard sobre fixtures/modelo demo | Batch, rezagos, canal endémico y modelos reales | Interfaces de features/modelos estables; Parquet y métricas reales si hay datos suficientes |
| H4 · Integración | Cargar modelos reales, enlazar alertas y dashboard | Validar paridad batch/stream y prueba temporal | Flujo real reproducible con alertas trazables |
| H5 · Verificación | Prueba desde clon limpio y fallos de servicios | Revisión de resultados, leakage y calidad de datos | Cumplimiento de criterios de aceptación por ambos |

Dependencias críticas: (1) catálogo provincial/calendario y contratos, (2) entrega ambiental y epidemiológica normalizada, (3) función compartida de features y metadatos de modelos, (4) alertas persistidas para dashboard. Raúl no debe esperar al entrenamiento real para desarrollar la infraestructura y la interfaz; el Integrante 2 no debe esperar toda la cobertura satelital para construir y probar el batch con fixtures. Sustituir las muestras por datos reales antes de la entrega técnica final.

## 11. Despliegue y comandos previstos

### 11.1 Requisito de reproducibilidad

El objetivo es que un clon limpio pueda levantar el clúster y servicios de aplicación con **un solo comando**:

```bash
docker compose up --build
```

`docker-compose.yml` debe incluir HDFS, Kafka, Spark, inicializadores idempotentes de rutas y tópicos, streaming, persistencia de alertas y dashboard. Los jobs batch/entrenamiento y productores se ejecutarán como servicios definidos o comandos reproducibles según modo. El modo demo inicial deberá poder inicializar fixtures/modelo de demostración sin credenciales externas; puede usar un servicio de bootstrap que se ejecute una sola vez. El modo real requiere datos y modelos preparados y debe reportar claramente cuando no están disponibles. No usar fixtures para afirmar que se completó el entrenamiento real.

### 11.2 Secuencia de operación real propuesta

Los siguientes nombres de servicios y comandos son **interfaces que deben implementarse**, no comandos probados ni disponibles todavía en este README de planificación:

```bash
# Infraestructura y aplicaciones
# Configurar .env desde .env.example para modo real cuando esté disponible.
docker compose up --build -d

# Descargar/normalizar fuentes (trabajos con credenciales si corresponde)
docker compose run --rm ingestion-epi
docker compose run --rm ingestion-geo
docker compose run --rm ingestion-env

# Procesamiento y entrenamiento Spark
docker compose run --rm batch
docker compose run --rm train

# Cargar/recargar modelos seleccionados y comenzar replay temporal
docker compose restart streaming
docker compose run --rm replay

# Revisar funcionamiento y detener
docker compose ps
docker compose logs -f streaming
docker compose down
```

Los servicios de trabajos puntuales deben configurarse para no ejecutarse indiscriminadamente en el arranque normal (p. ej., mediante perfiles de Compose o bootstrap controlado). Las rutas de artefactos y la disponibilidad de modelos deben comprobarse antes de comenzar el replay. Documentar comandos finales conforme al Compose implementado, URLs locales, puertos, recursos requeridos, variables de entorno y procedimiento de reinicio. No exponer Kafka/HDFS públicamente por defecto. No eliminar volúmenes sin advertir la pérdida de datos.

Variables sugeridas en `.env.example`: `APP_MODE`, `HDFS_URI`, `KAFKA_BOOTSTRAP_SERVERS`, `SPARK_MASTER_URL`, `TRAIN_END_DATE`, `DATA_CUTOFF_DATE`, `REPLAY_SPEED`, `MODEL_ROOT`, `PROCESSED_ROOT` y configuración de credenciales externas por ruta/entorno, nunca valores secretos.

## 12. Colaboración con GitHub

- Raúl crea el repositorio, invita al Integrante 2, protege `main` si está disponible y mantiene la configuración común. Ninguno realiza cambios directos a `main` salvo la inicialización acordada.
- Usar ramas de vida corta por tarea: `feat/infra-compose`, `feat/ingest-sentinel`, `feat/extract-msp`, `feat/spark-batch`, `feat/ml-models`, `feat/streaming`, `feat/dashboard`.
- Cada tarea R1–R6 e I1–I6 corresponde a uno o más issues con responsable, entradas, salidas y criterio de aceptación. Usar pull requests, revisión cruzada y pruebas antes de fusionar. No crear ramas permanentes por persona que se integren al final.
- Los cambios de esquema, nombres de tópicos, calendario, rutas HDFS y orden de features se acuerdan antes de modificar interfaces consumidas por el compañero. Versionar contratos y comunicar cambios incompatibles.
- Cada integrante mantiene instrucciones de ejecución y pruebas de su módulo en el README o documentación técnica breve junto al código; no se requiere el informe académico en esta fase.

## 13. Criterios de aceptación técnicos

- [ ] `docker compose up --build` levanta el clúster y las aplicaciones según el modo documentado; healthchecks e inicialización reproducibles desde un clon limpio. (Raúl)
- [ ] HDFS contiene `/raw`, `/processed` y `/models` para el flujo real; los datasets semanales procesados son Parquet particionado. (Ambos)
- [ ] Extracción programática de tablas de gacetas reales de ambas enfermedades, con fuente y fecha de corte, validación manual de una muestra y tratamiento de acumulados/revisiones. (Integrante 2)
- [ ] Lluvia, temperatura, humedad, SAR, densidad poblacional y catálogo geográfico integrados, con cobertura medida; metodología de Sentinel-1 reproducible. (Ambos según fuente)
- [ ] Los tres tópicos Kafka existen; ambos productores emiten eventos válidos con replay histórico coordinado. (Ambos)
- [ ] Spark batch genera variables mínimas con rezagos correctos y sin fuga temporal, incluyendo cambio de año, faltantes y versiones. (Integrante 2)
- [ ] Random Forest y GBT comparados con validación temporal; Recall, F1, AUC y demás métricas definidas reportadas, y modelos seleccionados almacenados en HDFS. (Integrante 2)
- [ ] Spark Structured Streaming consume los dos tópicos, usa modelos/variables comunes y publica alertas en `alertas-riesgo`; pruebas de reinicio, duplicados, eventos tardíos y paridad con batch. (Raúl con apoyo del Integrante 2)
- [ ] Dashboard funcional con mapa, evolución casos/lluvia, ranking y filtros; una alerta de Kafka se refleja en pantalla. (Raúl)
- [ ] Dashboard conforme a la dirección Apple-inspired de la sección 9: sistema visual coherente, ausencia de patrones genéricos de IA, estados accesibles, diseño adaptable y revisión visual documentada; skills/plugins evaluados o limitación registrada. (Raúl)
- [ ] Flujo completo verificado con datos reales suficientes de ambas enfermedades y prueba 2025–2026 hasta la fecha disponible; las brechas de cobertura se muestran sin ocultarlas. (Ambos)
- [ ] Credenciales fuera de Git, fixtures identificados, dependencias fijadas, instrucciones reales de ejecución y pruebas actualizadas. (Ambos)

## 14. Instrucciones para una IA o agente de programación

Este README es la especificación inicial del proyecto. No presupone que el código, los datos, las credenciales, el repositorio remoto o los modelos ya existan. Antes de editar, inspeccionar el árbol del repositorio, el estado de Git, archivos de configuración y contratos existentes. Conservar el trabajo previo del compañero y no cambiar interfaces sin coordinación.

**Si estás trabajando con Raúl y el repositorio todavía está vacío, inicia únicamente H0 y la base de H1:**

1. Crear el esqueleto de directorios, `.gitignore`, `.env.example`, configuración inicial y esquemas JSON de los contratos comunes. Añadir fixtures pequeños, explícitamente sintéticos, para ambas enfermedades y variables ambientales.
2. Crear `docker-compose.yml`, Dockerfiles y scripts idempotentes para HDFS, Kafka y Spark. Usar versiones compatibles, red interna, volúmenes persistentes y healthchecks; evitar credenciales reales y servicios innecesarios.
3. Implementar una prueba de humo que verifique conectividad, creación de rutas HDFS, existencia de tópicos y ejecución de un job simple en Spark. Probar el arranque cuando Docker esté disponible.
4. Documentar comandos efectivamente comprobados y los que sigan pendientes. Si no es posible ejecutar Docker en el entorno del agente, indicarlo expresamente; no afirmar que se levantó el clúster.
5. Dejar los módulos asignados al Integrante 2 como estructura, contrato o stub claramente identificado, sin implementar su trabajo por defecto. Preparar issues/tareas sugeridas y entregar la base para que pueda clonar y trabajar.
6. No crear ni publicar un repositorio remoto, empujar cambios, cargar credenciales o modificar ramas ajenas sin autorización. Proponer nombre `alerta-temprana-brotes` y dejar que Raúl realice o autorice las acciones remotas.

**Para cualquier tarea de dashboard o frontend:** leer las secciones 9.1–9.3 antes de escribir código. Identificar y recomendar a Raúl un skill/plugin de diseño concreto y compatible (y una herramienta de revisión visual si aporta valor), verificando su disponibilidad. Aplicar la dirección Apple-inspired y evitar diseños convencionales generados por IA. No cambiar el stack ni instalar herramientas sin autorización. La elección visual no debe alterar la distribución del trabajo ni los contratos compartidos.

Para tareas posteriores, implementar solo el issue asignado, usar las rutas y contratos de este documento, añadir pruebas y actualizar el estado real. Cuando haya una dependencia no implementada, usar un stub o fixture con comportamiento explícito y no falsificar datos ni resultados. El objetivo de la primera sesión no es construir todo el sistema de una vez, sino entregar una base reproducible que permita que dos personas avancen en paralelo.

**Estado inicial:** planificación. No se ha verificado todavía la disponibilidad completa de los datos MSP, la cuenta de Earth Engine, las versiones de infraestructura, los modelos ni la ejecución de los comandos propuestos. Las decisiones de implementación añadidas aquí son propuestas sujetas a verificación por el equipo; los requisitos obligatorios proceden del enunciado del proyecto.

## 15. Estado de la estructura inicial

El repositorio local contiene el esqueleto, la configuración compartida y cuatro contratos v1 en JSON Schema Draft 2020-12, pendientes de revisión conjunta. `data/fixtures/` contiene dos eventos sintéticos de casos y dos de clima, incluido un ejemplo de actualización parcial. `data/local/` está excluido de Git; se crea localmente cuando hace falta.

En `clima`, cada variable presente lleva una entrada del mismo nombre en `trazabilidad` con fuente, versión y disponibilidad en UTC. Omitir una variable deja intacto su valor anterior; un `null` explícito registra que esa revisión informa un valor desconocido. Para `alertas-riesgo`, `anio` y `semana_epi` representan la emisión. `model-input` describe la fila previa a la imputación y declara el orden propuesto de las variables numéricas en `x-feature-order`, con sus tipos en el esquema.

La validación de fechas usa `FormatChecker` además del sufijo UTC `Z`. El catálogo INEC, la existencia de la semana 53 en un año dado, la diferencia entre semana de emisión y objetivo y la selección de revisiones requieren el calendario o el historial. Se comprobarán en los módulos que consuman estos contratos.

### Verificación local

Con las dependencias de `requirements.txt` disponibles, este comando ejecuta las pruebas desde la raíz del repositorio.

```powershell
python -m unittest discover -s tests/unit -v
```

Se ejecutaron seis pruebas con Python 3.14.3 y las dependencias indicadas. Cubren los esquemas, los fixtures, los límites de los eventos y la coherencia de la configuración. También se verificó con `git check-ignore` que las rutas locales y credenciales de ejemplo quedan excluidas y que `.env.example` y los fixtures se pueden versionar.

### Puntos de partida para el Integrante 2

- Acordar la primera versión de los contratos y proponer el calendario MSP y el catálogo provincial. Usar la sección 6, las referencias de `config/sources.yml` y los esquemas para preparar una tabla de semanas y un catálogo con GeoJSON y códigos coherentes.
- Preparar una prueba de extracción de una gaceta por enfermedad en `src/ingestion/epidemiology/`. La prueba debe distinguir casos semanales de acumulados y dejar constancia de la fuente y del corte.
- Usar `casos-reportados.schema.json` y los fixtures al preparar el productor en `src/producers/cases.py`. Los eventos deben conservar `event_id` durante el replay. La coordinación del reloj lógico se acordará con Raúl antes de integrar ambos productores.

## 16. Infraestructura local de Raúl

El comando de arranque levanta HDFS con un NameNode y un DataNode, Kafka con un broker KRaft y Spark con un master y un worker. Los inicializadores crean las rutas reales y demo de la sección 6 y los tópicos `casos-reportados`, `clima` y `alertas-riesgo` con una partición y una réplica cada uno. Los inicializadores se pueden ejecutar de nuevo. HDFS y Kafka conservan sus datos en volúmenes de Docker. El NameNode solo formatea un volumen vacío. Los servicios funcionan en una red interna sin puertos publicados.

| Componente | Versiones seleccionadas |
|---|---|
| HDFS | Apache Hadoop 3.4.3 y Java 11 en la [imagen de Hadoop](https://hub.docker.com/r/apache/hadoop/tags) |
| Kafka | Apache Kafka 3.9.2 en KRaft y Java 21 en la [imagen oficial](https://kafka.apache.org/downloads.html) |
| Spark | Spark 3.5.8 para Hadoop 3, Scala 2.12, Java 17 y Python 3.10 en la [imagen de Spark](https://hub.docker.com/layers/apache/spark/3.5.8-scala2.12-java17-python3-ubuntu/images/sha256-541b2112c59fadc44639620d77644a2a0131738ec1e7262da56f3c3137d9686e) |
| Spark–Kafka | [Conector `spark-sql-kafka-0-10_2.12:3.5.8`](https://spark.apache.org/docs/3.5.8/structured-streaming-kafka-integration.html), cliente Kafka 3.4.1 |
| Pruebas de contratos | Python 3.11.15 en el servicio opcional `contract-tests` |

### Arranque y prueba desde WSL

Abrir una distribución WSL2 con Docker disponible y ejecutar los comandos desde la raíz de `alerta-temprana-brotes`. Usar como punto de partida 4 CPU y 6 GB de RAM disponibles para Docker. La primera construcción descarga las imágenes y dependencias desde Docker Hub y Maven Central. El perfil de pruebas de contratos también usa PyPI. Hadoop, Kafka, Java y Spark vienen en las imágenes.

```bash
docker compose up --build -d
bash scripts/smoke-test.sh
docker compose ps -a
```

`hdfs-init` y `kafka-init` deben terminar con código 0. La prueba espera los inicializadores, verifica las rutas de HDFS y los tres tópicos, calcula ocho cuadrados en el worker, escribe y lee Parquet en una ruta temporal de demo y comprueba que Structured Streaming puede consultar `clima`. El resultado esperado es una suma de 140 y el mensaje `Prueba de humo superada`. La prueba usa un checkpoint temporal y deja los tópicos sin escrituras.

```bash
docker compose run --rm --build contract-tests
docker compose logs hdfs-namenode hdfs-datanode hdfs-init kafka kafka-init spark-master spark-worker
docker compose down
```

`docker compose down` conserva los volúmenes. Agregar `-v` elimina los datos locales del clúster.

### Verificación y acceso

Se comprobaron `docker compose config --quiet` con la configuración normal y el perfil `tools`, los XML de Hadoop, la sintaxis de Python de la prueba de humo y las seis pruebas unitarias existentes. El arranque real desde esta sesión quedó bloqueado por `permission denied` al acceder al motor Linux de Docker Desktop. WSL devolvió `E_ACCESSDENIED` al intentar iniciar la distribución. La construcción de imágenes y la compatibilidad de los servicios en ejecución siguen pendientes de la prueba de humo.

Para ejecutar la prueba desde WSL, la terminal debe poder abrir la distribución y ejecutar `docker info` con acceso al motor. Si se usa Docker Desktop, activar la integración para esa distribución en **Settings → Resources → WSL Integration**. El acceso al proyecto y a las imágenes de referencia se puede realizar desde la carpeta de trabajo de Windows.

### Segmentos siguientes de Raúl

1. **Infraestructura.** Completar la prueba de humo con acceso al motor.
2. **Ingesta ambiental.** Obtener lluvia de CHIRPS, temperatura y humedad de Open-Meteo y superficie de agua detectada con Sentinel-1. Registrar la cobertura y publicar la primera muestra conforme al contrato de clima.
3. **Flujo de alertas.** Coordinar el replay con el productor de casos y conectar Structured Streaming a las variables y los modelos compartidos.
4. **Dashboard.** Usar las capturas de `Referencias_visuales` y aplicar la revisión de diseño de la sección 9 antes de implementar la interfaz.
