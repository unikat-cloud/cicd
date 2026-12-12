#!/usr/bin/env python3
"""Erzeugt strukturierte Image-Update-Vorschlaege aus images.yml.

Die Registry wird ausschliesslich ueber die Umgebungsvariable
REGISTRY_BASE_URL adressiert. Ohne konfigurierte URL werden keine
Netzwerkaufrufe ausgefuehrt (Fail-Closed). Es werden niemals Images
geaendert oder Deployments ausgeloest.

Zusaetzlich zu den Ausnahmen in images.yml koennen Barken der echten
Pipeline per CLI gesetzt werden: CalVer-Tags, Maximaler Minor-Sprung,
Patch-only pro Image, excluded Namen, Beta-Tag-Aufloesung und ein
separater Major-Update-Report.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

BASE_URL_ENV = "REGISTRY_BASE_URL"
TIMEOUT_ENV = "REGISTRY_TIMEOUT"
PLACEHOLDER = "{image}"
ALLOWED_POLICIES = ("patch", "minor", "major")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
STATUSES = ("proposed", "pending_approval", "deferred", "blocked", "up_to_date", "excluded")
TAG_PATTERN = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?(?:[-+][0-9A-Za-z.\-]+)?$")
CALVER_PATTERN = re.compile(
    r"^v?((?:19|20)\d{2})[.\-](\d{1,2})(?:[.\-](\d{1,2}))?(?:[-+][0-9A-Za-z.\-]+)?$"
)
CLOCK_PATTERN = re.compile(r"^\d{2}:\d{2}$")

# Modul-Level-Alias, damit Tests die Registry-Antworten mocken koennen,
# ohne dass ein Netzwerkzugriff stattfindet.
urlopen = urllib.request.urlopen


class ConfigError(Exception):
    """Ungueltige oder fehlende Konfiguration."""


class RegistryError(Exception):
    """Registry-API nicht erreichbar oder ungueltige Antwort."""


def resolve_base_url(environ: dict[str, str] | None = None) -> str:
    """Liest die Registry-Vorlage aus der Umgebung; fail-closed."""
    env = os.environ if environ is None else environ
    value = (env.get(BASE_URL_ENV) or "").strip()
    if not value:
        raise ConfigError(
            "missing_config: REGISTRY_BASE_URL ist nicht gesetzt; es werden keine Registry-Aufrufe ausgefuehrt"
        )
    if PLACEHOLDER not in value:
        raise ConfigError(f"invalid_config: REGISTRY_BASE_URL muss den Platzhalter {PLACEHOLDER} enthalten")
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigError("invalid_config: REGISTRY_BASE_URL muss eine http(s)-URL sein")
    return value


def resolve_timeout(environ: dict[str, str] | None = None) -> int:
    """Optionales Zeitlimit; ungueltige Werte fuehren zum Abbruch."""
    env = os.environ if environ is None else environ
    raw = (env.get(TIMEOUT_ENV) or "").strip()
    if not raw:
        return 10
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError("invalid_config: REGISTRY_TIMEOUT muss eine ganze Zahl sein") from exc
    if value <= 0:
        raise ConfigError("invalid_config: REGISTRY_TIMEOUT muss groesser als null sein")
    return value


def load_config(path: str | Path) -> list[dict[str, Any]]:
    """Liest und validiert images.yml."""
    config_path = Path(path)
    try:
        with config_path.open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except OSError as exc:
        raise ConfigError(f"invalid_config: {config_path} kann nicht gelesen werden") from exc
    except yaml.YAMLError as exc:
        raise ConfigError("invalid_config: images.yml ist kein gueltiges YAML") from exc

    if not isinstance(data, dict) or not isinstance(data.get("images"), list):
        raise ConfigError("invalid_config: erwartet wird eine Liste unter dem Schluessel images")

    specs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw in enumerate(data["images"]):
        if not isinstance(raw, dict):
            raise ConfigError(f"invalid_config: images[{index}] muss eine Zuordnung sein")
        name = raw.get("image")
        current_tag = raw.get("current_tag")
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"invalid_config: images[{index}] braucht ein Image")
        if not isinstance(current_tag, str) or not current_tag.strip():
            raise ConfigError(f"invalid_config: images[{index}] braucht einen current_tag")
        if name in seen:
            raise ConfigError(f"invalid_config: doppeltes Image {name}")
        seen.add(name)

        policy = raw.get("policy", "patch")
        if policy not in ALLOWED_POLICIES:
            raise ConfigError(f"invalid_config: unbekannte Policy bei {name}")

        pin_major = raw.get("pin_major")
        if pin_major is not None and not isinstance(pin_major, bool):
            if not isinstance(pin_major, int) or pin_major < 1:
                raise ConfigError(f"invalid_config: pin_major bei {name} muss wahr oder eine positive Zahl sein")

        skip_tags = raw.get("skip_tags") or []
        if not isinstance(skip_tags, list) or not all(isinstance(item, str) for item in skip_tags):
            raise ConfigError(f"invalid_config: skip_tags bei {name} muss eine Liste von Zeichenketten sein")

        window = raw.get("window")
        if window not in (None, "always") and not isinstance(window, dict):
            raise ConfigError(f"invalid_config: window bei {name} muss always oder eine Zuordnung sein")

        specs.append(
            {
                "image": name,
                "current_tag": current_tag,
                "policy": policy,
                "exclude": bool(raw.get("exclude", False)),
                "pin_major": pin_major,
                "require_approval": bool(raw.get("require_approval", False)),
                "skip_tags": list(skip_tags),
                "window": window,
            }
        )

    if not specs:
        raise ConfigError("invalid_config: keine Images konfiguriert")
    return specs


def parse_tag(tag: str) -> tuple[int, int, int] | None:
    """Parst semveraehnliche Tags; Prereleases bleiben erkennbar."""
    match = TAG_PATTERN.match(str(tag).strip())
    if not match:
        return None
    patch = int(match.group(3) or 0)
    return (int(match.group(1)), int(match.group(2)), patch)


def parse_calver(tag: str) -> tuple[int, int, int] | None:
    """Parst CalVer-Tags (YYYY.MM[.DD] oder YYYY-MM[-DD])."""
    match = CALVER_PATTERN.match(str(tag).strip())
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3) or 0))


def flatten(values: list[list[str]] | list[str]) -> list[str]:
    """Flacht wiederholte nargs-Argumente der CLI zu einer Liste ab."""
    result: list[str] = []
    for value in values:
        if isinstance(value, str):
            result.extend(part for part in value.split(",") if part)
        else:
            result.extend(value)
    return result


def matches_name(name: str, patterns: list[str]) -> bool:
    """Prueft einen Image-/Dir-Namen gegen exakte Namen oder fnmatch-Muster."""
    candidates = [name]
    if "/" in name:
        candidates.append(name.rsplit("/", 1)[-1])
    return any(fnmatch.fnmatchcase(candidate, pattern) for pattern in patterns for candidate in candidates)


def load_beta_map(path: str | None) -> dict[str, str]:
    """Liest die Beta->Stable-Zuordnung (JSON oder YAML); fail-closed."""
    if not path:
        return {}
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"invalid_config: --resolve-beta {path} kann nicht gelesen werden") from exc
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in data.items()
    ):
        raise ConfigError("invalid_config: --resolve-beta erwartet eine Zuordnung von Zeichenketten")
    return dict(data)


def positive_int(raw: str) -> int:
    """argparse-Typ fuer positive ganze Zahlen."""
    try:
        value = int(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("muss eine ganze Zahl sein") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("muss groesser als null sein")
    return value


def change_kind(current: tuple[int, int, int], candidate: tuple[int, int, int]) -> str | None:
    """Klassifiziert die Aenderung als patch, minor, major oder keine."""
    if candidate[0] > current[0]:
        return "major"
    if candidate[:2] > current[:2]:
        return "minor"
    if candidate > current:
        return "patch"
    return None


def is_skipped(tag: str, patterns: list[str]) -> bool:
    """Prueft exakte Tags und fnmatch-Muster."""
    return any(fnmatch.fnmatchcase(tag, pattern) for pattern in patterns)


def fetch_tags(
    image: str,
    base_url: str,
    timeout: int | None = None,
    opener: Callable[..., Any] | None = None,
) -> list[str]:
    """Fragt die Registry-API ab und gibt die Tag-Liste zurueck."""
    if PLACEHOLDER not in base_url:
        raise ConfigError(f"invalid_config: REGISTRY_BASE_URL muss {PLACEHOLDER} enthalten")
    url = base_url.replace(PLACEHOLDER, urllib.parse.quote(image, safe=""))
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    call = opener or urlopen
    try:
        with call(request, timeout=timeout) as response:
            payload = json.load(response)
    except (OSError, ValueError) as exc:
        raise RegistryError(f"registry_error: Tags fuer {image} konnten nicht gelesen werden") from exc

    if isinstance(payload, dict):
        tags = payload.get("tags")
    elif isinstance(payload, list):
        tags = payload
    else:
        tags = None
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        raise RegistryError(f"registry_error: ungueltige Tag-Antwort fuer {image}")
    return tags


def parse_clock(value: Any, label: str) -> time:
    """Validiert eine Uhrzeit im Format HH:MM."""
    if not isinstance(value, str) or not CLOCK_PATTERN.match(value):
        raise ConfigError(f"invalid_config: window.{label} muss HH:MM sein")
    hour, minute = (int(part) for part in value.split(":"))
    if hour > 23 or minute > 59:
        raise ConfigError(f"invalid_config: window.{label} liegt ausserhalb des Tages")
    return time(hour, minute)


def window_allows(window: Any, now: datetime | None = None) -> tuple[bool, str]:
    """Prueft Wochentag und Zeitfenster; kein Fenster bedeutet immer erlaubt."""
    if window is None or window == "always":
        return True, "no_window_configured"

    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)

    zone_name = window.get("timezone")
    try:
        zone = ZoneInfo(zone_name) if zone_name else timezone.utc
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ConfigError("invalid_config: window.timezone ist unbekannt") from exc
    local = moment.astimezone(zone)

    days = window.get("days")
    if days is not None:
        if (
            not isinstance(days, list)
            or not days
            or not all(isinstance(day, str) and day.lower() in WEEKDAYS for day in days)
        ):
            raise ConfigError("invalid_config: window.days muss weekday-Kuerzel enthalten")
        if WEEKDAYS[local.weekday()] not in [day.lower() for day in days]:
            return False, "outside_window_day"

    start = parse_clock(window.get("start"), "start")
    end = parse_clock(window.get("end"), "end")
    current = local.time().replace(tzinfo=None)
    if start <= end:
        allowed = start <= current <= end
    else:
        allowed = current >= start or current <= end
    return allowed, "within_window" if allowed else "outside_window_time"


def evaluate_image(spec: dict[str, Any], tags: list[str], now: datetime | None = None) -> dict[str, Any]:
    """Bewertet ein Image und liefert einen strukturierten Vorschlag."""
    result: dict[str, Any] = {
        "image": spec["image"],
        "current_tag": spec["current_tag"],
        "policy": spec["policy"],
        "status": "up_to_date",
        "suggested_tag": None,
        "change": None,
        "requires_approval": spec["require_approval"],
        "skipped_tags": [],
        "candidate_tags": [],
        "blocked_tag": None,
        "blocked_higher_tag": None,
        "beta_resolutions": [],
        "calver": bool(spec.get("calver", False)),
        "patch_only": bool(spec.get("patch_only", False)),
        "max_minor_step": spec.get("max_minor_step"),
        "reasons": [],
    }

    if spec["exclude"]:
        result["status"] = "excluded"
        result["reasons"].append(spec.get("exclude_reason", "excluded_by_config"))
        return result

    calver_enabled = bool(spec.get("calver", False))
    max_minor_step = spec.get("max_minor_step")
    patch_only = bool(spec.get("patch_only", False))
    beta_map = spec.get("beta_map") or {}

    current = parse_tag(spec["current_tag"])
    if current is None and calver_enabled:
        current = parse_calver(spec["current_tag"])
    if current is None:
        result["status"] = "blocked"
        result["reasons"].append("invalid_current_tag")
        return result

    kept: list[tuple[tuple[int, int, int], str]] = []
    seen_effective: set[str] = set()
    for tag in tags:
        effective = beta_map.get(tag, tag)
        if effective != tag:
            result["beta_resolutions"].append({"from": tag, "to": effective})
        if effective in seen_effective:
            continue
        seen_effective.add(effective)
        if is_skipped(effective, spec["skip_tags"]):
            result["skipped_tags"].append(effective)
            continue
        candidate = parse_tag(effective)
        if candidate is None and calver_enabled:
            candidate = parse_calver(effective)
        if candidate is None:
            result["skipped_tags"].append(effective)
            continue
        if candidate > current:
            kept.append((candidate, effective))
    result["candidate_tags"] = sorted(tag for _, tag in kept)

    if not kept:
        result["reasons"].append("no_newer_tag")
        return result

    pin_major = spec["pin_major"]
    pinned = current[0] if pin_major is True else (pin_major if isinstance(pin_major, int) else None)

    calver_current = parse_calver(spec["current_tag"])
    allowed: list[tuple[tuple[int, int, int], str, str]] = []
    blocked: list[tuple[tuple[int, int, int], str, list[str]]] = []
    for candidate, tag in kept:
        kind = change_kind(current, candidate)
        reasons: list[str] = []
        if calver_enabled and calver_current is not None and parse_calver(tag) is not None:
            allowed.append((candidate, tag, kind or "patch"))
            continue
        if spec["policy"] == "patch" and kind != "patch":
            reasons.append("policy_patch_only")
        elif spec["policy"] == "minor" and kind == "major":
            reasons.append("policy_minor_only")
        if patch_only and kind != "patch":
            reasons.append("patch_only")
        if (
            max_minor_step is not None
            and candidate[0] == current[0]
            and candidate[1] - current[1] > max_minor_step
        ):
            reasons.append("max_minor_step")
        if pinned is not None and candidate[0] != pinned:
            reasons.append("pin_major")
        if reasons:
            blocked.append((candidate, tag, reasons))
        else:
            allowed.append((candidate, tag, kind or "patch"))

    if not allowed:
        top_blocked = max(blocked, key=lambda item: item[0])
        result["status"] = "blocked"
        result["blocked_tag"] = top_blocked[1]
        result["reasons"] = sorted({reason for item in blocked for reason in item[2]})
        return result

    chosen = max(allowed, key=lambda item: item[0])
    result["suggested_tag"] = chosen[1]
    result["change"] = chosen[2]
    if blocked:
        top_blocked = max(blocked, key=lambda item: item[0])
        if top_blocked[0] > chosen[0]:
            result["blocked_higher_tag"] = top_blocked[1]
            result["reasons"].extend(sorted(set(top_blocked[2])))
    if calver_enabled and calver_current is not None and parse_calver(chosen[1]) is not None:
        result["reasons"].append("calver_allowed")

    window_ok, window_reason = window_allows(spec["window"], now)
    if not window_ok:
        result["status"] = "deferred"
        result["reasons"].append(window_reason)
    elif spec["require_approval"]:
        result["status"] = "pending_approval"
        result["reasons"].append("require_approval")
    else:
        result["status"] = "proposed"
        result["reasons"].append("policy_allowed")
    result["reasons"] = sorted(set(result["reasons"]))
    return result


def build_report(
    specs: list[dict[str, Any]],
    tags_by_image: dict[str, list[str]],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Fasst alle Bewertungen zu einem JSON-Bericht zusammen."""
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    proposals = [
        evaluate_image(spec, tags_by_image.get(spec["image"], []), moment) for spec in specs
    ]
    counts = Counter(item["status"] for item in proposals)
    summary = {status: counts.get(status, 0) for status in STATUSES}
    return {
        "schema_version": 1,
        "mode": "proposal",
        "deployment": "none",
        "generated_at": moment.astimezone(timezone.utc).isoformat(),
        "summary": summary,
        "proposals": proposals,
    }


def build_major_report(report: dict[str, Any]) -> dict[str, Any]:
    """Sammelt Major-Aenderungen aus den Vorschlaegen in einen Separatreport."""
    items: list[dict[str, Any]] = []
    for proposal in report["proposals"]:
        current = parse_tag(proposal["current_tag"])
        if current is None and proposal.get("calver"):
            current = parse_calver(proposal["current_tag"])
        majors: list[str] = []
        for tag in proposal.get("candidate_tags", []):
            candidate = parse_tag(tag)
            if candidate is None and proposal.get("calver"):
                candidate = parse_calver(tag)
            if current is not None and candidate is not None and change_kind(current, candidate) == "major":
                majors.append(tag)
        if proposal.get("change") == "major" or majors:
            items.append(
                {
                    "image": proposal["image"],
                    "current_tag": proposal["current_tag"],
                    "suggested_tag": proposal["suggested_tag"],
                    "status": proposal["status"],
                    "requires_approval": proposal["requires_approval"],
                    "major_candidates": sorted(set(majors)),
                }
            )
    return {
        "schema_version": 1,
        "generated_at": report["generated_at"],
        "count": len(items),
        "major_updates": items,
    }


def apply_cli_options(
    specs: list[dict[str, Any]],
    calver_dirs: list[str],
    patch_only_images: list[str],
    exclude_dirs: list[str],
    max_minor_step: int | None,
    beta_map: dict[str, str],
) -> list[dict[str, Any]]:
    """Ueberträgt die Pipeline-Flags auf die Image-Spezifikationen."""
    for spec in specs:
        name = spec["image"]
        if matches_name(name, exclude_dirs):
            spec["exclude"] = True
            spec["exclude_reason"] = "excluded_by_cli"
        spec["calver"] = matches_name(name, calver_dirs)
        spec["patch_only"] = matches_name(name, patch_only_images)
        spec["max_minor_step"] = max_minor_step
        spec["beta_map"] = beta_map
    return specs


def main(argv: list[str] | None = None) -> int:
    """CLI-Einstieg. Liefert einen Exit-Code ungleich null bei Fehlern."""
    parser = argparse.ArgumentParser(description="Erzeugt Image-Update-Vorschlaege als JSON.")
    parser.add_argument("--config", default="images.yml", help="Pfad zur Konfigurationsdatei")
    parser.add_argument("--output", default="-", help="Zieldatei oder - fuer stdout")
    parser.add_argument("--now", default=None, help="ISO-Zeitstempel fuer reproduzierbare Fenster")
    parser.add_argument(
        "--calver-dirs",
        nargs="+",
        action="append",
        default=[],
        metavar="NAME",
        help="Namen, bei denen CalVer-Tags zugelassen sind",
    )
    parser.add_argument(
        "--max-minor-step",
        type=positive_int,
        default=None,
        metavar="N",
        help="maximal erlaubter Minor-Sprung je Image",
    )
    parser.add_argument(
        "--patch-only-images",
        nargs="+",
        action="append",
        default=[],
        metavar="MUSTER",
        help="Namen/Muster, bei denen nur Patch-Updates erlaubt sind",
    )
    parser.add_argument(
        "--exclude-dirs",
        nargs="+",
        action="append",
        default=[],
        metavar="NAME",
        help="Namen/Muster, die vollstaendig ausgeschlossen werden",
    )
    parser.add_argument(
        "--resolve-beta",
        default=None,
        metavar="DATEI",
        help="Datei mit Beta-Tag -> Stable-Tag Zuordnung",
    )
    parser.add_argument(
        "--report-major-updates",
        action="store_true",
        help="zusaetzlich major-updates.json schreiben",
    )
    args = parser.parse_args(argv)

    try:
        specs = load_config(args.config)
        base_url = resolve_base_url()
        timeout = resolve_timeout()
        beta_map = load_beta_map(args.resolve_beta)
        specs = apply_cli_options(
            specs,
            flatten(args.calver_dirs),
            flatten(args.patch_only_images),
            flatten(args.exclude_dirs),
            args.max_minor_step,
            beta_map,
        )
        now = None
        if args.now:
            try:
                now = datetime.fromisoformat(args.now)
            except ValueError as exc:
                raise ConfigError("invalid_config: --now muss ein ISO-Zeitstempel sein") from exc
        tags_by_image: dict[str, list[str]] = {}
        for spec in specs:
            if spec["exclude"]:
                continue
            tags_by_image[spec["image"]] = fetch_tags(spec["image"], base_url, timeout)
        report = build_report(specs, tags_by_image, now)
    except (ConfigError, RegistryError) as exc:
        print(
            json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False, indent=2),
            file=sys.stderr,
        )
        return 2

    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        output_path = Path(args.output)
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(payload, encoding="utf-8")
        except OSError as exc:
            print(f"output_error: {exc}", file=sys.stderr)
            return 2

    if args.report_major_updates:
        major_path = Path(args.output).parent / "major-updates.json"
        major_payload = json.dumps(build_major_report(report), ensure_ascii=False, indent=2) + "\n"
        try:
            major_path.parent.mkdir(parents=True, exist_ok=True)
            major_path.write_text(major_payload, encoding="utf-8")
        except OSError as exc:
            print(f"output_error: {exc}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
