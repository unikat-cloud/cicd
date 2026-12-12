# Umstellung auf GitHub Actions

Die Vorlage ist auf GitLab CI zugeschnitten. Die Root-Pipeline `.gitlab-ci.yml`
ist an unsere echte GitLab-Kette angelehnt. Eine KI kann bei der Umstellung
auf GitHub Actions unterstützen, aber die Übersetzung ist **nicht 1:1**.
Jede generierte Workflow-Datei muss von einem Menschen geprüft werden
(**Review-Pflicht**).

## Zuordnung

| GitLab | GitHub Actions |
| --- | --- |
| `.gitlab-ci.yml` | `.github/workflows/*.yml` |
| `stages` | `jobs` (Reihenfolge über `needs`) |
| `variables` | `vars` und `secrets` |
| `runner` / `tags` | `runs-on` (z. B. `self-hosted`) |
| `artifacts` | `actions/upload-artifact` / `download-artifact` |
| `environment` | Environment Protection Rules |
| `include` / `extends` | Reusable Workflows (`workflow_call`) |

## Wichtige Unterschiede

- Das Runner-Modell weicht ab: GitLab-Runner-Tags entsprechen nicht direkt
  `runs-on`; `self-hosted` muss bewusst gewählt werden.
- Secrets werden in GitHub unter `secrets` gepflegt, nicht in `.env`-Dateien.
- Environment-Schutz (Required Reviewers, Deployment Branches) wird in den
  Projekteinstellungen konfiguriert, nicht in der YAML.
- Artefakte haben andere Aufbewahrungsregeln; die Commit-SHA sollte weiterhin
  im Namen geführt werden.

## KI-Hinweis und Review-Pflicht

Eine KI darf Entwürfe für Workflows erstellen. Vor dem Merge gilt:
YAML validieren, Secrets und Runner prüfen, Deploy- und Healthcheck-Schritte
manuell gegen die Umgebung abgleichen. Ohne Review keine Übernahme.
