from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .tuning import CorrectionPlan


def write_all_channels_report(output_dir: Path, plans: dict[str, CorrectionPlan]) -> Path:
    """Write one review document without replacing the per-channel reports."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "all_channels_session_report.md"
    lines = [
        "# REW Tuning Session — All Channels",
        "",
        f"Generated: {datetime.now().isoformat(timespec='seconds')}",
        "",
        "## Summary",
        "",
        "| Channel | Measurement | Status | Filters | Boost tests | RMS dB | Peak dB |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for channel, plan in plans.items():
        lines.append(
            f"| {channel} | {plan.measurement_name or plan.measurement_id or 'unknown'} | "
            f"{plan.status} | {len(plan.filters)} | {len(plan.candidate_boosts)} | "
            f"{plan.rms_error_db:.2f} | {plan.peak_error_db:.2f} |"
        )
    for channel, plan in plans.items():
        lines.extend(
            [
                "",
                f"## {channel}",
                "",
                f"Measurement: {plan.measurement_name or plan.measurement_id or 'unknown'}  ",
                f"Status: {plan.status}  ",
                f"Individual report: `{channel}/session_report.md`",
                "",
                "### PEQ Filters",
                "",
                "| # | Fc Hz | Q | Gain dB | Reason |",
                "|---:|---:|---:|---:|---|",
            ]
        )
        if plan.filters:
            for item in plan.filters:
                lines.append(
                    f"| {item.number} | {item.frequency_hz:.1f} | {item.q:.2f} | "
                    f"{item.gain_db:.2f} | {item.reason} |"
                )
        else:
            lines.append("|  |  |  |  | No PEQ changes recommended. |")
        if plan.candidate_boosts:
            lines.extend(["", "### Boost candidates — test before use", ""])
            for item in plan.candidate_boosts:
                lines.append(
                    f"- {item.frequency_hz:.1f} Hz, Q {item.q:.2f}, "
                    f"{item.gain_db:.2f} dB"
                )
        if plan.warnings:
            lines.extend(["", "### Warnings", ""])
            lines.extend(f"- {warning}" for warning in plan.warnings)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_session_report(output_dir: Path, plan: CorrectionPlan, action_file: Path | None = None) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "session_report.md"
    lines = [
        "# REW Tuning Session",
        "",
        f"Generated: {datetime.now().isoformat(timespec='seconds')}",
        f"Measurement: {plan.measurement_name or plan.measurement_id or 'unknown'}",
        f"Channel: {plan.channel}",
        f"Status: {plan.status}",
        f"RMS error: {plan.rms_error_db:.2f} dB",
        f"Peak error: {plan.peak_error_db:.2f} dB",
        "",
        "## Analysis Setup",
        "",
    ]
    if plan.analysis_details:
        lines.extend(f"- {key.replace('_', ' ').title()}: {value}" for key, value in plan.analysis_details.items())
    else:
        lines.append("- Legacy analysis profile")
    lines.extend([
        "",
        "## PEQ Filters",
        "",
        "| # | Fc Hz | Q | Gain dB | Reason |",
        "|---:|---:|---:|---:|---|",
    ])
    if plan.filters:
        for item in plan.filters:
            lines.append(
                f"| {item.number} | {item.frequency_hz:.1f} | {item.q:.2f} | {item.gain_db:.2f} | {item.reason} |"
            )
    else:
        lines.append("|  |  |  |  | No PEQ changes recommended. |")

    if plan.candidate_boosts:
        lines.extend([
            "",
            "## Boost Candidates — Do Not Auto-Apply",
            "",
            "| Fc Hz | Q | Gain dB | Required action |",
            "|---:|---:|---:|---|",
        ])
        for item in plan.candidate_boosts:
            lines.append(
                f"| {item.frequency_hz:.1f} | {item.q:.2f} | {item.gain_db:.2f} | Test the dip with a temporary filter and remeasure; enable only if it responds. |"
            )

    lines.extend(["", "## Delay Settings", ""])
    if plan.delays:
        for item in plan.delays:
            lines.append(f"- {item.channel}: {item.delay_ms:.2f} ms ({item.reason})")
    else:
        lines.append("- No delay changes were generated for this single-measurement run.")

    if plan.warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in plan.warnings)

    if action_file:
        lines.extend(["", "## AutoHotkey", "", f"Action file: `{action_file}`"])

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
