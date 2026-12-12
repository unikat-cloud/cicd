# Mehrstufiger Build: die Teststufe prueft den Quellcode, die Laufzeitstufe
# enthaelt nur die Anwendung und laeuft als nicht-root-Benutzer.

FROM python:3.12-slim AS build

WORKDIR /src
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY app.py .
COPY tests/ tests/
RUN pytest -q


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY --from=build /src/app.py .

RUN groupadd --system app \
 && useradd --system --gid app --no-create-home app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["python", "app.py"]
