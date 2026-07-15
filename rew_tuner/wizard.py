from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from .ahk import build_action_file, find_ahk, load_plan, write_values_file
from .config import Paths, channel_target_level, load_all, load_json_yaml, write_json_yaml
from .report import write_all_channels_report, write_session_report
from .response import parse_frequency_response
from .rew_client import REWClient
from .target import load_target_curve
from .tuning import CorrectionPlan, recommend_corrections, write_corrections


def active_channels(system: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        key: value
        for key, value in system.get("channels", {}).items()
        if value.get("enabled", True)
    }


def methodology_setup_complete(configs: dict[str, Any]) -> bool:
    tuning = configs.get("tuning", {})
    if not tuning.get("setup_complete"):
        return False
    profiles = tuning.get("channels", {})
    required = (
        "highpass_hz",
        "lowpass_hz",
        "target_highpass_hz",
        "target_lowpass_hz",
        "filter_type",
        "slope_db_oct",
    )
    return all(
        channel in profiles and all(key in profiles[channel] for key in required)
        for channel in active_channels(configs.get("system", {}))
    )


def required_calibration_labels(system: dict[str, Any]) -> list[str]:
    labels = ["peq_first_fc"]
    for channel in active_channels(system):
        key = channel.lower()
        labels.extend((f"{key}_button", f"{key}_delay"))
    return labels


def read_calibration_points(path: Path) -> dict[str, tuple[int, int]]:
    points: dict[str, tuple[int, int]] = {}
    if not path.exists():
        return points
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        parts = raw_line.strip().split("\t")
        if len(parts) != 3:
            continue
        try:
            points[parts[0]] = (int(parts[1]), int(parts[2]))
        except ValueError:
            continue
    return points


def apply_calibration(paths: Paths) -> int:
    system = load_json_yaml(paths.config_dir / "system.yaml")
    required = required_calibration_labels(system)
    points = read_calibration_points(paths.output_dir / "calibration_points.tsv")
    missing = [label for label in required if label not in points]
    if missing:
        raise ValueError(f"Calibration is incomplete; missing: {', '.join(missing)}")

    profile_path = paths.config_dir / "dsp_ui_profile.yaml"
    profile = load_json_yaml(profile_path)
    first_x, fc_y = points["peq_first_fc"]
    profile.setdefault("peq_grid", {})["first_x"] = first_x
    profile["peq_grid"]["fc_y"] = fc_y
    for channel in active_channels(system):
        key = channel.lower()
        button_x, button_y = points[f"{key}_button"]
        delay_x, delay_y = points[f"{key}_delay"]
        channel_profile = profile.setdefault("channels", {}).setdefault(channel, {})
        channel_profile.update(
            {
                "button_x": button_x,
                "button_y": button_y,
                "delay_x": delay_x,
                "delay_y": delay_y,
            }
        )
    write_json_yaml(profile_path, profile)
    return len(required)


def matched_measurements(
    summaries: list[dict[str, Any]], system: dict[str, Any]
) -> dict[str, bool]:
    names = [str(item.get("title") or item.get("name") or "").lower() for item in summaries]
    return {
        channel: any(channel.lower() in name for name in names)
        for channel in active_channels(system)
    }


def measurement_name(summary: dict[str, Any]) -> str:
    return str(summary.get("title") or summary.get("name") or summary.get("measurementName") or "")


def latest_measurement_for_channel(
    summaries: list[dict[str, Any]], channel: str, label: str = ""
) -> dict[str, Any] | None:
    channel_key = channel.lower()
    label_key = label.lower()
    matches = [
        item
        for item in summaries
        if channel_key in measurement_name(item).lower()
        or (label_key and label_key in measurement_name(item).lower())
    ]
    return matches[-1] if matches else None


def analyze_channel(
    paths: Paths,
    configs: dict[str, Any],
    client: REWClient,
    channel: str,
) -> tuple[CorrectionPlan, Path, Path]:
    tuning = configs.get("tuning", {})
    if not methodology_setup_complete(configs):
        raise ValueError(
            "Complete and save Tuning setup, including DSP and acoustic target crossovers, before analysis."
        )
    channel_config = configs["system"].get("channels", {}).get(channel, {})
    summary = latest_measurement_for_channel(
        client.measurements(), channel, str(channel_config.get("label", ""))
    )
    if summary is None:
        raise ValueError(f"No REW measurement name contains {channel}.")
    measurement_id = client.measurement_id(summary)
    payload = client.frequency_response(measurement_id, unit="SPL")
    response = parse_frequency_response(payload, summary, measurement_id)
    target = load_target_curve(paths.config_dir / "target_curve.txt")
    channel_profile = dict(tuning.get("channels", {}).get(channel, {}))
    channel_profile["target_level_db"] = channel_target_level(tuning, channel_profile)
    plan = recommend_corrections(
        response,
        target,
        channel,
        configs["limits"],
        channel_profile,
        int(tuning.get("smoothing_fraction", 6)),
    )
    channel_output_dir = paths.output_dir / channel
    write_corrections(channel_output_dir, plan)
    values_path = write_values_file(channel_output_dir, plan)
    artifacts = build_action_file(channel_output_dir, configs["dsp_ui"], plan)
    report_path = write_session_report(channel_output_dir, plan, artifacts.action_file)
    return plan, values_path, report_path


class TuningWizard:
    def __init__(self, paths: Paths, rew_url: str, timeout: float):
        import tkinter as tk
        from tkinter import ttk

        self.tk = tk
        self.ttk = ttk
        self.paths = paths
        self.client = REWClient(rew_url, timeout)
        self.configs = load_all(paths)
        self.plans: dict[str, CorrectionPlan] = {}
        self.values_paths: dict[str, Path] = {}
        self.report_paths: dict[str, Path] = {}
        self.all_report_path = paths.output_dir / "all_channels_session_report.md"
        self.entry_process: subprocess.Popen[Any] | None = None
        self.entry_process_channels: list[str] = []
        channel_keys = list(active_channels(self.configs["system"]))
        self.entry_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.review_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.remeasurement_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.level_match_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.summing_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.alignment_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.system_verify_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        self.listening_complete: dict[str, bool] = {channel: False for channel in channel_keys}
        for channel in channel_keys:
            channel_dir = paths.output_dir / channel
            plan_path = channel_dir / "corrections.json"
            values_path = channel_dir / "values.txt"
            report_path = channel_dir / "session_report.md"
            if not (plan_path.exists() and values_path.exists() and report_path.exists()):
                continue
            try:
                restored = load_plan(plan_path)
            except (OSError, ValueError, KeyError):
                continue
            if restored.channel != channel:
                continue
            self.plans[channel] = restored
            self.values_paths[channel] = values_path
            self.report_paths[channel] = report_path
            self.entry_complete[channel] = not bool(restored.filters)
        self.step = 0
        self.steps = [
            "Welcome",
            "Hardware",
            "REW connection",
            "Mouse calibration",
            "Tuning setup",
            "REW measurement setup",
            "Channel measurements",
            "Analyze a channel",
            "Review Fc / Q / Gain values",
            "Enter values into the DSP",
            "Remeasure the PEQ pass",
            "Level match to individual targets",
            "Verify summing and polarity",
            "Impulse / phase time alignment",
            "Post-alignment system verification",
            "Final listening and preset save",
            "Complete",
        ]

        self.root = tk.Tk()
        self.root.title("REW Car Audio Tuning Wizard")
        self.root.geometry("820x700")
        self.root.minsize(720, 620)

        outer = ttk.Frame(self.root, padding=22)
        outer.pack(fill="both", expand=True)
        self.progress = ttk.Label(outer, font=("Segoe UI", 10))
        self.progress.pack(anchor="w")
        self.title = ttk.Label(outer, font=("Segoe UI Semibold", 20))
        self.title.pack(anchor="w", pady=(8, 14))
        self.body = tk.Text(
            outer,
            wrap="word",
            height=15,
            relief="flat",
            background=self.root.cget("background"),
            font=("Segoe UI", 11),
            cursor="arrow",
        )
        self.body.pack(fill="both", expand=True)
        self.status = ttk.Label(outer, font=("Segoe UI Semibold", 10), wraplength=630)
        self.status.pack(anchor="w", fill="x", pady=(12, 8))

        self.channel_frame = ttk.Frame(outer)
        ttk.Label(self.channel_frame, text="Channel:").pack(side="left")
        self.selected_channel = tk.StringVar(value=channel_keys[0] if channel_keys else "CH1")
        self.channel_box = ttk.Combobox(
            self.channel_frame,
            textvariable=self.selected_channel,
            values=channel_keys,
            state="readonly",
            width=10,
        )
        self.channel_box.pack(side="left", padx=(8, 0))
        self.channel_box.bind("<<ComboboxSelected>>", self.on_channel_changed)
        ttk.Label(self.channel_frame, text="Apply this step to:").pack(side="left", padx=(24, 0))
        self.scope = tk.StringVar(value="Selected channel")
        self.scope_box = ttk.Combobox(
            self.channel_frame,
            textvariable=self.scope,
            values=("Selected channel", "All channels"),
            state="readonly",
            width=17,
        )
        self.scope_box.pack(side="left", padx=(8, 0))
        self.scope_box.bind("<<ComboboxSelected>>", self.on_scope_changed)

        self.checklist = ttk.Label(
            outer,
            font=("Segoe UI", 9),
            wraplength=760,
            justify="left",
        )
        self.checklist.pack(anchor="w", fill="x", pady=(8, 4))

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=(8, 0))
        self.back = ttk.Button(buttons, text="Back", command=self.go_back)
        self.back.pack(side="left")
        self.action = ttk.Button(buttons, command=self.run_action)
        self.action.pack(side="left", padx=8)
        self.next = ttk.Button(buttons, text="Next", command=self.go_next)
        self.next.pack(side="right")
        self.render()

    def set_body(self, text: str) -> None:
        self.body.configure(state="normal")
        self.body.delete("1.0", "end")
        self.body.insert("1.0", text.strip())
        self.body.configure(state="disabled")

    def rew_status(self) -> str:
        return "REW API is connected." if self.client.is_available() else "REW API is not connected."

    def calibration_status(self) -> str:
        required = required_calibration_labels(self.configs["system"])
        points = read_calibration_points(self.paths.output_dir / "calibration_points.tsv")
        complete = sum(label in points for label in required)
        return f"Calibration points recorded: {complete}/{len(required)}"

    def measurement_status(self) -> str:
        if not self.client.is_available():
            return "Start REW and its API, then click Refresh measurements."
        matches = matched_measurements(self.client.measurements(), self.configs["system"])
        lines = []
        for channel, found in matches.items():
            label = self.configs["system"]["channels"][channel]["label"]
            lines.append(f"{'✓' if found else '○'} {channel} — {label}")
        return "\n".join(lines)

    def channels_in_scope(self) -> list[str]:
        if self.scope.get() == "All channels":
            return list(active_channels(self.configs["system"]))
        return [self.selected_channel.get()]

    def current_plan(self) -> CorrectionPlan | None:
        return self.plans.get(self.selected_channel.get())

    def plan_status(self, channel: str | None = None) -> str:
        if channel is None and self.scope.get() == "All channels":
            total = len(active_channels(self.configs["system"]))
            filters = sum(len(plan.filters) for plan in self.plans.values())
            return f"Analyzed {len(self.plans)}/{total} channels; {filters} approved PEQ filters total."
        channel = channel or self.selected_channel.get()
        plan = self.plans.get(channel)
        if not plan:
            return f"{channel}: no correction plan has been generated."
        if not plan.filters:
            if plan.candidate_boosts:
                return (
                    f"{plan.channel}: {len(plan.candidate_boosts)} broad boost candidates require a test and remeasurement; none are approved for DSP entry."
                )
            return (
                f"{plan.channel}: {plan.status.upper()} — no automatic PEQ values "
                f"(RMS {plan.rms_error_db:.2f} dB, peak {plan.peak_error_db:.2f} dB)."
            )
        return (
            f"{plan.channel}: {len(plan.filters)} PEQ filters; "
            f"RMS {plan.rms_error_db:.2f} dB, peak {plan.peak_error_db:.2f} dB. "
            f"Values file: {self.values_paths.get(channel, '')}"
        )

    def on_channel_changed(self, _event: Any = None) -> None:
        self.render()

    def on_scope_changed(self, _event: Any = None) -> None:
        self.render()

    def checklist_text(self) -> str:
        required = required_calibration_labels(self.configs["system"])
        points = read_calibration_points(self.paths.output_dir / "calibration_points.tsv")
        calibration_ok = all(label in points for label in required)
        try:
            matches = matched_measurements(self.client.measurements(), self.configs["system"])
            measurements_ok = bool(matches) and all(matches.values())
        except Exception:
            measurements_ok = False
        channels = list(active_channels(self.configs["system"]))
        total = len(channels)
        analyzed = sum(channel in self.plans for channel in channels)
        reviewed = sum(self.review_complete.get(channel, False) for channel in channels)
        entered = sum(
            bool(
                channel in self.plans
                and (not self.plans[channel].filters or self.entry_complete.get(channel, False))
            )
            for channel in channels
        )
        remeasured = sum(self.remeasurement_complete.get(channel, False) for channel in channels)
        level_matched = sum(self.level_match_complete.get(channel, False) for channel in channels)
        summed = sum(self.summing_complete.get(channel, False) for channel in channels)
        aligned = sum(self.alignment_complete.get(channel, False) for channel in channels)
        system_verified = sum(self.system_verify_complete.get(channel, False) for channel in channels)
        listened = sum(self.listening_complete.get(channel, False) for channel in channels)
        items = [
            (self.client.is_available(), "REW connected"),
            (calibration_ok, "DSP coordinates calibrated"),
            (methodology_setup_complete(self.configs), "DSP/acoustic crossovers and targets confirmed"),
            (measurements_ok, "All active channel measurements found"),
            (analyzed == total, f"Analyzed {analyzed}/{total}"),
            (reviewed == total, f"Reports reviewed {reviewed}/{total}"),
            (entered == total, f"DSP entry completed/not required {entered}/{total}"),
            (remeasured == total, f"Remeasurements verified {remeasured}/{total}"),
            (level_matched == total, f"Level matched {level_matched}/{total}"),
            (summed == total, f"Summing/polarity checked {summed}/{total}"),
            (aligned == total, f"Alignment acknowledged {aligned}/{total}"),
            (system_verified == total, f"Post-alignment verified {system_verified}/{total}"),
            (listened == total, f"Listening/preset saved {listened}/{total}"),
        ]
        return "CHECKLIST\n" + "   ".join(
            f"{'✓' if done else '○'} {label}" for done, label in items
        )

    def render(self) -> None:
        self.progress.configure(text=f"Step {self.step + 1} of {len(self.steps)}")
        self.title.configure(text=self.steps[self.step])
        self.back.configure(state="normal" if self.step else "disabled")
        self.next.configure(text="Finish" if self.step == len(self.steps) - 1 else "Next")
        bodies = [
            """
This wizard keeps the tuning session in order and tells you exactly what to do next.

It will not change the DSP or play a sweep without a deliberate action. Keep amplifier volume low while setting levels.
            """,
            """
1. Connect the ECM8000 to the audio interface microphone input.
2. Enable 48 V phantom power for the microphone.
3. Connect the interface output to the vehicle audio input.
4. If using loopback timing, connect a spare output to a safe line input.
5. Place the microphone at the listening position and set the interface gain low.

Never connect a loopback output to an XLR input carrying phantom power.
            """,
            """
REW must remain open with its API server enabled on port 4735.

Click Refresh connection after REW has finished starting. If it is not connected, Start REW launches the installed copy with the API enabled.
            """,
            """
The DSP helper needs the screen positions of the first Fc field plus the button and delay field for each active channel.

Click Start calibration. For every prompt, point at the requested control and press Ctrl+Alt+C. Press Ctrl+Alt+Q after all points are recorded. Then click Import calibration.
            """,
            """
Before analysis, confirm the methodology inputs that cannot be inferred safely:

• fallback system target SPL (only used if no REW reference is available)
• smoothing fraction
• each channel's actual electrical DSP high-pass and low-pass crossover
• each channel's measured acoustic target high-pass and low-pass crossover
• crossover family and slope
• optional adjustment from REW's calculated target level

The PEQ range follows the electrical DSP passband, as requested. The acoustic target can differ because the driver and cabin also shape the roll-off. In Configure tuning, calculate REW references and then save the setup.
            """,
            """
In REW, select the audio interface input used by the ECM8000 and the output feeding the DSP. Load the ECM8000 calibration file if you have one. Save a backup DSP preset, reduce amplifier gains, and disconnect/mute unsafe sources while protective crossovers are being established.

Measure the parked-car noise floor first. Use 48 kHz, set a conservative sweep level at least about 25 dB above that noise where possible, enable clipping protection, and choose loopback or acoustic timing reference. Verify that neither REW nor the interface clips.

Use moving-microphone/RTA measurements for averaged magnitude EQ when desired. Use repeatable single-position timed sweeps for impulse, phase, polarity, and delay work; do not compare timing measurements made with a moving microphone.

Hardware selection and the physical gain knob are one-time manual steps. Automated REW configuration can be added after the exact interface inputs and outputs are identified.
            """,
            """
First capture a safe raw response for every driver with only the minimum protective HPF required. Choose crossovers from what the driver actually plays, not from a desired number. Then remeasure one channel at a time with the chosen DSP crossovers active and include its channel key in the REW name, for example CH1_FL_Mid-Hi.

Confirm that the measured acoustic slope follows its individual target through the crossover region. Keep the microphone and timing reference unchanged between comparable sweeps. Click Refresh measurements to update the checklist below.
            """,
            """
Choose **Selected channel** or **All channels**, then run the analysis. The channel selector remains available throughout the rest of the workflow.

The wizard uses the newest REW measurement whose name contains each channel key. Each channel receives its own output folder containing corrections.json, corrections.csv, session_report.md, ahk_actions.tsv, and values.txt without changing the DSP.
            """,
            """
Review the selected channel report or generate the combined all-channels report. You can switch channels here without losing any analysis. Each plain text file contains one value per row in repeating order:

Frequency
Q
Gain

Only recommended PEQ filters are included. An empty file means no PEQ change is required.
            """,
            """
Open DSP C III on the PEQ page and keep the calibrated window position and display scaling.

Choose selected or all channels, then click Enter values into DSP only after reviewing the applicable reports. In all-channel mode AutoHotkey confirms once, waits five seconds, and processes every channel with approved filters in sequence.
            """,
            """
After DSP entry, make and save a new REW sweep for each applicable channel. Keep the correct channel key in every name. A temporary boost is accepted only if a real remeasurement shows the expected change; remove boosts that do not respond.

Check the selected channel or all channels. Any channel needing more correction keeps its own new report and values; switch to it and return to review/DSP entry for another conservative pass.
            """,
            """
Match the selected channel or all channels to their individual target levels. Use heavy smoothing only to judge broad level—not to design PEQ—and use the weakest capable driver/band as the reference.

Prefer reducing stronger channels. If the whole system lacks output, raise the weakest band with safe amplifier gain or channel gain while preserving DSP headroom, then repeat the level match.
            """,
            """
Measure left/right pairs and adjacent crossover bands together for the selected channel or all channels. Confirm expected summation through each passband and crossover.

Test polarity when a pair loses output. Do not EQ a cancellation. A left/right pair, a sub/main pair, and the complete system are separate checks.
            """,
            """
Perform timed single-position measurements with final PEQ and crossovers enabled. Align left/right arrivals, then adjacent bands, then subwoofer-to-main transitions.

Use impulse onset for arrival time and phase through the actual crossover region for summing. Small delay changes can be more useful than chasing a perfect full-band phase trace; use an all-pass only after delay/polarity cannot solve a genuine crossover-phase problem.
            """,
            """
Remeasure affected pairs and the complete system after alignment. Compare the summed response with the overall house curve and confirm the image with center/left/right test tracks.

If you make meaningful final EQ or level changes, return to summing and phase verification: EQ changes phase. Broad final tonal corrections are acceptable; do not chase narrow position-dependent notches.
            """,
            """
Listen from the normal seating position using familiar tracks. Compare any plausible timing presets for image stability and bass localization, then make only small tonal or center-image adjustments.

Save the finished tune under a new DSP preset name and keep the original backup.
            """,
            """
The selected scope has completed this tuning pass.

To tune another channel, go back to Analyze a channel, select it, and repeat. If post-alignment EQ changes anything substantial, repeat summing and alignment before considering the preset final.
            """,
        ]
        self.set_body(bodies[self.step])
        self.checklist.configure(text=self.checklist_text())
        if self.step == 8:
            value_sections = []
            for channel in self.channels_in_scope():
                path = self.values_paths.get(channel)
                if not path or not path.exists():
                    value_sections.append(f"{channel}: not analyzed")
                    continue
                values = path.read_text(encoding="utf-8").strip()
                display_values = values if values else "(empty — no PEQ change recommended)"
                value_sections.append(f"{channel} — {path}:\n{display_values}")
            if value_sections:
                self.set_body(bodies[self.step] + "\n\n" + "\n\n".join(value_sections))

        if 7 <= self.step <= 15:
            self.channel_frame.pack(anchor="w", fill="x", pady=(0, 8), before=self.status)
        else:
            self.channel_frame.pack_forget()

        if self.step == 2:
            connected = self.client.is_available()
            self.action.configure(
                text="Refresh connection" if connected else "Start REW",
                state="normal",
            )
            self.status.configure(
                text="REW API is connected." if connected else "REW API is not connected."
            )
        elif self.step == 3:
            self.action.configure(text="Start calibration", state="normal")
            self.status.configure(text=self.calibration_status())
        elif self.step == 4:
            self.action.configure(text="Configure tuning", state="normal")
            self.status.configure(
                text=(
                    "Tuning setup saved and ready."
                    if methodology_setup_complete(self.configs)
                    else "Setup incomplete — analysis is locked."
                )
            )
        elif self.step == 6:
            self.action.configure(text="Refresh measurements", state="normal")
            self.status.configure(text=self.measurement_status())
        elif self.step == 7:
            all_scope = self.scope.get() == "All channels"
            self.action.configure(
                text="Analyze all channels" if all_scope else "Analyze selected channel",
                state="normal",
            )
            self.status.configure(text=self.plan_status() if self.plans else "Analysis is dry-run only and will not change the DSP.")
        elif self.step == 8:
            all_scope = self.scope.get() == "All channels"
            available = all(channel in self.plans for channel in self.channels_in_scope())
            self.action.configure(
                text="Generate all-channels report" if all_scope else "Open selected report",
                state="normal" if available else "disabled",
            )
            self.status.configure(text=self.plan_status())
        elif self.step == 9:
            scope_channels = self.channels_in_scope()
            planned = [channel for channel in scope_channels if channel in self.plans]
            needs_entry = [
                channel for channel in planned
                if self.plans[channel].filters and not self.entry_complete.get(channel, False)
            ]
            all_scope = self.scope.get() == "All channels"
            self.action.configure(
                text="Enter all channel values into DSP" if all_scope else "Enter selected values into DSP",
                state="normal" if needs_entry and len(planned) == len(scope_channels) else "disabled",
            )
            if self.entry_process and self.entry_process.poll() is None:
                self.status.configure(text="AutoHotkey is running. Complete its confirmation dialogs.")
            elif planned and all(
                not self.plans[channel].filters or self.entry_complete.get(channel, False)
                for channel in planned
            ):
                self.status.configure(text=f"DSP value entry is complete or not required for {len(planned)} channel(s).")
            else:
                self.status.configure(text=f"{len(needs_entry)} channel(s) in this scope still need DSP entry.")
        elif self.step == 10:
            all_scope = self.scope.get() == "All channels"
            available = all(channel in self.plans for channel in self.channels_in_scope())
            self.action.configure(
                text="Check all remeasurements" if all_scope else "Check selected remeasurement",
                state="normal" if available else "disabled",
            )
            verified = sum(self.remeasurement_complete.get(ch, False) for ch in self.channels_in_scope())
            self.status.configure(text=f"Verified {verified}/{len(self.channels_in_scope())} remeasurements in this scope.")
        elif self.step == 11:
            self.action.configure(text="Open walkthrough", state="normal")
            acknowledged = sum(self.level_match_complete.get(ch, False) for ch in self.channels_in_scope())
            self.status.configure(
                text=f"Level matching acknowledged for {acknowledged}/{len(self.channels_in_scope())} channel(s) in this scope."
            )
        elif self.step == 12:
            self.action.configure(text="Open walkthrough", state="normal")
            acknowledged = sum(self.summing_complete.get(ch, False) for ch in self.channels_in_scope())
            self.status.configure(
                text=f"Summing/polarity checks acknowledged for {acknowledged}/{len(self.channels_in_scope())} channel(s) in this scope."
            )
        elif self.step == 13:
            self.action.configure(text="Open walkthrough", state="normal")
            acknowledged = sum(self.alignment_complete.get(ch, False) for ch in self.channels_in_scope())
            self.status.configure(
                text=f"Time/phase alignment acknowledged for {acknowledged}/{len(self.channels_in_scope())} channel(s) in this scope."
            )
        elif self.step == 14:
            self.action.configure(text="Open walkthrough", state="normal")
            acknowledged = sum(self.system_verify_complete.get(ch, False) for ch in self.channels_in_scope())
            self.status.configure(
                text=f"Post-alignment verification acknowledged for {acknowledged}/{len(self.channels_in_scope())} channel(s) in this scope."
            )
        elif self.step == 15:
            self.action.configure(text="Open walkthrough", state="normal")
            acknowledged = sum(self.listening_complete.get(ch, False) for ch in self.channels_in_scope())
            self.status.configure(
                text=f"Final listening/preset save acknowledged for {acknowledged}/{len(self.channels_in_scope())} channel(s) in this scope."
            )
        elif self.step == 16:
            self.action.configure(text="", state="disabled")
            completed = sum(self.listening_complete.values())
            self.status.configure(text=f"Completed full workflow for {completed}/{len(self.listening_complete)} channels.")
        else:
            self.action.configure(text="", state="disabled")
            self.status.configure(text="")

    def open_tuning_setup(self) -> None:
        from tkinter import messagebox

        window = self.tk.Toplevel(self.root)
        window.title("Methodology tuning setup")
        window.geometry("1420x650")
        window.transient(self.root)
        frame = self.ttk.Frame(window, padding=14)
        frame.pack(fill="both", expand=True)
        tuning = self.configs.get("tuning", {})
        target_var = self.tk.StringVar(value=str(tuning.get("system_target_level_db", 75.0)))
        smoothing_var = self.tk.StringVar(value=str(tuning.get("smoothing_fraction", 6)))
        self.ttk.Label(frame, text="Fallback target level if no REW reference is available (dB SPL):").grid(row=0, column=0, columnspan=2, sticky="w")
        self.ttk.Entry(frame, textvariable=target_var, width=9).grid(row=0, column=2, sticky="w")
        self.ttk.Label(frame, text="Smoothing: 1/").grid(row=0, column=3, sticky="e")
        self.ttk.Combobox(frame, textvariable=smoothing_var, values=(3, 6, 12), state="readonly", width=5).grid(row=0, column=4, sticky="w")
        self.ttk.Label(
            frame,
            text="DSP HPF/LPF are the actual electrical settings and also define the PEQ entry range. Target HPF/LPF are the measured acoustic crossover goals; they may differ because the driver and cabin add roll-off. Enter 0 only for an intentionally bypassed side. Calculate REW references uses the target crossover columns. Leave Adjustment at 0 unless intentional.",
            wraplength=1360,
        ).grid(row=1, column=0, columnspan=10, sticky="w", pady=(8, 12))
        headers = (
            "Channel", "DSP HPF Hz", "DSP LPF Hz", "Target HPF Hz", "Target LPF Hz", "Type", "dB/oct",
            "REW reference dB", "Adjustment dB", "Verified boost Fc Hz",
        )
        for column, header in enumerate(headers):
            self.ttk.Label(frame, text=header, font=("Segoe UI Semibold", 9)).grid(row=2, column=column, padx=4, sticky="w")
        variables: dict[str, dict[str, Any]] = {}
        for row, (channel, system_item) in enumerate(active_channels(self.configs["system"]).items(), start=3):
            saved = tuning.get("channels", {}).get(channel, {})
            values = {
                "highpass_hz": self.tk.StringVar(value=str(saved.get("highpass_hz", 0.0))),
                "lowpass_hz": self.tk.StringVar(value=str(saved.get("lowpass_hz", 0.0))),
                "target_highpass_hz": self.tk.StringVar(
                    value=str(saved.get("target_highpass_hz", saved.get("highpass_hz", 0.0)))
                ),
                "target_lowpass_hz": self.tk.StringVar(
                    value=str(saved.get("target_lowpass_hz", saved.get("lowpass_hz", 0.0)))
                ),
                "filter_type": self.tk.StringVar(value=str(saved.get("filter_type", "Linkwitz-Riley"))),
                "slope_db_oct": self.tk.StringVar(value=str(saved.get("slope_db_oct", 24))),
                "rew_target_level_db": self.tk.StringVar(
                    value=(
                        "" if saved.get("rew_target_level_db") in (None, "")
                        else f"{float(saved['rew_target_level_db']):.2f}"
                    )
                ),
                "target_adjustment_db": self.tk.StringVar(
                    value=str(saved.get("target_adjustment_db", saved.get("target_offset_db", 0.0)))
                ),
                "verified_boost_centers_hz": self.tk.StringVar(
                    value=", ".join(str(value) for value in saved.get("verified_boost_centers_hz", []))
                ),
            }
            variables[channel] = values
            self.ttk.Label(frame, text=f"{channel} {system_item.get('label', '')}").grid(row=row, column=0, padx=4, sticky="w")
            self.ttk.Entry(frame, textvariable=values["highpass_hz"], width=9).grid(row=row, column=1, padx=4)
            self.ttk.Entry(frame, textvariable=values["lowpass_hz"], width=9).grid(row=row, column=2, padx=4)
            self.ttk.Entry(frame, textvariable=values["target_highpass_hz"], width=11).grid(row=row, column=3, padx=4)
            self.ttk.Entry(frame, textvariable=values["target_lowpass_hz"], width=11).grid(row=row, column=4, padx=4)
            self.ttk.Combobox(frame, textvariable=values["filter_type"], values=("Linkwitz-Riley", "Butterworth"), state="readonly", width=15).grid(row=row, column=5, padx=4)
            self.ttk.Combobox(frame, textvariable=values["slope_db_oct"], values=(12, 24, 36, 48), state="readonly", width=7).grid(row=row, column=6, padx=4)
            self.ttk.Entry(frame, textvariable=values["rew_target_level_db"], width=14, state="readonly").grid(row=row, column=7, padx=4)
            self.ttk.Entry(frame, textvariable=values["target_adjustment_db"], width=12).grid(row=row, column=8, padx=4)
            self.ttk.Entry(frame, textvariable=values["verified_boost_centers_hz"], width=18).grid(row=row, column=9, padx=4)

        reference_status = self.ttk.Label(
            frame,
            text="REW references have not been calculated in this window.",
            wraplength=1180,
        )
        reference_status.grid(row=13, column=0, columnspan=10, sticky="w", pady=(8, 0))

        def calculate_rew_references() -> None:
            try:
                if not self.client.is_available():
                    raise ValueError("REW API is not connected.")
                summaries = self.client.measurements()
                house_curve_path = (self.paths.root / str(tuning.get("house_curve", "config/target_curve.txt"))).resolve()
                if not house_curve_path.exists():
                    raise ValueError(f"House curve file was not found: {house_curve_path}")
                self.client.set_house_curve(str(house_curve_path))
                calculated = 0
                for channel, fields in variables.items():
                    channel_config = self.configs["system"].get("channels", {}).get(channel, {})
                    summary = latest_measurement_for_channel(
                        summaries, channel, str(channel_config.get("label", ""))
                    )
                    if summary is None:
                        raise ValueError(f"{channel}: no matching REW measurement was found.")
                    highpass_hz = float(fields["target_highpass_hz"].get())
                    lowpass_hz = float(fields["target_lowpass_hz"].get())
                    if highpass_hz < 0 or lowpass_hz < 0:
                        raise ValueError(f"{channel}: target crossover frequencies cannot be negative.")
                    if highpass_hz > 0 and lowpass_hz > 0 and lowpass_hz <= highpass_hz:
                        raise ValueError(f"{channel}: target LPF must be above target HPF.")
                    reference_status.configure(text=f"Calculating REW target level for {channel}…")
                    window.update_idletasks()
                    level = self.client.calculate_target_level(
                        self.client.measurement_id(summary),
                        highpass_hz,
                        lowpass_hz,
                        fields["filter_type"].get(),
                        int(fields["slope_db_oct"].get()),
                    )
                    fields["rew_target_level_db"].set(f"{level:.2f}")
                    calculated += 1
                reference_status.configure(
                    text=f"✓ REW calculated target references for all {calculated} active channels. Review them, leave Adjustment at 0 unless intentional, then save."
                )
            except Exception as exc:
                reference_status.configure(text=f"REW reference calculation stopped: {exc}")
                messagebox.showerror("REW target references", str(exc), parent=window)

        def save() -> None:
            try:
                result = {
                    "setup_complete": True,
                    "house_curve": "config/target_curve.txt",
                    "system_target_level_db": float(target_var.get()),
                    "smoothing_fraction": int(smoothing_var.get()),
                    "channels": {},
                }
                for channel, fields in variables.items():
                    verified_text = fields["verified_boost_centers_hz"].get().strip()
                    verified_centers = (
                        [float(value.strip()) for value in verified_text.split(",") if value.strip()]
                        if verified_text
                        else []
                    )
                    highpass_hz = float(fields["highpass_hz"].get())
                    lowpass_hz = float(fields["lowpass_hz"].get())
                    target_highpass_hz = float(fields["target_highpass_hz"].get())
                    target_lowpass_hz = float(fields["target_lowpass_hz"].get())
                    item = {
                        "highpass_hz": highpass_hz,
                        "lowpass_hz": lowpass_hz,
                        "target_highpass_hz": target_highpass_hz,
                        "target_lowpass_hz": target_lowpass_hz,
                        "filter_type": fields["filter_type"].get(),
                        "slope_db_oct": int(fields["slope_db_oct"].get()),
                        "eq_min_hz": highpass_hz if highpass_hz > 0 else 20.0,
                        "eq_max_hz": lowpass_hz if lowpass_hz > 0 else 20000.0,
                        "rew_target_level_db": (
                            float(fields["rew_target_level_db"].get())
                            if fields["rew_target_level_db"].get().strip()
                            else None
                        ),
                        "target_adjustment_db": float(fields["target_adjustment_db"].get()),
                        "verified_boost_centers_hz": verified_centers,
                    }
                    if item["highpass_hz"] < 0 or item["lowpass_hz"] < 0:
                        raise ValueError(f"{channel}: DSP crossover frequencies cannot be negative.")
                    if item["eq_max_hz"] <= item["eq_min_hz"]:
                        raise ValueError(f"{channel}: DSP LPF must be above DSP HPF when both are active.")
                    if target_highpass_hz < 0 or target_lowpass_hz < 0:
                        raise ValueError(f"{channel}: target crossover frequencies cannot be negative.")
                    if (
                        target_highpass_hz > 0
                        and target_lowpass_hz > 0
                        and target_lowpass_hz <= target_highpass_hz
                    ):
                        raise ValueError(f"{channel}: target LPF must be above target HPF.")
                    result["channels"][channel] = item
                write_json_yaml(self.paths.config_dir / "tuning_profile.yaml", result)
                self.configs = load_all(self.paths)
                self.plans.clear()
                self.values_paths.clear()
                self.report_paths.clear()
                for channel in self.entry_complete:
                    self.entry_complete[channel] = False
                    self.review_complete[channel] = False
                    self.remeasurement_complete[channel] = False
                    self.level_match_complete[channel] = False
                    self.summing_complete[channel] = False
                    self.alignment_complete[channel] = False
                    self.system_verify_complete[channel] = False
                    self.listening_complete[channel] = False
                window.destroy()
                self.render()
            except ValueError as exc:
                messagebox.showerror("Tuning setup", str(exc), parent=window)

        self.ttk.Button(frame, text="Calculate REW references", command=calculate_rew_references).grid(row=12, column=0, columnspan=2, sticky="w", pady=(18, 0))
        self.ttk.Button(frame, text="Save and confirm setup", command=save).grid(row=12, column=2, columnspan=2, sticky="w", pady=(18, 0))
        self.ttk.Button(frame, text="Cancel", command=window.destroy).grid(row=12, column=4, sticky="w", pady=(18, 0))

    def analyze_scope(self, channels: list[str]) -> str:
        summaries: list[str] = []
        for index, channel in enumerate(channels, start=1):
            self.status.configure(text=f"Analyzing {channel} ({index}/{len(channels)})…")
            self.root.update_idletasks()
            plan, values_path, report_path = analyze_channel(
                self.paths, self.configs, self.client, channel
            )
            self.plans[channel] = plan
            self.values_paths[channel] = values_path
            self.report_paths[channel] = report_path
            self.entry_complete[channel] = not bool(plan.filters)
            self.review_complete[channel] = False
            self.remeasurement_complete[channel] = False
            self.level_match_complete[channel] = False
            self.summing_complete[channel] = False
            self.alignment_complete[channel] = False
            self.system_verify_complete[channel] = False
            self.listening_complete[channel] = False
            summaries.append(f"{channel}: {len(plan.filters)} filter(s)")
        return f"Analyzed {len(channels)} channel(s). " + "; ".join(summaries)

    def open_scope_report(self, channels: list[str]) -> Path:
        missing = [channel for channel in channels if channel not in self.plans]
        if missing:
            raise ValueError(f"Analyze these channels first: {', '.join(missing)}")
        if self.scope.get() == "All channels":
            ordered = {channel: self.plans[channel] for channel in channels}
            path = write_all_channels_report(self.paths.output_dir, ordered)
        else:
            path = self.report_paths[channels[0]]
        for channel in channels:
            self.review_complete[channel] = True
        subprocess.Popen(["notepad.exe", str(path)])
        return path

    def start_dsp_entry(self, channels: list[str]) -> None:
        from tkinter import messagebox

        ahk = find_ahk(self.configs["dsp_ui"])
        if not ahk:
            raise ValueError("AutoHotkey v2 was not found.")
        profile = self.configs["dsp_ui"]
        peq = profile.get("peq_grid", {})
        if any(key not in peq for key in ("first_x", "fc_y")):
            raise ValueError("First Frequency coordinates are incomplete. Recalibrate first.")
        eligible: list[str] = []
        manifest_lines: list[str] = []
        for channel in channels:
            plan = self.plans.get(channel)
            if not plan:
                raise ValueError(f"Analyze {channel} first.")
            if not plan.filters:
                self.entry_complete[channel] = True
                continue
            if self.entry_complete.get(channel, False):
                continue
            if not self.review_complete.get(channel, False):
                raise ValueError(f"Review the {channel} report before DSP entry.")
            channel_profile = profile.get("channels", {}).get(channel, {})
            if any(key not in channel_profile for key in ("button_x", "button_y")):
                raise ValueError(f"{channel}: DSP channel coordinates are incomplete. Recalibrate first.")
            values_path = self.values_paths.get(channel)
            if not values_path or not values_path.exists():
                raise ValueError(f"{channel}: values.txt was not found. Analyze the channel again.")
            eligible.append(channel)
            manifest_lines.append(
                "\t".join(
                    (
                        channel,
                        str(values_path),
                        str(channel_profile["button_x"]),
                        str(channel_profile["button_y"]),
                        str(peq["first_x"]),
                        str(peq["fc_y"]),
                    )
                )
            )
        if not eligible:
            messagebox.showinfo("DSP entry", "No channels in this scope need PEQ entry.")
            self.render()
            return

        if len(channels) > 1:
            manifest_path = self.paths.output_dir / "dsp_entry_manifest.tsv"
            manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")
            command = [
                ahk,
                str(self.paths.tools_dir / "dsp_values_entry.ahk"),
                "--manifest",
                str(manifest_path),
            ]
        else:
            channel = eligible[0]
            channel_profile = profile["channels"][channel]
            command = [
                ahk,
                str(self.paths.tools_dir / "dsp_values_entry.ahk"),
                str(self.values_paths[channel]),
                channel,
                str(channel_profile["button_x"]),
                str(channel_profile["button_y"]),
                str(peq["first_x"]),
                str(peq["fc_y"]),
            ]
        self.entry_process_channels = eligible
        self.entry_process = subprocess.Popen(command, cwd=str(self.paths.root))
        self.action.configure(state="disabled")
        self.status.configure(
            text=f"AutoHotkey is entering {len(eligible)} channel(s). Complete its confirmation dialogs."
        )
        self.root.after(500, self.poll_entry_process)

    def check_remeasurements(self, channels: list[str]) -> str:
        results: list[str] = []
        summaries = self.client.measurements()
        for channel in channels:
            plan = self.plans.get(channel)
            if not plan:
                raise ValueError(f"Analyze {channel} first.")
            label = str(self.configs["system"]["channels"].get(channel, {}).get("label", ""))
            newest = latest_measurement_for_channel(summaries, channel, label)
            if newest is None:
                results.append(f"{channel}: no measurement")
                continue
            if self.client.measurement_id(newest) == plan.measurement_id:
                results.append(f"{channel}: waiting for a newer sweep")
                continue
            new_plan, values_path, report_path = analyze_channel(
                self.paths, self.configs, self.client, channel
            )
            self.plans[channel] = new_plan
            self.values_paths[channel] = values_path
            self.report_paths[channel] = report_path
            self.review_complete[channel] = False
            self.entry_complete[channel] = not bool(new_plan.filters)
            self.remeasurement_complete[channel] = not bool(new_plan.filters)
            self.level_match_complete[channel] = False
            self.summing_complete[channel] = False
            self.alignment_complete[channel] = False
            self.system_verify_complete[channel] = False
            self.listening_complete[channel] = False
            if new_plan.filters:
                results.append(f"{channel}: {len(new_plan.filters)} new filter(s), review again")
            else:
                results.append(f"{channel}: verified")
        return "; ".join(results)

    def run_action(self) -> None:
        from tkinter import messagebox

        if self.step == 2:
            if not self.client.is_available():
                rew = Path("C:/Program Files/REW/roomeqwizard.exe")
                if rew.exists():
                    subprocess.Popen([str(rew), "-api"])
                    self.status.configure(text="REW started. Wait for it to open, then refresh again.")
                    return
            self.status.configure(text=self.rew_status())
        elif self.step == 3:
            required = required_calibration_labels(self.configs["system"])
            points = read_calibration_points(self.paths.output_dir / "calibration_points.tsv")
            if all(label in points for label in required):
                try:
                    count = apply_calibration(self.paths)
                    self.configs = load_all(self.paths)
                    self.status.configure(text=f"Imported {count} calibration points into the DSP profile.")
                except ValueError as exc:
                    messagebox.showerror("Calibration", str(exc))
                self.action.configure(text="Start calibration")
                return
            if str(self.action.cget("text")) == "Import calibration":
                complete = sum(label in points for label in required)
                self.status.configure(
                    text=f"Calibration is not complete yet: {complete}/{len(required)} points recorded."
                )
                return
            ahk = find_ahk(self.configs["dsp_ui"])
            if not ahk:
                messagebox.showerror("Calibration", "AutoHotkey v2 was not found.")
                return
            subprocess.Popen([ahk, str(self.paths.tools_dir / "calibrate_ui.ahk")])
            self.status.configure(text="Calibration is running. Complete every prompt, then click this button again to import.")
            self.action.configure(text="Import calibration")
        elif self.step == 4:
            self.open_tuning_setup()
        elif self.step == 6:
            try:
                self.status.configure(text=self.measurement_status())
            except Exception as exc:
                messagebox.showerror("REW measurements", str(exc))
        elif self.step == 7:
            try:
                result = self.analyze_scope(self.channels_in_scope())
                self.render()
                self.status.configure(text=result)
            except Exception as exc:
                messagebox.showerror("Channel analysis", str(exc))
                self.status.configure(text="Analysis did not complete.")
        elif self.step == 8:
            try:
                path = self.open_scope_report(self.channels_in_scope())
                self.render()
                self.status.configure(text=f"Opened report: {path}")
            except Exception as exc:
                messagebox.showerror("Session report", str(exc))
        elif self.step == 9:
            try:
                self.start_dsp_entry(self.channels_in_scope())
            except Exception as exc:
                messagebox.showerror("DSP entry", str(exc))
        elif self.step == 10:
            try:
                result = self.check_remeasurements(self.channels_in_scope())
                self.render()
                self.status.configure(text=result)
            except Exception as exc:
                messagebox.showerror("Remeasurement", str(exc))
        elif 11 <= self.step <= 15:
            walkthrough = self.paths.root / "TUNING_WALKTHROUGH.md"
            if walkthrough.exists():
                subprocess.Popen(["notepad.exe", str(walkthrough)])

    def poll_entry_process(self) -> None:
        if not self.entry_process:
            return
        result = self.entry_process.poll()
        if result is None:
            self.root.after(500, self.poll_entry_process)
            return
        if result == 0:
            for channel in self.entry_process_channels:
                self.entry_complete[channel] = True
        self.entry_process = None
        completed_channels = list(self.entry_process_channels)
        self.entry_process_channels = []
        if self.step == 9:
            self.render()
            if result != 0:
                self.status.configure(text=f"DSP entry stopped with exit code {result}. No completion was recorded.")
            else:
                self.status.configure(
                    text=f"DSP entry completed for: {', '.join(completed_channels)}."
                )

    def go_back(self) -> None:
        if self.step:
            self.step -= 1
            self.render()

    def go_next(self) -> None:
        from tkinter import messagebox

        if self.step == 4 and not methodology_setup_complete(self.configs):
            messagebox.showinfo(
                "Tuning setup",
                "Configure and save DSP and acoustic target crossovers for every active channel before continuing.",
            )
            return
        channels = self.channels_in_scope()
        if self.step == 7 and any(channel not in self.plans for channel in channels):
            messagebox.showinfo("Analyze channels", "Analyze every channel in the current scope before continuing.")
            return
        if self.step == 8:
            if any(not self.review_complete.get(channel, False) for channel in channels):
                messagebox.showinfo(
                    "Review reports",
                    "Open the selected report or generate the all-channels report before continuing.",
                )
                return
        if self.step == 9 and any(
            channel not in self.plans
            or (self.plans[channel].filters and not self.entry_complete.get(channel, False))
            for channel in channels
        ):
            messagebox.showinfo("DSP entry", "Complete DSP value entry for every channel in the current scope.")
            return
        if self.step == 10 and any(
            not self.remeasurement_complete.get(channel, False) for channel in channels
        ):
            messagebox.showinfo(
                "Remeasurements",
                "Verify a newer post-EQ measurement for every channel in the current scope before continuing.",
            )
            return
        manual_stages = {
            11: (
                self.level_match_complete,
                "Level matching",
                "Have you matched each channel in this scope to its individual target, using the weakest capable band as the reference and preserving headroom?",
            ),
            12: (
                self.summing_complete,
                "Summing and polarity",
                "Have you measured the applicable left/right and adjacent crossover pairs, confirmed summation, and corrected any reviewed polarity problem without EQing a cancellation?",
            ),
            13: (
                self.alignment_complete,
                "Time and phase alignment",
                "With final PEQ enabled, have you completed timed single-position impulse/phase alignment and remeasured every affected crossover pair?",
            ),
            14: (
                self.system_verify_complete,
                "Post-alignment verification",
                "Have you remeasured the affected pairs and complete system, compared the result with the house curve, and repeated summing/alignment after any meaningful final EQ change?",
            ),
            15: (
                self.listening_complete,
                "Final listening",
                "Have you completed the listening/image/bass-localization checks and saved the finished tune under a new DSP preset name?",
            ),
        }
        if self.step in manual_stages:
            completion, title, question = manual_stages[self.step]
            if any(not completion.get(channel, False) for channel in channels):
                scope_name = (
                    "all active channels"
                    if self.scope.get() == "All channels"
                    else channels[0]
                )
                confirmed = messagebox.askyesno(
                    title,
                    f"Scope: {scope_name}\n\n{question}",
                )
                if not confirmed:
                    return
                for channel in channels:
                    completion[channel] = True
        if self.step == len(self.steps) - 1:
            self.root.destroy()
        else:
            self.step += 1
            self.render()

    def run(self) -> None:
        self.root.mainloop()


def run_wizard(paths: Paths, rew_url: str, timeout: float) -> None:
    TuningWizard(paths, rew_url, timeout).run()
