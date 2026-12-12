# Qué falta y de quién es

## Integrante 2

Ya está hecho de su parte: calendario epidemiológico, mapa y población (I2), casos de dengue 2021–2026 (parte de I1), productor de casos (I3), limpieza y variables (I4), y modelos base Random Forest y GBT (I5).

Le falta:

1. **Leptospirosis. Hecho.** Los casos están en `data/curado/casos_leptospirosis.csv`, generado con `src/ingestion/extraer_leptospirosis.py`. Los casos de una semana son la resta de los acumulados de dos boletines seguidos.
   - Cobertura: 2021 solo SE 25-26; 2022 SE 23-28, 30-33, 42-47 y 49-52; 2023 SE 5-52 sin 13, 28-30 y 38; 2024 SE 1-52 sin 6-14 y 16; 2025 SE 1-53 sin 23-25 y 47; 2026 SE 1-48 completo.
   - En las semanas sin dato, `casos_semana` queda vacío, no 0. También queda vacío si falta el boletín anterior o si el acumulado baja (12 filas, la más grave 2026 SE 27 Manabí, donde el PDF del MSP trae 7 en vez de unos 116).
   - No se pudieron leer 2023 SE 1-4 (PDF sin texto, es una imagen) ni 2025 SE 23-25 (la tabla no aparece en el texto). El resto de huecos son boletines que no están en el portal.
   - Pendiente: decidir con Raúl desde qué fecha se entrena (mediados de 2022, buscar los boletines que faltan en OPS/PLISA, o aceptar menos historia).
2. **Dengue de 2020.** No está en la gaceta actual; hay que buscarlo en gacetas viejas. Es opcional.
3. **Revisar el modelo.** Entender y poder explicar por qué se prioriza el recall, y si conviene otro umbral a 4 semanas.

## Los dos

- Informe APA 7 de 15 a 20 páginas.
- Video de hasta 10 minutos.
