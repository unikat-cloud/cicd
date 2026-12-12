# CI/CD – Vorlage (GitLab → Coolify)

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

## Zweck

Dieses Repository enthält Vorlage- und Beispielmaterial für CI/CD mit
**GitLab CI** als ausführender Pipeline und **Coolify** als Deploy-Ziel. Die
Dateien sind Entwürfe ohne produktive Zugangsdaten: echte Webhook-Ziele,
Tokens, Konten und IDs gehören in geschützte CI-Variablen der Umgebung, nicht
ins Repository.

Die kanonische Pipeline liegt im Wurzelverzeichnis und ist an unsere echte
GitLab-Kette angelehnt. Die Verzeichnisse unter `pipelines/` liefern die
Skripte und Beschreibungen, die diese Pipeline aufruft.

> Die Umstellung auf GitHub Actions kann eine KI unterstützen, ist aber **keine
> 1:1-Übersetzung**: Runner-Modell, Secrets-Verwaltung, Artefakte und
> Environment-Schutz unterscheiden sich. Siehe
> [docs/github-umstellung.md](docs/github-umstellung.md).

## Aufbau

Die Vorlagen und Beispiele in diesem Repository haben den Stand 2026-12-12.

| Pfad | Zweck |
| --- | --- |
| `.gitlab-ci.yml` | Kanonische Root-Pipeline mit Prüfen, Bauen, Scannen und Deploy; steuert die Image-Pipeline und den Trigger. |
| `pipelines/gitlab/image-updates.gitlab-ci.yml` | Update-Pipeline mit Update-Prüfung und Benachrichtigung; wird aus der Root-Pipeline getriggert. |
| `pipelines/gitlab/` | GitLab-Bausteine: Image-App und Image-Update-Manager mit Skripten, Konfiguration und Tests. |
| `pipelines/coolify/` | Beschreibung des Webhook-Ablaufs bis zum Healthcheck und der Deploy-Regeln. |
| `docs/` | Übergreifende Dokumentation: bewährte Muster und GitHub-Umstellung. |

Die Image-Pipeline und die Update-Pipeline sind getrennt: Die Image-Pipeline
liegt in `.gitlab-ci.yml`, die Update-Pipeline in
`pipelines/gitlab/image-updates.gitlab-ci.yml`. Ein Trigger startet die
Update-Pipeline nur bei einem Schedule oder bei einer Web-Pipeline mit
`UPDATE_PIPELINE=true`. Dadurch fallen Schedule und Commit-Pipeline
auseinander.

Die `scan`-Stage enthält den Trivy-Scan (`scan:image-app`) und den
Compose-Smoke-Test (`smoke:image-app`).

## Schnellstart

1. Repository klonen. Eine Versionsdatei für Umgebungswerte wird im
   Repository nicht benötigt; Werte kommen aus der Umgebung.
2. Für die lokale Prüfung in `pipelines/gitlab/image-app/` die Abhängigkeiten
   installieren und die Tests ausführen.
3. Für den Image-Update-Manager in
   `pipelines/gitlab/image-update-manager/` die Tests mit gemockter Registry
   ausführen. Ohne konfigurierte Registry-Adresse findet kein Netzwerkzugriff
   statt.
4. Änderungen committen. Die Root-Pipeline in `.gitlab-ci.yml` übernimmt
   Prüfung, Build und – passend zu ihren Regeln – den Deploy.

## Konfiguration

- Webhook-Ziel und Token werden als geschützte CI-Variablen gesetzt und nicht
  in Dateien eingetragen.
- Der Image-Update-Manager erzeugt Vorschläge als JSON und löst keinen Deploy
  aus. Die Bedeutung seiner Schalter steht in
  [docs/bewaehrte-muster.md](docs/bewaehrte-muster.md).
- Konkrete Deploy-Regeln und der Ablauf des Webhooks stehen in
  [pipelines/coolify/deploy.md](pipelines/coolify/deploy.md) und in der
  Root-Pipeline.

## Sicherheit

Es werden **keine** echten Webhook-Adressen, Tokens, Konten oder IDs
eingecheckt. Alle sensiblen Werte gehören in geschützte CI-Variablen bzw. in
eine lokale, nicht versionierte Umgebungsdatei. Registry-Zugangsdaten bleiben
ebenfalls außerhalb des Repositories.

## Verweise

- [Bewährte Muster](docs/bewaehrte-muster.md)
- [Umstellung auf GitHub Actions](docs/github-umstellung.md)
- [GitLab-Pipeline](pipelines/gitlab/README.md)
- [Coolify-Webhook](pipelines/coolify/README.md)
- [Änderungsprotokoll](CHANGELOG.md)
