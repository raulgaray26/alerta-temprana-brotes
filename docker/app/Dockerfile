FROM python:3.11.15-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /opt/proyecto
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY config config
COPY contracts contracts
COPY data/fixtures data/fixtures
COPY tests/unit tests/unit

USER 10001:10001
CMD ["python", "-m", "unittest", "discover", "-s", "tests/unit", "-v"]
