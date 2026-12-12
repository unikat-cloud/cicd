"""Tests mit gemockten Registry-Antworten; es findet kein Netzwerkzugriff statt."""

from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import update_images  # noqa: E402


@pytest.fixture(autouse=True)
def registry_environment(monkeypatch):
    monkeypatch.setenv(
        update_images.BASE_URL_ENV,
        "https://registry.invalid/v2/{image}/tags/list",
    )
    monkeypatch.delenv(update_images.TIMEOUT_ENV, raising=False)


@pytest.fixture
def registry(monkeypatch):
    """Installiert eine Fake-Registry und gibt die aufgerufenen URLs zurueck."""

    def install(mapping):
        calls = []

        def fake_urlopen(request, timeout=None):
            url = request.full_url if hasattr(request, "full_url") else str(request)
            key = next((name for name in mapping if f"/{name}/" in url), None)
            if key is None:
                raise AssertionError(f"unerwarteter Registry-Aufruf: {url}")
            calls.append(url)
            body = json.dumps({"tags": mapping[key]}).encode("utf-8")
            return io.BytesIO(body)

        monkeypatch.setattr(update_images, "urlopen", fake_urlopen)
        return calls

    return install


def write_config(tmp_path, image="demo", current_tag="1.2.3", policy="patch", **extra):
    spec = {
        "image": image,
        "current_tag": current_tag,
        "policy": policy,
        "exclude": False,
        "pin_major": None,
        "require_approval": False,
        "skip_tags": [],
        "window": "always",
    }
    spec.update(extra)
    path = tmp_path / "images.yml"
    path.write_text(yaml.safe_dump({"images": [spec]}, sort_keys=False), encoding="utf-8")
    return path


def run(config_path, output_path, *extra_args):
    code = update_images.main(
        ["--config", str(config_path), "--output", str(output_path), *extra_args]
    )
    assert code == 0
    return json.loads(output_path.read_text(encoding="utf-8"))


def test_patch_update_is_proposed_and_higher_major_is_reported(tmp_path, registry):
    config = write_config(tmp_path, current_tag="1.2.3", policy="patch")
    calls = registry({"demo": ["1.2.3", "1.2.4", "2.0.0"]})

    report = run(config, tmp_path / "proposals.json")
    proposal = report["proposals"][0]

    assert report["deployment"] == "none"
    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "1.2.4"
    assert proposal["change"] == "patch"
    assert proposal["blocked_higher_tag"] == "2.0.0"
    assert "policy_patch_only" in proposal["reasons"]
    assert len(calls) == 1


def test_minor_bump_is_blocked_by_patch_policy(tmp_path, registry):
    config = write_config(tmp_path, current_tag="1.2.3", policy="patch")
    registry({"demo": ["1.2.3", "1.2.4", "1.3.0"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "1.2.4"
    assert proposal["blocked_higher_tag"] == "1.3.0"
    assert "policy_patch_only" in proposal["reasons"]


def test_major_bump_is_blocked_by_minor_policy(tmp_path, registry):
    config = write_config(tmp_path, current_tag="1.2.3", policy="minor")
    registry({"demo": ["1.2.3", "1.3.0", "2.0.0"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "1.3.0"
    assert proposal["blocked_higher_tag"] == "2.0.0"
    assert "policy_minor_only" in proposal["reasons"]


def test_major_update_requires_explicit_approval(tmp_path, registry):
    config = write_config(
        tmp_path,
        current_tag="1.2.3",
        policy="major",
        require_approval=True,
    )
    registry({"demo": ["1.2.3", "2.0.0"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["status"] == "pending_approval"
    assert proposal["requires_approval"] is True
    assert proposal["suggested_tag"] == "2.0.0"
    assert "require_approval" in proposal["reasons"]


def test_exclude_skips_registry_call_and_proposal(tmp_path, registry):
    config = write_config(tmp_path, exclude=True)
    calls = registry({})

    report = run(config, tmp_path / "proposals.json")
    proposal = report["proposals"][0]

    assert proposal["status"] == "excluded"
    assert proposal["suggested_tag"] is None
    assert proposal["reasons"] == ["excluded_by_config"]
    assert calls == []


def test_skip_tags_filters_patterns_and_exact_tags(tmp_path, registry):
    config = write_config(
        tmp_path,
        policy="major",
        skip_tags=["*-rc*", "latest"],
    )
    registry({"demo": ["1.2.3", "2.0.0-rc1", "2.0.0", "latest"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["suggested_tag"] == "2.0.0"
    assert proposal["status"] == "proposed"
    assert "2.0.0-rc1" in proposal["skipped_tags"]
    assert "latest" in proposal["skipped_tags"]
    assert "2.0.0-rc1" not in proposal["candidate_tags"]


def test_pin_major_blocks_out_of_range_updates(tmp_path, registry):
    config = write_config(tmp_path, policy="major", pin_major=1)
    registry({"demo": ["1.2.3", "1.3.0", "2.0.0"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["suggested_tag"] == "1.3.0"
    assert proposal["blocked_higher_tag"] == "2.0.0"
    assert "pin_major" in proposal["reasons"]


def test_window_defers_proposal_outside_business_hours(tmp_path, registry):
    config = write_config(
        tmp_path,
        window={
            "days": ["sat", "sun"],
            "start": "00:00",
            "end": "23:59",
            "timezone": "UTC",
        },
    )
    registry({"demo": ["1.2.3", "1.2.4"]})

    report = run(
        config,
        tmp_path / "proposals.json",
        "--now",
        "2026-01-05T12:00:00+00:00",
    )
    proposal = report["proposals"][0]

    assert proposal["status"] == "deferred"
    assert proposal["suggested_tag"] == "1.2.4"
    assert "outside_window_day" in proposal["reasons"]


def test_missing_registry_configuration_fails_closed(tmp_path, monkeypatch):
    monkeypatch.delenv(update_images.BASE_URL_ENV, raising=False)
    monkeypatch.setattr(
        update_images,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("kein Aufruf erlaubt")),
    )
    config = write_config(tmp_path)
    output = tmp_path / "proposals.json"

    code = update_images.main(["--config", str(config), "--output", str(output)])

    assert code != 0
    assert not output.exists()


# --- Neue CLI-Flags der echten Pipeline -------------------------------------


def test_calver_dirs_allow_calver_tag(tmp_path, registry):
    config = write_config(tmp_path, current_tag="2025.12.1", policy="patch")
    registry({"demo": ["2025.12.1", "2026.01.15"]})

    proposal = run(
        config, tmp_path / "proposals.json", "--calver-dirs", "demo"
    )["proposals"][0]

    assert proposal["calver"] is True
    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "2026.01.15"
    assert "calver_allowed" in proposal["reasons"]


def test_calver_tag_is_blocked_without_flag(tmp_path, registry):
    config = write_config(tmp_path, current_tag="2025.12.1", policy="patch")
    registry({"demo": ["2025.12.1", "2026.01.15"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["calver"] is False
    assert proposal["status"] == "blocked"
    assert proposal["blocked_tag"] == "2026.01.15"
    assert "policy_patch_only" in proposal["reasons"]


def test_repeated_calver_dirs_occurrences_are_combined(tmp_path, registry):
    config = write_config(tmp_path, current_tag="2025.12.1", policy="patch")
    registry({"demo": ["2025.12.1", "2026.01.15"]})

    proposal = run(
        config,
        tmp_path / "proposals.json",
        "--calver-dirs",
        "other",
        "--calver-dirs",
        "demo",
    )["proposals"][0]

    assert proposal["suggested_tag"] == "2026.01.15"


def test_max_minor_step_limits_minor_jump(tmp_path, registry):
    config = write_config(tmp_path, current_tag="1.2.3", policy="minor")
    registry({"demo": ["1.2.3", "1.4.0", "1.5.0"]})

    proposal = run(
        config, tmp_path / "proposals.json", "--max-minor-step", "2"
    )["proposals"][0]

    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "1.4.0"
    assert proposal["blocked_higher_tag"] == "1.5.0"
    assert "max_minor_step" in proposal["reasons"]


def test_max_minor_step_without_flag_allows_jump(tmp_path, registry):
    config = write_config(tmp_path, current_tag="1.2.3", policy="minor")
    registry({"demo": ["1.2.3", "1.5.0"]})

    proposal = run(config, tmp_path / "proposals.json")["proposals"][0]

    assert proposal["suggested_tag"] == "1.5.0"
    assert "max_minor_step" not in proposal["reasons"]


def test_max_minor_step_rejects_zero(tmp_path):
    config = write_config(tmp_path)

    with pytest.raises(SystemExit) as excinfo:
        update_images.main(
            ["--config", str(config), "--output", str(tmp_path / "proposals.json"),
             "--max-minor-step", "0"]
        )

    assert excinfo.value.code == 2


def test_patch_only_images_blocks_non_patch_for_matching_name(tmp_path, registry):
    config = write_config(tmp_path, policy="major")
    registry({"demo": ["1.2.3", "1.3.0", "2.0.0"]})

    proposal = run(
        config, tmp_path / "proposals.json", "--patch-only-images", "demo"
    )["proposals"][0]

    assert proposal["patch_only"] is True
    assert proposal["status"] == "blocked"
    assert proposal["blocked_tag"] == "2.0.0"
    assert "patch_only" in proposal["reasons"]


def test_patch_only_images_uses_fnmatch_pattern(tmp_path, registry):
    config = write_config(tmp_path, policy="major")
    registry({"demo": ["1.2.3", "2.0.0"]})

    proposal = run(
        config, tmp_path / "proposals.json", "--patch-only-images", "dem*"
    )["proposals"][0]

    assert proposal["status"] == "blocked"
    assert "patch_only" in proposal["reasons"]


def test_patch_only_images_does_not_affect_other_names(tmp_path, registry):
    config = write_config(tmp_path, policy="major")
    registry({"demo": ["1.2.3", "2.0.0"]})

    proposal = run(
        config, tmp_path / "proposals.json", "--patch-only-images", "other"
    )["proposals"][0]

    assert proposal["patch_only"] is False
    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "2.0.0"


def test_exclude_dirs_skips_registry_call(tmp_path, registry):
    config = write_config(tmp_path)
    calls = registry({})

    proposal = run(
        config, tmp_path / "proposals.json", "--exclude-dirs", "demo"
    )["proposals"][0]

    assert proposal["status"] == "excluded"
    assert proposal["suggested_tag"] is None
    assert proposal["reasons"] == ["excluded_by_cli"]
    assert calls == []


def test_resolve_beta_maps_beta_tag_to_stable_tag(tmp_path, registry):
    config = write_config(tmp_path, policy="major")
    beta_file = tmp_path / "beta-tags.json"
    beta_file.write_text(json.dumps({"1.3.0-beta1": "1.3.0"}), encoding="utf-8")
    registry({"demo": ["1.2.3", "1.3.0-beta1"]})

    proposal = run(
        config, tmp_path / "proposals.json", "--resolve-beta", str(beta_file)
    )["proposals"][0]

    assert proposal["status"] == "proposed"
    assert proposal["suggested_tag"] == "1.3.0"
    assert "1.3.0" in proposal["candidate_tags"]
    assert proposal["beta_resolutions"] == [{"from": "1.3.0-beta1", "to": "1.3.0"}]


def test_resolve_beta_with_invalid_mapping_fails_closed(tmp_path, registry):
    config = write_config(tmp_path)
    beta_file = tmp_path / "beta-tags.json"
    beta_file.write_text(json.dumps(["1.3.0-beta1"]), encoding="utf-8")
    calls = registry({"demo": ["1.2.3", "1.2.4"]})
    output = tmp_path / "proposals.json"

    code = update_images.main(
        ["--config", str(config), "--output", str(output), "--resolve-beta", str(beta_file)]
    )

    assert code != 0
    assert not output.exists()
    assert calls == []


def test_report_major_updates_writes_separate_file(tmp_path, registry):
    config = write_config(tmp_path, policy="patch")
    registry({"demo": ["1.2.3", "1.2.4", "2.0.0"]})

    report = run(
        config, tmp_path / "proposals.json", "--report-major-updates"
    )
    major_report = json.loads((tmp_path / "major-updates.json").read_text(encoding="utf-8"))

    assert report["proposals"][0]["suggested_tag"] == "1.2.4"
    assert major_report["count"] == 1
    assert major_report["major_updates"][0]["image"] == "demo"
    assert major_report["major_updates"][0]["major_candidates"] == ["2.0.0"]
    assert major_report["major_updates"][0]["suggested_tag"] == "1.2.4"


def test_no_major_report_without_flag(tmp_path, registry):
    config = write_config(tmp_path, policy="patch")
    registry({"demo": ["1.2.3", "2.0.0"]})

    run(config, tmp_path / "proposals.json")

    assert not (tmp_path / "major-updates.json").exists()


def test_output_to_stdout_when_no_output_flag(tmp_path, registry, capsys):
    config = write_config(tmp_path)
    registry({"demo": ["1.2.3", "1.2.4"]})

    code = update_images.main(["--config", str(config)])

    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["proposals"][0]["suggested_tag"] == "1.2.4"
