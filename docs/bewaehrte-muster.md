# Bewährte Muster

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

- **Geschützte Variablen** – Webhook-Adresse, Token und Healthcheck-Adresse
  liegen in geschützten CI-Variablen, nie im Repository.
- **Commit-gebundene Artefakte** – Artefaktnamen enthalten die Commit-SHA, damit
  Build und Deploy demselben Stand zugeordnet werden können.
- **Healthcheck nach Deploy** – Ein Deploy gilt erst nach erfolgreichem
  Healthcheck als abgeschlossen; ein Fehlschlag wird sichtbar gemacht.
- **Linkcheck als Gate** – Ein Linkcheck läuft vor dem Merge und blockiert bei
  Fehlern; tote Links bleiben nicht unbemerkt.
- **Restore-Drill** – Regelmäßig wird eine Wiederherstellung geprobt, damit
  Backups im Ernstfall funktionieren.
- **Branches test/main** – Auf `test` wird gebaut und geprüft, auf `main`
  wird deployt. Der Deploy bleibt manuell ausgelöst.

## Image-Updates

Die Umsetzung liegt unter
[pipelines/gitlab/image-update-manager](../pipelines/gitlab/image-update-manager/).
Der Aufruf erfolgt aus der Update-Pipeline in
[pipelines/gitlab/image-updates.gitlab-ci.yml](../pipelines/gitlab/image-updates.gitlab-ci.yml),
die von der Root-Pipeline getriggert wird. Das Skript erzeugt Vorschläge als
JSON; ein automatischer Deploy findet nicht statt.

- **Vorschlag aus der CI** – Die CI meldet verfügbare Image-Updates als
  Vorschlag; die Übernahme bleibt eine bewusste Entscheidung.
- **Ausnahmen versioniert** – Ausnahmen für einzelne Images oder Versionen
  liegen in einer versionierten Datei und bleiben nachvollziehbar.
- **Major-Updates nur mit Freigabe** – Versionssprünge werden gesondert
  gemeldet und erst nach manueller Freigabe übernommen.
- **Keine Registry-Zugangsdaten im Repo** – Zugangsdaten gehören in geschützte
  CI-Variablen, nie in Dateien.

### Schalter des Image-Update-Managers

| Schalter | Bedeutung |
| --- | --- |
| `--calver-dirs <VERZEICHNIS> …` | Verzeichnisse, deren Images kalenderbasierte Versionen (CalVer) verwenden. Für sie werden Tags nach diesem Schema verglichen, nicht nach SemVer. |
| `--max-minor-step <ZAHL>` | Obergrenze für den Minor-Sprung eines Vorschlags. Größere Sprünge werden nicht als gewöhnlicher Vorschlag übernommen, sondern gesondert gemeldet. |
| `--patch-only-images "<MUSTER>" …` | Image-Muster, für die ausschließlich Patch-Updates vorgeschlagen werden. Minor- und Major-Sprünge werden für diese Images nicht vorgeschlagen. |
| `--exclude-dirs <VERZEICHNIS> …` | Verzeichnisse, die vollständig aus der Prüfung genommen werden; für sie entstehen keine Vorschläge. |
| `--resolve-beta <DATEI> …` | Angegebene Compose-Dateien werden auch auf Beta- bzw. Vorab-Tags geprüft. Solche Tags werden dort aufgelöst statt pauschal übersprungen. |
| `--report-major-updates` | Major-Updates werden in einen gesonderten Bericht geschrieben und gemeldet. Es folgt kein automatischer Deploy. |

Die Schalter werden in der Update-Pipeline kombiniert. Die konkreten Werte für
Verzeichnisse, Muster und Dateien gehören in die Pipelines-Konfiguration; die
Tabelle erklärt nur die Bedeutung der Schalter.
