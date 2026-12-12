# Image-Update-Manager (generisches Beispiel)

Stand: 2026-12-12

Bei Aenderungen der Pipelines neu gegenlesen.

Erzeugt aus `images.yml` strukturierte Update-Vorschlaege als JSON. Das Beispiel
enthält keine Zugangsdaten, keine internen Hostnamen und keine anlagenspezifischen
IDs. Netzwerkaufrufe erfolgen ausschliesslich mit konfigurierter
`REGISTRY_BASE_URL`.

Dieses Verzeichnis liefert nur Skript, Konfiguration, Tests und Doku. Die
CI-Definition liegt in der echten, uebergeordneten Coolify-/GitLab-Pipeline und
nicht mehr in einem eigenen `.gitlab-ci.yml` an dieser Stelle. Die Pipeline
ruft `update_images.py` mit den unten dokumentierten Flags auf und legt die
Artefakte ab. Es werden keine Images geändert und keine Deployments ausgelöst.

## Ablauf

1. `images.yml` wird gelesen und validiert.
2. Für jedes nicht ausgeschlossene Image wird die Registry-API abgefragt. Die
   URL stammt aus `REGISTRY_BASE_URL`; der Platzhalter `{image}` wird ersetzt.
   Ohne diese Variable bricht der Lauf ohne Registry-Aufruf ab (Fail-Closed).
3. Tags werden nach `skip_tags` gefiltert und nach `policy` sowie den
   Ausnahmen bewertet. Zusätzlich greifen die CLI-Flags der Pipeline.
4. Das Ergebnis wird als JSON-Artefakt geschrieben. Optional entsteht ein
   zweites Artefakt mit Major-Updates.
5. Die Freigabe und ein etwaiger Apply erfolgen ausschliesslich in der
   uebergeordneten Pipeline; dieser Ordner kennt keinen Apply-Job.

## Rollen

| Rolle | Aufgabe |
| --- | --- |
| Platform-Team | Pflegt `images.yml`, Policies und Ausnahmen in diesem Ordner. |
| Pipeline | Startet den Vorschlagslauf, uebergibt die Flags und legt Artefakte ab. |
| Reviewer | Prüft Vorschläge im JSON-Artefakt und erteilt die Freigabe. |
| Operator | Beauftragt den Apply in der uebergeordneten Pipeline und überwacht die Umgebung. |

Der Vorschlags-Job schreibt ausschliesslich Artefakte. Ein automatisches
Deployment ist in diesem Beispiel nicht enthalten.

## Ausnahmen in `images.yml`

| Feld | Wirkung |
| --- | --- |
| `exclude` | Image wird vollständig übersprungen, auch die Registry-Abfrage. |
| `policy` | Erlaubt nur `patch`, `minor` oder `major` als Änderungsart. |
| `pin_major` | Sperrt Versionswechsel ausserhalb der festgelegten Major-Linie; `true` hält die aktuelle Linie. |
| `require_approval` | Markiert den Vorschlag als `pending_approval`. |
| `skip_tags` | Ignoriert exakte Tags oder `fnmatch`-Muster. |
| `window` | `always` oder ein Zeitfenster mit `days`, `start`, `end`, `timezone`. |

Details und Beispiele stehen in [docs/ausnahmen.md](docs/ausnahmen.md).

## CLI-Flags der Pipeline

| Flag | Wirkung |
| --- | --- |
| `--config DATEI` | Pfad zu `images.yml` (Standard: `images.yml`). |
| `--output DATEI` | Ziel der Vorschlaege; `-` schreibt nach stdout. |
| `--now ISO` | Reproduzierbarer Zeitstempel für die Fensterprüfung. |
| `--calver-dirs NAME [NAME ...]` | Bei diesen Namen (auch Muster) werden CalVer-Tags wie `2026.01.15` oder `2026-01-15` zugelassen und nicht als blockierte Major-Sprünge gewertet. |
| `--max-minor-step N` | Innerhalb einer Major-Linie darf die Minor-Version höchstens um `N` steigen; grössere Sprünge werden `blocked` mit Grund `max_minor_step`. |
| `--patch-only-images MUSTER [MUSTER ...]` | Bei passenden Namen sind nur Patch-Updates erlaubt; Grund `patch_only`. |
| `--exclude-dirs NAME [NAME ...]` | Wie `exclude`: kein Registry-Aufruf, Status `excluded`, Grund `excluded_by_cli`. |
| `--resolve-beta DATEI` | Liest eine Zuordnung von Beta-Tag zu Stable-Tag (JSON oder YAML) und bewertet den aufgelösten Tag. |
| `--report-major-updates` | Schreibt zusätzlich `major-updates.json` neben `--output`. |

Mehrere Namen koennen direkt hintereinander oder in wiederholten Flag-Aufrufen
stehen. Ein Name wird gegen den Image-Namen und, falls vorhanden, gegen den
letzten Pfadabschnitt geprüft.

## Statuswerte im JSON

`proposed`, `pending_approval`, `deferred`, `blocked`, `up_to_date`, `excluded`.
Ein blockierter Höchststand erscheint zusätzlich in `blocked_higher_tag`.

## Testbefehle

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

Optional ein Vorschlagslauf mit gemockter oder erreichbarer Registry:

```bash
export REGISTRY_BASE_URL='https://registry.invalid/v2/{image}/tags/list'
python update_images.py --config images.yml --output proposals.json \
  --calver-dirs postgres \
  --max-minor-step 2 \
  --patch-only-images redis \
  --exclude-dirs caddy \
  --resolve-beta beta-tags.json \
  --report-major-updates
```

Die Beispiel-URL liegt in einer reservierten Dokumentationsdomain und dient
nur als Vorlage; ohne eigene Konfiguration werden keine echten Aufrufe
ausgeführt. Mit `--now` lässt sich die Fensterprüfung reproduzierbar testen.
