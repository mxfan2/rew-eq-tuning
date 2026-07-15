from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .tuning import CorrectionPlan


@dataclass(frozen=True)
class AHKArtifacts:
    action_file: Path
    log_file: Path


def write_values_file(output_dir: Path, plan: CorrectionPlan) -> Path:
    """Write plain Fc/Q/Gain rows for the simple DSP entry script."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "values.txt"
    values: list[str] = []
    for item in plan.filters:
        values.extend((str(item.frequency_hz), str(item.q), str(item.gain_db)))
    path.write_text("\n".join(values) + ("\n" if values else ""), encoding="utf-8")
    return path


def _channel_profile(profile: dict[str, Any], channel: str) -> dict[str, Any]:
    channels = profile.get("channels", {})
    if channel not in channels:
        raise KeyError(f"Channel {channel!r} is missing from dsp_ui_profile.yaml")
    return channels[channel]


def build_action_file(
    output_dir: Path,
    profile: dict[str, Any],
    plan: CorrectionPlan,
) -> AHKArtifacts:
    output_dir.mkdir(parents=True, exist_ok=True)
    action_file = output_dir / "ahk_actions.tsv"
    log_file = output_dir / "ahk_run_log.txt"
    window = profile.get("window", {})
    title = str(window.get("title_contains", ""))
    channel = _channel_profile(profile, plan.channel)
    peq = profile.get("peq_grid", {})

    lines: list[str] = [f"FOCUS\t{title}"]

    connection = profile.get("connection", {})
    if "button_x" in connection and "button_y" in connection:
        lines.extend(
            [
                f"CONNECT_IF_RED\t{connection['button_x']}\t{connection['button_y']}",
                "SLEEP\t1000",
            ]
        )

    if plan.filters and "mode_button_x" in peq and "mode_button_y" in peq:
        lines.extend(
            [
                f"CLICK\t{peq['mode_button_x']}\t{peq['mode_button_y']}\tselect PEQ mode",
                "SLEEP\t250",
            ]
        )

    lines.extend(
        [
            f"CLICK\t{channel['button_x']}\t{channel['button_y']}\tselect {plan.channel}",
            "SLEEP\t150",
        ]
    )

    if plan.filters:
        first_x = int(peq.get("first_x", 429))
        fc_y = int(peq.get("fc_y", 554))
        lines.extend(
            [
                f"CLICK\t{first_x}\t{fc_y}\tPEQ 1 Fc",
                "SLEEP\t100",
            ]
        )

    for item in plan.filters:
        lines.extend(
            [
                f"TYPE_ENTER\t{item.frequency_hz}",
                f"TYPE_ENTER\t{item.q}",
                f"TYPE_ENTER\t{item.gain_db}",
                "SLEEP\t50",
            ]
        )

    for item in plan.delays:
        delay_channel = _channel_profile(profile, item.channel)
        lines.extend(
            [
                f"CLICK\t{delay_channel['delay_x']}\t{delay_channel['delay_y']}\tdelay {item.channel}",
                f"TYPE_ENTER\t{item.delay_ms}",
            ]
        )

    action_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return AHKArtifacts(action_file=action_file, log_file=log_file)


def find_ahk(profile: dict[str, Any]) -> str | None:
    configured = profile.get("autohotkey_exe")
    if configured and Path(str(configured)).exists():
        return str(configured)
    on_path = shutil.which("AutoHotkey64.exe") or shutil.which("AutoHotkey.exe")
    if on_path:
        return on_path
    common_paths = [
        Path("C:/Program Files/AutoHotkey/v2/AutoHotkey64.exe"),
        Path.home() / "AppData/Local/Programs/AutoHotkey/v2/AutoHotkey64.exe",
    ]
    return next((str(path) for path in common_paths if path.exists()), None)


def run_ahk(profile: dict[str, Any], script: Path, artifacts: AHKArtifacts) -> subprocess.CompletedProcess[str]:
    ahk = find_ahk(profile)
    if not ahk:
        raise FileNotFoundError("AutoHotkey v2 executable was not found. Set autohotkey_exe in dsp_ui_profile.yaml.")
    return subprocess.run(
        [ahk, str(script), str(artifacts.action_file), str(artifacts.log_file)],
        cwd=str(script.parent.parent),
        text=True,
        capture_output=True,
        check=False,
    )


def load_plan(path: Path) -> CorrectionPlan:
    from .tuning import DelaySetting, PEQFilter, CorrectionPlan

    data = json.loads(path.read_text(encoding="utf-8"))
    return CorrectionPlan(
        measurement_name=data.get("measurement_name", ""),
        measurement_id=data.get("measurement_id", ""),
        channel=data.get("channel", ""),
        status=data.get("status", ""),
        rms_error_db=float(data.get("rms_error_db", 0.0)),
        peak_error_db=float(data.get("peak_error_db", 0.0)),
        filters=[PEQFilter(**item) for item in data.get("filters", [])],
        delays=[DelaySetting(**item) for item in data.get("delays", [])],
        warnings=list(data.get("warnings", [])),
        candidate_boosts=[PEQFilter(**item) for item in data.get("candidate_boosts", [])],
        analysis_details=dict(data.get("analysis_details", {})),
    )
