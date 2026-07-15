from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ahk import build_action_file, load_plan, run_ahk, write_values_file
from .config import Paths, channel_target_level, ensure_dirs, load_all, write_json_yaml
from .report import write_session_report
from .response import FrequencyResponse, parse_frequency_response
from .rew_client import REWClient, REWError
from .target import load_target_curve
from .tuning import CorrectionPlan, DelaySetting, recommend_corrections, write_corrections


def root_path() -> Path:
    return Path.cwd()


def command_init(args: argparse.Namespace) -> int:
    paths = Paths.from_root(root_path())
    ensure_dirs(paths)
    defaults = default_configs()
    for name, value in defaults.items():
        path = paths.config_dir / name
        if path.exists() and not args.force:
            continue
        if isinstance(value, str):
            path.write_text(value, encoding="utf-8")
        else:
            write_json_yaml(path, value)
    return 0


def command_doctor(args: argparse.Namespace) -> int:
    paths = Paths.from_root(root_path())
    configs = load_all(paths)
    client = REWClient(args.rew_url, timeout=args.timeout)
    print(f"Workspace: {paths.root}")
    print(f"Config: {paths.config_dir}")
    print(f"Outputs: {paths.output_dir}")
    print(f"REW API: {'available' if client.is_available() else 'not reachable'} at {args.rew_url}")
    ahk_exe = configs["dsp_ui"].get("autohotkey_exe") or "AutoHotkey64.exe / AutoHotkey.exe on PATH"
    print(f"AutoHotkey: {ahk_exe}")
    active_channels = [
        key
        for key, value in configs["system"].get("channels", {}).items()
        if value.get("enabled", True)
    ]
    print(f"Channels: {', '.join(active_channels)}")
    return 0


def command_scan(args: argparse.Namespace) -> int:
    client = REWClient(args.rew_url, timeout=args.timeout)
    for item in client.measurements():
        print(json.dumps(item, indent=2))
    return 0


def _load_response(args: argparse.Namespace, client: REWClient) -> tuple[FrequencyResponse, dict]:
    if args.response_json:
        payload = json.loads(Path(args.response_json).read_text(encoding="utf-8"))
        summary = {"name": Path(args.response_json).stem}
        measurement_id = "offline"
    else:
        if args.measurement == "latest":
            summary = client.latest_measurement()
        else:
            summary = next(
                (
                    item
                    for item in client.measurements()
                    if client.measurement_id(item) == args.measurement
                ),
                {"uuid": args.measurement},
            )
        measurement_id = client.measurement_id(summary)
        payload = client.frequency_response(measurement_id, unit=args.unit)
    return parse_frequency_response(payload, summary, measurement_id), summary


def command_analyze(args: argparse.Namespace) -> int:
    from .wizard import methodology_setup_complete

    paths = Paths.from_root(root_path())
    configs = load_all(paths)
    client = REWClient(args.rew_url, timeout=args.timeout)
    response, _ = _load_response(args, client)
    target = load_target_curve(paths.config_dir / "target_curve.txt")
    tuning = configs.get("tuning", {})
    if not methodology_setup_complete(configs):
        raise ValueError(
            "Tuning setup is incomplete. Run the wizard and confirm DSP crossovers, acoustic target crossovers, and target levels first."
        )
    channel_profile = dict(tuning.get("channels", {}).get(args.channel, {}))
    channel_profile["target_level_db"] = channel_target_level(tuning, channel_profile)
    plan = recommend_corrections(
        response,
        target,
        args.channel,
        configs["limits"],
        channel_profile,
        int(tuning.get("smoothing_fraction", 6)),
    )
    json_path, csv_path = write_corrections(paths.output_dir, plan)
    values_path = write_values_file(paths.output_dir, plan)
    artifacts = build_action_file(paths.output_dir, configs["dsp_ui"], plan)
    report_path = write_session_report(paths.output_dir, plan, artifacts.action_file)
    print(f"Wrote {json_path}")
    print(f"Wrote {csv_path}")
    print(f"Wrote {values_path}")
    print(f"Wrote {artifacts.action_file}")
    print(f"Wrote {report_path}")
    return 0


def command_apply(args: argparse.Namespace) -> int:
    paths = Paths.from_root(root_path())
    configs = load_all(paths)
    plan = load_plan(Path(args.corrections))
    values_path = write_values_file(paths.output_dir, plan)
    artifacts = build_action_file(paths.output_dir, configs["dsp_ui"], plan)
    print(f"Wrote {values_path}")
    print(f"Wrote {artifacts.action_file}")
    if args.execute:
        result = run_ahk(configs["dsp_ui"], paths.tools_dir / "dsp_entry.ahk", artifacts)
        print(result.stdout, end="")
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="")
        return result.returncode
    print("Dry run only. Re-run with --execute to send actions to the DSP UI.")
    return 0


def _summary_name(summary: dict) -> str:
    return str(summary.get("title") or summary.get("name") or summary.get("measurementName") or "")


def _summary_delay_ms(summary: dict) -> float | None:
    for key in (
        "systemDelayMs",
        "system delay ms",
        "delayMs",
    ):
        if key in summary:
            try:
                return float(summary[key])
            except (TypeError, ValueError):
                continue

    # REW's current API exposes `delay` in seconds, despite the UI displaying
    # the same value in milliseconds. Older payloads may use `systemDelay`.
    for key in ("systemDelay", "delay"):
        if key in summary:
            try:
                return float(summary[key]) * 1000.0
            except (TypeError, ValueError):
                continue
    return None


def command_align_delays(args: argparse.Namespace) -> int:
    paths = Paths.from_root(root_path())
    configs = load_all(paths)
    client = REWClient(args.rew_url, timeout=args.timeout)
    system_channels = configs["system"].get("channels", {})
    delay_limits = configs["limits"].get("delay", {})
    max_delay = float(delay_limits.get("max_delay_ms", 20.0))
    max_step = float(delay_limits.get("max_step_ms", 1.0))
    selected = args.channels or [
        key for key, value in system_channels.items() if value.get("enabled", True)
    ]

    matches: dict[str, tuple[dict, float]] = {}
    for summary in client.measurements():
        name = _summary_name(summary).lower()
        delay = _summary_delay_ms(summary)
        if delay is None:
            continue
        for channel in selected:
            label = str(system_channels.get(channel, {}).get("label", "")).lower()
            if channel.lower() in name or (label and label in name):
                matches[channel] = (summary, delay)

    if len(matches) < 2:
        raise ValueError(
            "Need at least two REW measurements with channel names and system delay values. "
            "Use acoustic timing reference or sweep-file timing, then name measurements with CH keys."
        )

    target_delay = max(delay for _, delay in matches.values())
    delay_settings: list[DelaySetting] = []
    warnings: list[str] = []
    for channel in selected:
        if channel not in matches:
            warnings.append(f"No timed measurement matched {channel}.")
            continue
        summary, measured_delay = matches[channel]
        requested = target_delay - measured_delay
        limited = max(0.0, min(max_delay, requested))
        if limited > max_step:
            warnings.append(
                f"{channel} delay change {limited:.2f} ms exceeds per-iteration max_step_ms {max_step:.2f}; "
                f"writing {max_step:.2f} ms for this pass."
            )
            limited = max_step
        delay_settings.append(
            DelaySetting(
                channel=channel,
                delay_ms=round(limited, 2),
                reason=f"Align {measured_delay:.2f} ms measurement delay to slowest channel {target_delay:.2f} ms",
            )
        )

    plan = CorrectionPlan(
        measurement_name="delay_alignment",
        measurement_id="multiple",
        channel=delay_settings[0].channel,
        status="needs_adjustment",
        rms_error_db=0.0,
        peak_error_db=0.0,
        filters=[],
        delays=delay_settings,
        warnings=warnings,
    )
    json_path, csv_path = write_corrections(paths.output_dir, plan)
    artifacts = build_action_file(paths.output_dir, configs["dsp_ui"], plan)
    report_path = write_session_report(paths.output_dir, plan, artifacts.action_file)
    print(f"Wrote {json_path}")
    print(f"Wrote {csv_path}")
    print(f"Wrote {artifacts.action_file}")
    print(f"Wrote {report_path}")
    return 0


def command_calibration_files(args: argparse.Namespace) -> int:
    paths = Paths.from_root(root_path())
    ensure_dirs(paths)
    labels = [
        "peq_first_fc",
        "ch1_button",
        "ch1_delay",
        "ch2_button",
        "ch2_delay",
        "ch3_button",
        "ch3_delay",
        "ch4_button",
        "ch4_delay",
        "ch5_button",
        "ch5_delay",
        "ch6_button",
        "ch6_delay",
        "ch7_button",
        "ch7_delay",
        "ch8_button",
        "ch8_delay",
    ]
    label_path = paths.config_dir / "calibration_labels.txt"
    label_path.write_text("\n".join(labels) + "\n", encoding="utf-8")
    print(f"Wrote {label_path}")
    print(f"Run tools/calibrate_ui.ahk, place the mouse over each requested point, and press Ctrl+Alt+C.")
    return 0


def command_wizard(args: argparse.Namespace) -> int:
    from .wizard import run_wizard

    paths = Paths.from_root(root_path())
    run_wizard(paths, args.rew_url, args.timeout)
    return 0


def default_configs() -> dict[str, object]:
    channels = {
        "CH1": {"label": "FL Mid-Hi", "role": "mid_hi", "enabled": True, "button_x": 582, "button_y": 821, "delay_x": 603, "delay_y": 1031},
        "CH2": {"label": "FR Mid-Hi", "role": "mid_hi", "enabled": True, "button_x": 735, "button_y": 821, "delay_x": 754, "delay_y": 1031},
        "CH3": {"label": "FL MidBass", "role": "midbass", "enabled": True, "button_x": 888, "button_y": 821, "delay_x": 908, "delay_y": 1031},
        "CH4": {"label": "FR MidBass", "role": "midbass", "enabled": True, "button_x": 1064, "button_y": 821, "delay_x": 1065, "delay_y": 1031},
        "CH5": {"label": "RL Woofer", "role": "woofer", "enabled": True, "button_x": 1213, "button_y": 821, "delay_x": 1217, "delay_y": 1031},
        "CH6": {"label": "RR Woofer", "role": "woofer", "enabled": True, "button_x": 1375, "button_y": 821, "delay_x": 1371, "delay_y": 1031},
        "CH7": {"label": "R Sub", "role": "sub", "enabled": True, "button_x": 1537, "button_y": 821, "delay_x": 1522, "delay_y": 1031},
        "CH8": {"label": "L Sub", "role": "sub", "enabled": True, "button_x": 1683, "button_y": 821, "delay_x": 1680, "delay_y": 1031},
        "CH9": {"label": "Unused", "role": "unused", "enabled": False, "button_x": 1833, "button_y": 821, "delay_x": 1830, "delay_y": 1031},
        "CH10": {"label": "Unused", "role": "unused", "enabled": False, "button_x": 1971, "button_y": 821, "delay_x": 1976, "delay_y": 1031},
    }
    return {
        "system.yaml": {
            "name": "Configurable active car audio system",
            "measurement_method": "usb_mic_sweeps",
            "channels": {key: {k: v for k, v in value.items() if k not in ("button_x", "button_y", "delay_x", "delay_y")} for key, value in channels.items()},
            "pairs": [["CH1", "CH2"], ["CH3", "CH4"], ["CH5", "CH6"], ["CH7", "CH8"]],
            "sub_main_pairs": [["CH7", "CH4"], ["CH8", "CH3"]],
        },
        "limits.yaml": {
            "analysis": {"start_hz": 20, "end_hz": 20000, "target_tolerance_db": 2.0, "max_iterations": 5},
            "peq": {"max_filters_per_iteration": 10, "max_cut_db": 6.0, "max_boost_db": 6.0, "max_gain_step_db": 3.0, "min_q": 0.4, "max_q": 8.0, "max_boost_q": 4.0, "min_boost_octaves": 0.1667},
            "delay": {"max_delay_ms": 20.0, "max_step_ms": 1.0, "large_change_confirm_ms": 0.5},
            "safety": {"require_confirmation_for_polarity": True, "require_confirmation_for_crossover": True},
        },
        "dsp_ui_profile.yaml": {
            "autohotkey_exe": "",
            "coordinate_mode": "screen",
            "screen_size_reference": {"width": 2048, "height": 1152},
            "window": {"title_contains": "Junsun", "process_name": ""},
            "peq_grid": {"first_x": 429, "column_step": 53, "fc_y": 554, "q_y": 586, "gain_y": 617, "enter_advances": True},
            "channels": channels,
        },
        "tuning_profile.yaml": {
            "setup_complete": False,
            "house_curve": "config/target_curve.txt",
            "system_target_level_db": 75.0,
            "smoothing_fraction": 6,
            "channels": {
                key: {
                    "highpass_hz": 0.0,
                    "lowpass_hz": 0.0,
                    "target_highpass_hz": 0.0,
                    "target_lowpass_hz": 0.0,
                    "filter_type": "Linkwitz-Riley",
                    "slope_db_oct": 24,
                    "eq_min_hz": 0.0,
                    "eq_max_hz": 0.0,
                    "rew_target_level_db": None,
                    "target_adjustment_db": 0.0,
                    "verified_boost_centers_hz": [],
                }
                for key, value in channels.items()
                if value.get("enabled", True)
            },
        },
        "target_curve.txt": (
            "# frequency_hz target_db\n"
            "20 8\n"
            "40 8\n"
            "80 6\n"
            "160 4\n"
            "320 2\n"
            "1000 0\n"
            "3000 -1\n"
            "10000 -3\n"
            "20000 -5\n"
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Guided REW + AutoHotkey car audio tuning assistant")
    parser.add_argument("--rew-url", default="http://127.0.0.1:4735")
    parser.add_argument("--timeout", type=float, default=3.0)
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="Create default config files")
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=command_init)

    doctor = sub.add_parser("doctor", help="Check local configuration and REW availability")
    doctor.set_defaults(func=command_doctor)

    scan = sub.add_parser("scan", help="Print REW measurement summaries")
    scan.set_defaults(func=command_scan)

    analyze = sub.add_parser("analyze", help="Analyze a REW measurement and write corrections")
    analyze.add_argument("--channel", required=True, help="Channel key such as CH1")
    analyze.add_argument("--measurement", default="latest", help="REW UUID/index or latest")
    analyze.add_argument("--unit", default="SPL")
    analyze.add_argument("--response-json", help="Offline REW-like frequency response JSON for testing")
    analyze.set_defaults(func=command_analyze)

    apply = sub.add_parser("apply", help="Generate or execute AHK actions from corrections.json")
    apply.add_argument("--corrections", default="outputs/corrections.json")
    apply.add_argument("--execute", action="store_true")
    apply.set_defaults(func=command_apply)

    align = sub.add_parser("align-delays", help="Create delay corrections from timed REW measurements")
    align.add_argument("--channels", nargs="*", help="Channel keys to include, defaults to all configured channels")
    align.set_defaults(func=command_align_delays)

    calibration = sub.add_parser("calibration-files", help="Create labels used by the AHK calibration helper")
    calibration.set_defaults(func=command_calibration_files)

    wizard = sub.add_parser("wizard", help="Open the guided desktop tuning wizard")
    wizard.set_defaults(func=command_wizard)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (REWError, FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
