# 1) Compila el frontend de React. 2) Lo sirve FastAPI junto con la API.
FROM node:24-slim AS web
WORKDIR /web
COPY src/dashboard/web/package.json src/dashboard/web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY src/dashboard/web ./
RUN npm run build

FROM python:3.11.15-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/proyecto
WORKDIR /opt/proyecto
COPY src/dashboard/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY src src
COPY contracts contracts
COPY data/curado data/curado
COPY --from=web /web/dist /opt/proyecto/web
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "src.dashboard.api:app", "--host", "0.0.0.0", "--port", "8000"]
