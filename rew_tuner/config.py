from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ConfigError(RuntimeError):
    pass


def load_json_yaml(path: Path) -> dict[str, Any]:
    """Load JSON-formatted YAML.

    The shipped *.yaml files intentionally use JSON syntax, which is valid YAML
    and lets the v1 tool run without PyYAML. If PyYAML is installed, regular YAML
    is also accepted.
    """
    text = path.read_text(encoding="utf-8")
    try:
        value = json.loads(text)
    except json.JSONDecodeError as json_error:
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise ConfigError(
                f"{path} is not JSON-formatted YAML and PyYAML is not installed."
            ) from json_error
        value = yaml.safe_load(text)

    if not isinstance(value, dict):
        raise ConfigError(f"{path} must contain an object at the top level.")
    return value


def write_json_yaml(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


@dataclass(frozen=True)
class Paths:
    root: Path
    config_dir: Path
    output_dir: Path
    tools_dir: Path

    @classmethod
    def from_root(cls, root: Path) -> "Paths":
        return cls(
            root=root,
            config_dir=root / "config",
            output_dir=root / "outputs",
            tools_dir=root / "tools",
        )


def load_all(paths: Paths) -> dict[str, Any]:
    system = load_json_yaml(paths.config_dir / "system.yaml")
    tuning_path = paths.config_dir / "tuning_profile.yaml"
    return {
        "system": system,
        "limits": load_json_yaml(paths.config_dir / "limits.yaml"),
        "dsp_ui": load_json_yaml(paths.config_dir / "dsp_ui_profile.yaml"),
        "tuning": (
            load_json_yaml(tuning_path)
            if tuning_path.exists()
            else default_tuning_profile(system)
        ),
    }


def default_tuning_profile(system: dict[str, Any]) -> dict[str, Any]:
    channels = {}
    for key, item in system.get("channels", {}).items():
        if not item.get("enabled", True):
            continue
        channels[key] = {
            "highpass_hz": 0.0,
            "lowpass_hz": 0.0,
            "filter_type": "Linkwitz-Riley",
            "slope_db_oct": 24,
            "eq_min_hz": 0.0,
            "eq_max_hz": 0.0,
            "rew_target_level_db": None,
            "target_adjustment_db": 0.0,
            "verified_boost_centers_hz": [],
        }
    return {
        "setup_complete": False,
        "house_curve": "config/target_curve.txt",
        "system_target_level_db": 75.0,
        "smoothing_fraction": 6,
        "channels": channels,
    }


def channel_target_level(tuning: dict[str, Any], channel_profile: dict[str, Any]) -> float:
    """Use REW's per-measurement reference when available, otherwise the fallback level."""
    reference = channel_profile.get("rew_target_level_db")
    if reference not in (None, ""):
        adjustment = channel_profile.get(
            "target_adjustment_db", channel_profile.get("target_offset_db", 0.0)
        )
        return float(reference) + float(adjustment)
    return float(tuning.get("system_target_level_db", 75.0)) + float(
        channel_profile.get(
            "target_adjustment_db", channel_profile.get("target_offset_db", 0.0)
        )
    )


def ensure_dirs(paths: Paths) -> None:
    paths.config_dir.mkdir(parents=True, exist_ok=True)
    paths.output_dir.mkdir(parents=True, exist_ok=True)
    paths.tools_dir.mkdir(parents=True, exist_ok=True)
