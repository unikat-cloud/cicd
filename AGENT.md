# AGENT.md – Arbeitsanleitung für Agenten und Mitarbeitende

Stand: 2026-12-12

Diese Datei gilt für alle, die in diesem öffentlichen Repository unter MIT-Lizenz
lesen, prüfen, ergänzen oder korrigieren – für menschliche Mitarbeitende wie für
automatisierte Agenten. Sie beschreibt Zweck, Grenzen, Aufbau und die verbindliche
Arbeitsweise. Wer einen Beitrag leistet, hält sich an diese Regeln.

## 1. Worum es geht

Dieses Repository ist eine **Sammlung generischer, GitLab-spezifischer CI/CD-
Vorlagen und lauffähiger Beispiele**. Es ist ausdrücklich **kein produktives
Repository**: Es enthält keine echten Zugangsdaten, keine echten Ziele und keine
Werte aus einer realen Installation. Alles ist Entwurf und Anschauungsmaterial,
das kopiert, angepasst und lokal nachvollzogen werden kann.

Es gibt **zwei getrennte Pipelines** mit klar unterschiedlichen Aufgaben:

1. **Image-Build und Image-Lebensweg** – prüfen, bauen, scannen, deployen. Diese
   Kette liegt in der Root-Pipeline und reagiert auf Commits und manuelle Läufe.
2. **Image-Update-Mechanismus** – prüft verfügbare Aktualisierungen, erstellt
   Vorschläge und benachrichtigt. Diese Kette läuft als eigene, aus der
   Root-Pipeline getriggerte Pipeline, vor allem bei geplanten Läufen.

Die Trennung ist gewollt: Ein regulärer Commit-Lauf soll keine
Aktualisierungsprüfung auslösen, und ein geplanter Update-Lauf soll keinen
Build oder Deploy auslösen. Wer die beiden Ketten vermischt, zerstört die Nachvollziehbarkeit.

## 2. Geltungsbereich

**Gilt ausschließlich für GitLab CI.** Der Gegenstand sind:

- die Root-Datei `.gitlab-ci.yml`,
- Child-Pipelines und Trigger (`include`, `trigger`),
- CI-Variablen und ihre Pflichtprüfung,
- geplante Läufe (`schedule`) und Web-Pipelines,
- die Registry als Quelle und Ziel von Images.

**GitHub ist nicht Ziel dieses Repositories.** Es werden keine
GitHub-Actions-Workflows angelegt, gepflegt oder in die pipelines eingebunden.
Eine spätere Umstellung mit Unterstützung durch KI wird in
`docs/github-umstellung.md` nur **erwähnt** – als Hinweis, dass sich Runner-
Modell, Secrets, Artefakte und Schutz von Umgebungen unterscheiden. Sie ist
**nicht implementiert** und wird hier nicht vorweggenommen.

## 3. Struktur im Detail

Die kanonische Struktur und die Aufgabe jedes Bausteins:

### Root

- `.gitlab-ci.yml` – zentrale Pipeline mit den Stages `verify`, `build`, `scan`
  und `deploy` sowie dem Job `image-updates:trigger`. Hier liegen Vorlagen für
  Docker-Login, Scanner und Deploy, die Regeln für `workflow` und die
  Pflichtvariablen-Prüfung. Eigene Teil-Pipelines in Beispielverzeichnissen
  werden nicht gepflegt.

### `pipelines/gitlab/image-app/`

Lauffähiges Minimalbeispiel für ein Image und seine Prüfung:

- `Dockerfile` – Beschreibung des Images,
- `app.py` – kleine Beispielanwendung,
- `tests/test_app.py` – Tests mit `pytest`,
- `docker-compose.test.yml` – Compose-Datei für den Smoke-Test,
- `requirements.txt`, `.dockerignore`, `README.md` – Umfeld und Beschreibung.

Der Smoke-Test gehört zur `scan`-Stage der Root-Pipeline; er ist kein
eigener Deploy-Schritt.

### `pipelines/gitlab/image-update-manager/`

Bausteine des Update-Mechanismus:

- `images.yml` – Eingabeliste der zu prüfenden Images,
- `update_images.py` – prüft Versionen und gibt Vorschläge als JSON aus,
- `docs/ausnahmen.md` – Ausnahmen und ihre Begründung,
- `tests/test_update_images.py` – Tests mit gemockter Registry,
- `requirements.txt`, `README.md` – Umfeld und Beschreibung.

Der Manager **löst keinen Deploy aus**. Ohne konfigurierte Registry-Adresse
findet kein Netzwerkzugriff statt. Seine Schalter (unter anderem für
Kalenderversionen, maximale Minor-Schritte, Patch-only-Images, Auswahl und
Beta-Auflösung) sind in `docs/bewaehrte-muster.md` beschrieben.

### `pipelines/gitlab/image-updates.gitlab-ci.yml`

Eigene Update-Pipeline mit den Jobs `check_updates` und `notify`. Sie wird aus
der Root-Pipeline getriggert, bei einem geplanten Lauf oder bei einer
Web-Pipeline mit entsprechender Variable. `notify` versendet eine
Benachrichtigung über einen Webhook, nicht über echte Konten oder Adressen.

### `pipelines/coolify/`

Beschreibung des Deploy-Ziels und des Ablaufs: API-Aufruf, Deploy mit
Bestätigung, Statusabfrage bis zum Abschluss, Smoke-Test und Webhook. Hier
stehen `README.md` und `deploy.md`. Es werden keine echten Kennungen,
Adressen oder Zugangsdaten eingetragen.

### `docs/` und Repository-Dateien

- `docs/github-umstellung.md` – Hinweise zur möglichen Umstellung, nicht
  umgesetzt,
- `docs/bewaehrte-muster.md` – Muster und Bedeutung der Update-Schalter,
- `CHANGELOG.md` – nachvollziehbare Änderungshistorie,
- `SECURITY.md` – Umgang mit Schwachstellen und Meldungen,
- `CONTRIBUTING.md` – Beitragsregeln,
- `LICENSE` – MIT-Lizenz.

## 4. Worauf zu achten

### Keine sensiblen oder echten Werte

Es dürfen **keine Secrets, Tokens, UUIDs, IP-Adressen, Hostnamen, Konten oder
echten Projektwerte** eingecheckt werden – auch nicht als Beispiel, Platzhalter
oder kommentierter Testwert. Das gilt für Webhook-Ziele, API-Zugänge,
Registry-Zugangsdaten und Kennungen jeder Art.

Alle Werte kommen **immer aus CI-Variablen** bzw. aus einer lokalen, nicht
versionierten Umgebung. Symbolic Namen in Vorlagen sind erlaubt, echte Werte
nie. Wer einen Wert zum Testen braucht, verwendet einen klar lokalen, nicht
eingecheckten Ersatz.

### Fail-Closed

Fehlen Pflichtvariablen, bricht der Lauf **mit Fehler ab**. Ein stilles
Überspringen ist untersagt: Es würde einen nicht ausgeführten Schritt als
Erfolg melden. Jede Pflichtvariable wird vor Verwendung geprüft; fehlt sie,
gibt es eine klare Fehlermeldung und einen nonverbalen Abbruchcode ungleich
null.

### Keine internen Quellen

Es werden **keine internen Quellennennungen und keine Repo-Namen** in Dateien
aufgenommen – weder in Texten noch in Kommentaren, URLs oder Pfaden. Auch als
Beispiel ist das untersagt. Beschrieben wird ausschließlich die Vorlage selbst
und ihr generischer Aufbau.

### Stand und Sprache

- Jede Datei trägt genau **eine** Stand-Markierung mit dem festgelegten
  Stand-Datum, sofern sie inhaltlich geändert wird. Es werden keine
  update-anfälligen Zahlen eingebaut (etwa Versionsnummern von Images oder
  Werkzeugen).
- Die Dokumentation ist **deutsch** und **sachlich**. Keine Werbung, keine
  subjektiven Wertungen, keine spekulativen Ausblicke oder
  Roadmap-Versprechen.
- **Keine CJK-Zeichen** in irgendeiner Datei. Auch einzelne Zeichen aus
  chinesischen, japanischen oder koreanischen Schriftsystemen sind unzulässig;
  bei Bedarf ist auf deutsche Formulierungen auszuweichen.

## 5. Arbeitsregeln

1. **Erst lesen.** Vor jeder Änderung die betroffenen Dateien und die
   einschlägigen Dokumente vollständig lesen. Keine Änderung auf Vermutung.
2. **Complete Liste geplanter Änderungen zeigen.** Bevor geschrieben wird,
   eine vollständige Liste aller geplanten Änderungen aufführen – Dateien,
   Art der Änderung, Grund.
3. **Freigabe einholen.** Erst nach ausdrücklicher Freigabe mit der Umsetzung
   beginnen. Ohne Freigabe wird nichts geändert.
4. **Unabhängige Pakete parallel bearbeiten.** Sofern Änderungen
   voneinander unabhängig sind, können sie parallel umgesetzt werden;
   abhängige Schritte bleiben sequenziell.
5. **Nach der Umsetzung prüfen:**
   - beide YAML-Dateien parsen (`gitlab-ci.yml` und
     `image-updates.gitlab-ci.yml`),
   - `pytest` ausführen,
   - Interna-Scan über alle geänderten Dateien (Secrets, echte Werte,
     interne Namen, CJK),
   - Remote-Stand per SHA verifizieren, bevor über einen Abgleich gesprochen
     wird.
6. **Nie ohne Freigabe pushen.** Ein Push, Merge oder Remote-Abgleich erfolgt
   ausschließlich nach ausdrücklicher Freigabe. Ohne Freigabe bleibt alles
   lokal.

## 6. Definition of Done für Änderungen

Eine Änderung gilt erst als fertig, wenn **alle** Punkte zutreffen:

- beide YAML-Dateien sind gültig und fehlerfrei geparst,
- **27 Tests** sind grün (Tests der Beispiel-App und des
  Image-Update-Managers zusammen),
- keine Interna, keine echten Werte, **keine CJK-Zeichen**,
- genau **eine** Stand-Markierung pro geänderter Datei,
- `README.md` und `CHANGELOG.md` sind konsistent mit dem, was geändert wurde.

Fehlt auch nur ein Punkt, ist die Änderung nicht fertig und nicht zur
Freigabe anzubieten.

## 7. Nicht tun

- Keine GitHub-Actions-Workflows anlegen oder pflegen.
- Keine echten Coolify-Kennungen, echten Token oder echten UUIDs eintragen.
- Keine Hostnamen, IP-Adressen oder Konten hartkodieren.
- Keine Ausblicke, Roadmaps oder Ankündigungen künftiger Umstellungen in
  Inhalte schreiben; die Erwähnung in `docs/github-umstellung.md` bleibt die
  einzige.
- **Keine CJK-Zeichen** verwenden.
- Fehlende Pflichtvariablen nicht stillschweigend überspringen.
- Die alte `examples/`-Struktur nicht wiederherstellen; die kanonische
  Struktur unter `pipelines/` ist maßgeblich.
- Nichts pushen, bevor Freigabe vorliegt.
