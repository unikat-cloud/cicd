# Docker-Image bauen und testen

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

Generisches, minimales Beispiel: ein HTTP-Dienst ohne Framework wird als Image
gebaut und automatisiert geprueft. Dieses Beispiel liegt unter
`pipelines/gitlab/image-app/`. Alle Schritte laufen lokal oder in einer
CI-Umgebung ohne externe Abhaengigkeiten ausser der Basis-Image-Quelle aus.

## Dateien

- `app.py`: HTTP-Dienst mit `/health` und `/version`, nur Standardbibliothek.
- `requirements.txt`: Pytest als einzige Test-Abhaengigkeit.
- `tests/test_app.py`: Pytest-Tests fuer beide Endpunkte und einen unbekannten Pfad.
- `Dockerfile`: mehrstufiger Build. Die Teststufe fuehrt Pytest aus; die
  Laufzeitstufe enthaelt nur die Anwendung und laeuft als nicht-root-Benutzer.
- `.dockerignore`: haelt CI-Dateien, Tests und Cache-Artefakte aus dem
  Build-Kontext heraus.
- `docker-compose.test.yml`: Start des Image mit Healthcheck und Smoke-Test.

Dieses Verzeichnis enthaelt bewusst kein eigenes `.gitlab-ci.yml`. Die Jobs
`test:image-app`, `build:image-app` und `scan:image-app` kommen aus der
kanonischen Root-Pipeline im Wurzelverzeichnis des Repositories.

## Befehle

```sh
pip install -r requirements.txt
pytest -q
docker build --target runtime -t beispiel-app:test .
docker compose -f docker-compose.test.yml up -d --build
docker compose -f docker-compose.test.yml run --rm smoke
docker compose -f docker-compose.test.yml down --volumes --remove-orphans
```

Der Ablauf entspricht dem, was die Root-Pipeline in den Jobs `test:image-app`,
`build:image-app` und `scan:image-app` ausfuehrt; diese raeumen unabhaengig vom
Ergebnis auf.

## Geprueft wird

- `/health` antwortet erfolgreich mit einem OK-Status.
- `/version` liefert eine Versionsangabe.
- Ein unbekannter Pfad liefert einen Fehlerstatus.
- Der Container laeuft als nicht-root-Benutzer und wird vom Healthcheck als
  gesund gemeldet; der Smoke-Test ruft `/health` ueber das Compose-Netz auf.
