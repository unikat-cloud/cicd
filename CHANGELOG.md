# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei
dokumentiert.

## [Unreleased]

- Update-Mechanismus in eigene Pipeline getrennt.
- Compose-Smoke-Test in der Pipeline verdrahtet und leere package-Stage entfernt.
- Umbau auf eine kanonische Root-Pipeline `.gitlab-ci.yml`; die Jobs werden
  zentral gesteuert, eigene Teil-Pipelines in Beispielverzeichnissen entfallen.
- Neue Struktur: `pipelines/gitlab/` für die GitLab-Bausteine,
  `pipelines/coolify/` für den Webhook-Ablauf und `docs/` für die
  übergreifende Dokumentation. Die Dokumentation verweist auf die neuen Pfade.
- Image-Update-Manager an die echten Schalter angepasst: `--calver-dirs`,
  `--max-minor-step`, `--patch-only-images`, `--exclude-dirs`, `--resolve-beta`
  und `--report-major-updates`. Die Bedeutung der Schalter steht in
  `docs/bewaehrte-muster.md`.

## 0.1.0 – 2026-12-12

- Initiale Entwürfe für GitLab-CI-Beispiele und Coolify-Webhook.
- Vorlagen für Umgebungsvariablen, Check-Skript und Dokumentation.
- Hinweise zur Umstellung auf GitHub Actions und zu bewährten Mustern.
