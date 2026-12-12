# Coolify-Deploy

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

## Zweck

Dieses Verzeichnis beschreibt den Deploy-Teil der kanonischen Pipeline:
Ausloesen des Coolify-Deployments, Pruefen seines Status und Smoke-Test gegen
die Live-URL. Echte Adressen, UUIDs und Tokens stehen nicht im Repository,
sondern in geschuetzten CI-Variablen.

## Stages

| Stage | Job(s) | Aufgabe |
| --- | --- | --- |
| `check_updates` | `check_image_updates` | Erzeugt `proposals.json` und `major-updates.json`. |
| `notify` | `notify_major_updates` | Sendet `major-updates.json` per Webhook, sofern die Datei existiert. |
| `deploy` | `deploy:test`, `deploy:prod` | Loest das Deployment aus, pollt den Status, prueft die Live-URL. |

Die Stufen `verify`, `build`, `package` und `scan` liegen ausserhalb des
Coolify-Teils und sind in [pipelines/gitlab/README.md](../gitlab/README.md)
beschrieben.

## Ablauf

1. `deploy:test` oder `deploy:prod` prueft die Pflichtvariablen. Fehlt eine,
   bricht der Job mit Exit-Code 1 ab.
2. Ein `POST` an `${COOLIFY_API_URL}/deploy?uuid=${APP_UUID}&force=false` mit
   `Authorization: Bearer ${COOLIFY_TOKEN}` liefert eine `deployment_uuid`.
3. Der Status wird ueber `${COOLIFY_API_URL}/deployments/${deployment_uuid}`
   abgefragt, bis `finished` erreicht ist. `failed`, `error` und
   Abbruch-Status beenden den Job mit einem Fehler.
4. Der Smoke-Test ruft `${DEPLOY_URL}` auf; erst HTTP 200 gilt als Erfolg.
   `resource_group` verhindert parallele Deployments derselben Umgebung.

## Variablen

| Variable | Verwendung |
| --- | --- |
| `COOLIFY_API_URL` | API-Basis von Coolify ohne echten Wert im Repository. |
| `COOLIFY_TOKEN` | Bearer-Token fuer die API-Aufrufe. |
| `COOLIFY_APP_UUID_TEST`, `COOLIFY_APP_UUID_PROD` | Herkunft der APP_UUID je Umgebung. |
| `DEPLOY_URL_TEST`, `DEPLOY_URL_PROD` | Smoke-Test-Ziel je Umgebung. |
| `N8N_WEBHOOK_URL` | Ziel der Benachrichtigung bei Major-Updates. |
| `N8N_WEBHOOK_HEADER_NAME`, `N8N_WEBHOOK_HEADER_VALUE` | Header des Webhook-Aufrufs. |

Einzelheiten zu Regeln und Zeitlimits stehen in [deploy.md](deploy.md).
