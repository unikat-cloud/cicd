# Ausnahmen im Image-Update-Manager

Alle dauerhaften Ausnahmen stehen direkt am Image-Eintrag in `images.yml`. Sie
werden vor der Erzeugung eines Vorschlags ausgewertet. Fehlende Felder gelten als
unbeschränkt; eine ungültige Konfiguration lässt das Skript abbrechen.
Zusätzlich setzt die uebergeordnete Pipeline weitere Ausnahmen ueber CLI-Flags;
sie haben Vorrang vor den Angaben in `images.yml`.

## `exclude`

Setzt das Image vollständig aus. Es findet keine Registry-Abfrage statt, und im
Bericht erscheint `status: excluded` ohne `suggested_tag`.

```yaml
- image: caddy
  current_tag: "1.0.0"
  policy: major
  exclude: true
```

Typischer Grund: Das Image wird manuell oder in einem anderen Prozess
aktualisiert.

## `policy`

Erlaubt nur die angegebene Änderungsart: `patch` lässt innerhalb der
bestehenden Major- und Minor-Linie nur Patch-Erhöhungen zu, `minor` zusätzlich
Minor-Erhöhungen, `major` alle höheren Versionen. Ein höherer, aber nicht
erlaubter Tag erscheint in `blocked_higher_tag` und als Grund in `reasons`.

```yaml
- image: postgres
  current_tag: "1.4"
  policy: minor
```

## `pin_major`

Hält die Major-Linie. `null` bedeutet keine Einschränkung, `true` hält die
Major-Linie des `current_tag`, eine Zahl legt die erlaubte Linie fest. Höhere
Tags aus anderen Linien werden blockiert, niedrigere nie vorgeschlagen.

```yaml
- image: redis
  current_tag: "1.2.3"
  policy: patch
  pin_major: 1
```

## `require_approval`

Der Vorschlag bleibt `pending_approval`, auch wenn er fachlich zulässig ist.
Die Freigabe wird in der uebergeordneten Pipeline geprüft; ohne sie wird nichts
angewendet.

```yaml
- image: postgres
  current_tag: "1.4"
  policy: major
  require_approval: true
```

## `skip_tags`

Liste exakter Tags oder `fnmatch`-Muster. Treffer werden gar nicht erst als
Kandidaten betrachtet und unter `skipped_tags` dokumentiert. Damit lassen sich
etwa Vorabversionen, Varianten oder Sammeltags ausschliessen.

```yaml
- image: nextcloud
  current_tag: "1.2.3"
  policy: patch
  skip_tags:
    - "latest"
    - "*-rc*"
    - "*-beta*"
```

## `window`

`always` bedeutet keine zeitliche Einschränkung. Ein Zeitfenster besteht aus
`days` (Wochentagskürzel), `start` und `end` im Format `HH:MM` sowie optional
`timezone`. Liegt der Lauf ausserhalb, bleibt der Vorschlag erhalten, erhält
aber `status: deferred` und einen Grund wie `outside_window_day` oder
`outside_window_time`. Ein Fenster über Mitternacht ist zulässig.

```yaml
- image: nextcloud
  current_tag: "1.2.3"
  policy: patch
  window:
    days: [mon, tue, wed, thu, fri]
    start: "09:00"
    end: "17:00"
    timezone: Europe/Berlin
```

## Kombinationsbeispiel

Mehrere Ausnahmen greifen gleichzeitig. Der Vorschlag wird nur erzeugt, wenn
alle Bedingungen erfüllt sind; andernfalls wird er `blocked` oder `deferred`.

```yaml
- image: redis
  current_tag: "1.2.3"
  policy: minor
  pin_major: 1
  require_approval: true
  skip_tags:
    - "latest"
    - "*-alpine"
  window: always
```

## Ausnahmen ueber CLI-Flags

Diese Flags werden von der echten Pipeline gesetzt. Sie wirken auf alle Namen,
die exakt passen oder einem `fnmatch`-Muster entsprechen; bei Pfadnamen zählt
auch der letzte Abschnitt. Mehrere Namen koennen hintereinander oder in
wiederholten Flag-Aufrufen stehen.

### `--calver-dirs NAME [NAME ...]`

Erlaubt bei den genannten Namen CalVer-Tags (`2026.01.15`, `2026-01-15`,
optional mit `v`-Praefix und Suffix). Solche Tags werden nicht wegen eines
Major-Sprungs blockiert; der Vorschlag traegt zusaetzlich den Grund
`calver_allowed`. Ohne das Flag gelten die ueblichen Policy-Regeln.

```bash
python update_images.py --config images.yml --output proposals.json --calver-dirs postgres
```

### `--max-minor-step N`

Begrenzt den Minor-Sprung innerhalb einer Major-Linie. Ein Kandidat, dessen
Minor-Version weiter als `N` ueber der aktuellen liegt, wird `blocked` mit dem
Grund `max_minor_step`. `N` muss eine positive ganze Zahl sein.

```bash
python update_images.py --config images.yml --output proposals.json --max-minor-step 2
```

### `--patch-only-images MUSTER [MUSTER ...]`

Bei passenden Namen sind unabhaengig von `policy` nur Patch-Updates erlaubt.
Höhere Minor- oder Major-Tags werden mit dem Grund `patch_only` blockiert.

```bash
python update_images.py --config images.yml --output proposals.json --patch-only-images 'redis*'
```

### `--exclude-dirs NAME [NAME ...]`

Entspricht `exclude`: Kein Registry-Aufruf, Status `excluded`, Begründung
`excluded_by_cli`.

```bash
python update_images.py --config images.yml --output proposals.json --exclude-dirs caddy
```

### `--resolve-beta DATEI`

Liest eine Zuordnung `Beta-Tag -> Stable-Tag` aus JSON oder YAML. Der
aufgelöste Tag wird gefiltert und bewertet; die Originale stehen unter
`beta_resolutions` im Vorschlag. Eine fehlende oder ungueltige Datei lässt das
Skript abbrechen (Fail-Closed).

```json
{
  "1.3.0-beta1": "1.3.0"
}
```

```bash
python update_images.py --config images.yml --output proposals.json --resolve-beta beta-tags.json
```

### `--report-major-updates`

Schreibt zusaetzlich `major-updates.json` neben die `--output`-Datei. Enthalten
sind alle Images mit einer Major-Aenderung, einschliesslich solcher, die durch
`policy` oder `patch_only` blockiert wurden (`major_candidates`).

```bash
python update_images.py --config images.yml --output proposals.json --report-major-updates
```
