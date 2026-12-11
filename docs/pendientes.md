# Qué falta y de quién es

## Integrante 2

Ya está hecho de su parte: calendario epidemiológico, mapa y población (I2), casos de dengue 2021–2026 (parte de I1), productor de casos (I3), limpieza y variables (I4), y modelos base Random Forest y GBT (I5).

Le falta:

1. **Leptospirosis.** Sacar los casos de las gacetas de Eventos Zoonóticos del MSP y guardarlos en `data/curado/casos_leptospirosis.csv`, con las mismas columnas que `casos_dengue.csv`. Hacen falta las semanas desde 2021 para poder entrenar. No hay que tocar código: el sistema detecta el archivo solo. Los PDF se listan en `https://www.salud.gob.ec/wp-json/wp/v2/media?search=zoonotic&per_page=100`. Traen el acumulado del año por provincia: los casos de una semana son la resta entre dos boletines seguidos.
2. **Dengue de 2020.** No está en la gaceta actual; hay que buscarlo en gacetas viejas. Es opcional.
3. **Revisar el modelo.** Entender y poder explicar por qué se prioriza el recall, y si conviene otro umbral a 4 semanas.

## Raúl

1. **Agua estancada con Sentinel-1.** El sistema funciona sin ella, pero el profesor la pide.
   1. Regístrate en https://earthengine.google.com con tu cuenta de Google. Elige uso no comercial o académico.
   2. Abre https://code.earthengine.google.com y pega todo el archivo `data/local/sentinel1/agua_sentinel1.js`. Pulsa **Run**. Captura el mapa para el informe.
   3. En la pestaña **Tasks** pulsa **Run** en las 7 tareas. Cada una deja un CSV en tu Google Drive.
   4. Descarga los 7 CSV a `data/local/sentinel1/`.
   5. Une los datos con `python -m src.ingestion.environment.consolidar` y reentrena con los comandos del README.

   Si el archivo `.js` no existe, se genera con `python -m src.ingestion.environment.sentinel1_gee`. El script aún no se ha probado en Earth Engine porque requiere la cuenta.

## Los dos

- Informe APA 7 de 15 a 20 páginas.
- Video de hasta 10 minutos.
