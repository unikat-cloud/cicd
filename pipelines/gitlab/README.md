# GitLab-Bausteine

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

## Zweck

Dieses Verzeichnis enthaelt die Bausteine fuer zwei getrennte Pipelines: die
Image-Pipeline in der Root-Pipeline `.gitlab-ci.yml` und die Update-Pipeline in
`pipelines/gitlab/image-updates.gitlab-ci.yml`. Die Update-Pipeline wird aus der
Root-Pipeline ueber einen Trigger gestartet, damit Schedule und
Commit-Pipeline auseinanderfallen. Jeder Job ist nur in einer der beiden
Pipelines definiert; es gibt keine doppelten Jobs.

| Ordner | Inhalt |
| --- | --- |
| `image-app/` | HTTP-Beispiel-App, Dockerfile und Pytest-Tests fuer `test:image-app`, `build:image-app`, `scan:image-app` und `smoke:image-app`. |
| `image-update-manager/` | Update-Pruefung mit Regeln und CLI-Flags fuer `check_image_updates` und `notify_major_updates`. |

| Vorlage | Stand | Zweck |
| --- | --- | --- |
| Root-Pipeline | 2026-12-12 | Image-Build und Checks |
| Deploy-Vorlage | 2026-12-12 | Coolify-Deploy |
| Update-Pipeline | 2026-12-12 | Image-Updates |

## Image-Pipeline

| Stage | Job(s) | Aufgabe |
| --- | --- | --- |
| `verify` | `test:image-app` | Pytest in `pipelines/gitlab/image-app`. |
| `build` | `build:image-app` | Docker buildx mit Registry-Cache; Tags fuer Commit-SHA und `latest`. |
| `scan` | `scan:image-app`, `smoke:image-app` | Trivy: niedrige Stufen ohne Abbruch, HIGH/CRITICAL mit Abbruch. Der Compose-Smoke-Test startet den gebauten Image-Container und prueft `/health`. |
| `deploy` | `deploy:test`, `deploy:prod` | Coolify-Deploy mit Status-Poll und Smoke-Test. |

Die Image-Pipeline ist in `.gitlab-ci.yml` definiert. Bei einem Schedule oder
einer Web-Pipeline mit `UPDATE_PIPELINE=true` werden ihre App-Jobs nicht
ausgefuehrt; stattdessen startet der Trigger die Update-Pipeline.

## Update-Pipeline

| Stage | Job(s) | Aufgabe |
| --- | --- | --- |
| `check_updates` | `check_image_updates`, `check_image_updates_manual` | Vorschlaege und Major-Meldung als JSON-Artefakte. |
| `notify` | `notify_major_updates` | Webhook mit Header, nur bei vorhandener Major-Datei. |

Die Update-Pipeline ist in `pipelines/gitlab/image-updates.gitlab-ci.yml`
definiert. Sie wird ueber den Job `image-updates:trigger` gestartet: durch einen
Schedule oder bei einer Web-Pipeline mit `UPDATE_PIPELINE=true`. Ohne einen
dieser Ausloeser laeuft sie nicht.

## Variablen

| Variable | Verwendung |
| --- | --- |
| `CI_REGISTRY`, `CI_REGISTRY_USER`, `CI_REGISTRY_PASSWORD`, `CI_REGISTRY_IMAGE` | Registry-Login und Image-Tags aus der GitLab-Umgebung. |
| `REGISTRY_BASE_URL` | Registry-Vorlage fuer den Image-Update-Manager; ohne Wert erfolgen keine Abfragen. |
| `UPDATE_PIPELINE` | Schalter in der Web-Pipeline; mit dem Wert `true` wird die Update-Pipeline ausgeloest. |
| `N8N_WEBHOOK_URL` | Ziel der Major-Updates-Benachrichtigung. |
| `N8N_WEBHOOK_HEADER_NAME`, `N8N_WEBHOOK_HEADER_VALUE` | Header fuer den Webhook-Aufruf. |
| `COOLIFY_API_URL`, `COOLIFY_TOKEN` | API-Basis und Zugang fuer den Deploy. |
| `COOLIFY_APP_UUID_TEST`, `COOLIFY_APP_UUID_PROD` | `APP_UUID` der Zielanwendungen je Umgebung. |
| `DEPLOY_URL_TEST`, `DEPLOY_URL_PROD` | Live-URLs fuer den Smoke-Test. |

Alle Werte mit Ausnahme der von GitLab automatisch gesetzten Variablen
gehoeren in geschuetzte CI-Variablen, nicht in Dateien dieses Repositories.

## Verweise

- [Root-Pipeline](../../.gitlab-ci.yml)
- [Update-Pipeline](image-updates.gitlab-ci.yml)
- [Coolify-Ablauf](../coolify/README.md)
- [Deploy-Regeln](../coolify/deploy.md)
