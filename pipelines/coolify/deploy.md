# Deploy-Regeln (Coolify)

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

## Zweck

Diese Datei ergaenzt [README.md](README.md) um die konkreten Regeln der beiden
Deploy-Jobs. Sie beschreibt, wann ein Job laeuft, welche Variablen zwingend
gesetzt sein muessen und wie das Ergebnis geprueft wird.

## Stages

| Stage | Job | Regel |
| --- | --- | --- |
| `deploy` | `deploy:test` | Laeuft bei Push auf den Branch `test`; `resource_group: test`. |
| `deploy` | `deploy:prod` | Laeuft manuell auf dem Standardbranch oder bei Tag; `resource_group: production`. |

Beide Jobs nutzen dieselbe Vorlage und unterscheiden sich nur in `APP_UUID`,
Smoke-Test-Ziel, `resource_group` und Regel.

## Pflichtvariablen

| Variable | Fehlt sie, ... |
| --- | --- |
| `COOLIFY_TOKEN` | ... bricht der Job vor dem API-Aufruf ab (Exit 1). |
| `APP_UUID` | ... gibt es kein Ziel fuer das Deployment (Exit 1). |
| `COOLIFY_API_URL` | ... ist kein Aufruf der Coolify-API moeglich (Exit 1). |
| `DEPLOY_URL` | ... ist der Smoke-Test nicht ausfuehrbar (Exit 1). |

`APP_UUID` und `DEPLOY_URL` werden in den Jobs aus `COOLIFY_APP_UUID_TEST` /
`COOLIFY_APP_UUID_PROD` bzw. `DEPLOY_URL_TEST` / `DEPLOY_URL_PROD` gesetzt.
Es gibt keinen Fallback-Wert im Repository.

## Ablauf im Job

1. Pflichtvariablen pruefen; bei Fehler sofort `exit 1`.
2. `POST ${COOLIFY_API_URL}/deploy?uuid=${APP_UUID}&force=false` mit
   `Authorization: Bearer ${COOLIFY_TOKEN}`.
3. `deployment_uuid` aus der Antwort lesen; fehlt sie, `exit 1`.
4. Status abfragen: `finished` beendet den Poll erfolgreich; `failed`,
   `error`, `cancelled` und `cancelled-by-user` beenden ihn mit Fehler.
   Nach 60 Versuchen zu je 10 Sekunden gilt der Poll als fehlgeschlagen.
5. Smoke-Test gegen `DEPLOY_URL`: sechs Versuche, erst HTTP 200 gilt als
   Erfolg, sonst `exit 1`.

`force=false` vermeidet einen zusaetzlichen Build, wenn Coolify denselben
Commit bereits deployt.

## Variablen

| Variable | Herkunft |
| --- | --- |
| `COOLIFY_API_URL`, `COOLIFY_TOKEN` | Geschuetzte CI-Variablen. |
| `COOLIFY_APP_UUID_TEST`, `COOLIFY_APP_UUID_PROD` | Geschuetzte CI-Variablen, werden auf `APP_UUID` abgebildet. |
| `DEPLOY_URL_TEST`, `DEPLOY_URL_PROD` | Geschuetzte CI-Variablen, werden auf `DEPLOY_URL` abgebildet. |

## Verweise

- [Coolify-Uebersicht](README.md)
- [GitLab-Bausteine](../gitlab/README.md)
- [Root-Pipeline](../../.gitlab-ci.yml)
