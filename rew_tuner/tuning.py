from __future__ import annotations

import csv
import json
import math
import statistics
from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .response import FrequencyResponse
from .target import TargetCurve


@dataclass(frozen=True)
class PEQFilter:
    channel: str
    number: int
    frequency_hz: float
    q: float
    gain_db: float
    reason: str


@dataclass(frozen=True)
class DelaySetting:
    channel: str
    delay_ms: float
    reason: str


@dataclass(frozen=True)
class CorrectionPlan:
    measurement_name: str
    measurement_id: str
    channel: str
    status: str
    rms_error_db: float
    peak_error_db: float
    filters: list[PEQFilter]
    delays: list[DelaySetting]
    warnings: list[str]
    candidate_boosts: list[PEQFilter] = field(default_factory=list)
    analysis_details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "measurement_name": self.measurement_name,
            "measurement_id": self.measurement_id,
            "channel": self.channel,
            "status": self.status,
            "rms_error_db": self.rms_error_db,
            "peak_error_db": self.peak_error_db,
            "filters": [asdict(item) for item in self.filters],
            "delays": [asdict(item) for item in self.delays],
            "warnings": self.warnings,
            "candidate_boosts": [asdict(item) for item in self.candidate_boosts],
            "analysis_details": self.analysis_details,
        }


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _rms(values: list[float]) -> float:
    if not values:
        return 0.0
    return math.sqrt(sum(value * value for value in values) / len(values))


def _segments(indices: list[int]) -> list[list[int]]:
    if not indices:
        return []
    groups = [[indices[0]]]
    for index in indices[1:]:
        if index == groups[-1][-1] + 1:
            groups[-1].append(index)
        else:
            groups.append([index])
    return groups


def fractional_octave_smooth(
    response: FrequencyResponse, fraction: int = 6, points_per_octave: int = 24
) -> FrequencyResponse:
    """Average SPL on a logarithmic grid so every octave has equal weight."""
    pairs = sorted(
        (f, m)
        for f, m in zip(response.frequencies, response.magnitudes_db)
        if f > 0 and math.isfinite(f) and math.isfinite(m)
    )
    if not pairs:
        return FrequencyResponse([], [], response.source_name, response.measurement_id, response.system_delay_ms)
    frequencies = [item[0] for item in pairs]
    magnitudes = [item[1] for item in pairs]
    prefix = [0.0]
    for magnitude in magnitudes:
        prefix.append(prefix[-1] + magnitude)
    start = math.log2(frequencies[0])
    end = math.log2(frequencies[-1])
    half_window = 1.0 / (2.0 * max(1, fraction))
    output_f: list[float] = []
    output_m: list[float] = []
    index = 0
    while start + index / points_per_octave <= end + 1e-9:
        center = 2 ** (start + index / points_per_octave)
        low = center / (2 ** half_window)
        high = center * (2 ** half_window)
        left = bisect_left(frequencies, low)
        right = bisect_right(frequencies, high)
        if right > left:
            output_f.append(center)
            output_m.append((prefix[right] - prefix[left]) / (right - left))
        index += 1
    return FrequencyResponse(
        output_f,
        output_m,
        response.source_name,
        response.measurement_id,
        response.system_delay_ms,
    )


def _crossover_attenuation_db(
    frequency_hz: float,
    cutoff_hz: float,
    slope_db_oct: int,
    filter_type: str,
    highpass: bool,
) -> float:
    if cutoff_hz <= 0 or frequency_hz <= 0:
        return 0.0
    order = max(1, round(slope_db_oct / 6))
    ratio = cutoff_hz / frequency_hz if highpass else frequency_hz / cutoff_hz
    if "linkwitz" in filter_type.lower():
        butterworth_order = max(1, order // 2)
        amplitude = 1.0 / (1.0 + ratio ** (2 * butterworth_order))
    else:
        amplitude = 1.0 / math.sqrt(1.0 + ratio ** (2 * order))
    return 20.0 * math.log10(max(amplitude, 1e-12))


def channel_target_db(target: TargetCurve, frequency_hz: float, profile: dict[str, Any]) -> float:
    level = float(profile.get("target_level_db", 0.0))
    filter_type = str(profile.get("filter_type", "Linkwitz-Riley"))
    slope = int(profile.get("slope_db_oct", 24))
    # The target is an acoustic goal. The electrical crossover entered in the
    # DSP can be different because the driver and cabin contribute their own
    # roll-off. Older profiles fall back to the DSP values.
    target_highpass = float(
        profile.get("target_highpass_hz", profile.get("highpass_hz", 0.0))
    )
    target_lowpass = float(
        profile.get("target_lowpass_hz", profile.get("lowpass_hz", 0.0))
    )
    return (
        level
        + target.at(frequency_hz)
        + _crossover_attenuation_db(
            frequency_hz, target_highpass, slope, filter_type, True
        )
        + _crossover_attenuation_db(
            frequency_hz, target_lowpass, slope, filter_type, False
        )
    )


def validate_channel_profile(profile: dict[str, Any]) -> None:
    eq_min = float(profile.get("eq_min_hz", 0.0))
    eq_max = float(profile.get("eq_max_hz", 0.0))
    if eq_min <= 0 or eq_max <= eq_min:
        raise ValueError("EQ minimum/maximum frequencies must be configured for this channel.")
    if "target_level_db" not in profile:
        raise ValueError("Target level must be configured for this channel.")
    target_highpass = float(
        profile.get("target_highpass_hz", profile.get("highpass_hz", 0.0))
    )
    target_lowpass = float(
        profile.get("target_lowpass_hz", profile.get("lowpass_hz", 0.0))
    )
    if target_highpass < 0 or target_lowpass < 0:
        raise ValueError("Acoustic target crossover frequencies cannot be negative.")
    if target_highpass > 0 and target_lowpass > 0 and target_lowpass <= target_highpass:
        raise ValueError("Acoustic target LPF must be above its HPF.")


def recommend_corrections(
    response: FrequencyResponse,
    target: TargetCurve,
    channel: str,
    limits: dict[str, Any],
    channel_profile: dict[str, Any] | None = None,
    smoothing_fraction: int = 6,
) -> CorrectionPlan:
    if channel_profile is not None:
        return _recommend_profiled_corrections(
            response, target, channel, limits, channel_profile, smoothing_fraction
        )
    analysis = limits.get("analysis", {})
    peq_limits = limits.get("peq", {})
    start_hz = float(analysis.get("start_hz", 20.0))
    end_hz = float(analysis.get("end_hz", 20000.0))
    tolerance = float(analysis.get("target_tolerance_db", 2.0))
    trimmed = response.trimmed(start_hz, end_hz)

    raw_deviations = [
        measured - target.at(freq)
        for freq, measured in zip(trimmed.frequencies, trimmed.magnitudes_db)
    ]
    # The configured target curve describes shape, while REW returns absolute
    # SPL. Level-match the target to each measurement before assessing peaks.
    # Median is intentionally used so a narrow resonance cannot pull the
    # reference level upward and hide itself.
    level_offset = statistics.median(raw_deviations) if raw_deviations else 0.0
    deviations = [item - level_offset for item in raw_deviations]
    abs_deviations = [abs(item) for item in deviations]
    rms_error = _rms(abs_deviations)
    peak_error = max(abs_deviations) if abs_deviations else 0.0

    max_filters = int(peq_limits.get("max_filters_per_iteration", 6))
    max_cut = abs(float(peq_limits.get("max_cut_db", 6.0)))
    max_boost = float(peq_limits.get("max_boost_db", 0.0))
    max_step = abs(float(peq_limits.get("max_gain_step_db", 3.0)))
    q_min = float(peq_limits.get("min_q", 0.4))
    q_max = float(peq_limits.get("max_q", 8.0))

    hot_indices = [index for index, deviation in enumerate(deviations) if deviation > tolerance]
    candidate_segments = []
    for group in _segments(hot_indices):
        peak_index = max(group, key=lambda idx: deviations[idx])
        candidate_segments.append((deviations[peak_index], peak_index, group))
    candidate_segments.sort(reverse=True, key=lambda item: item[0])

    filters: list[PEQFilter] = []
    for _, peak_index, group in candidate_segments[:max_filters]:
        center = trimmed.frequencies[peak_index]
        left = trimmed.frequencies[group[0]]
        right = trimmed.frequencies[group[-1]]
        bandwidth = max(right - left, center / 3.0)
        q = _clamp(center / bandwidth, q_min, q_max)
        gain = -_clamp(deviations[peak_index] - tolerance * 0.5, 0.0, min(max_cut, max_step))
        filters.append(
            PEQFilter(
                channel=channel,
                number=len(filters) + 1,
                frequency_hz=round(center, 1),
                q=round(q, 2),
                gain_db=round(gain, 2),
                reason=f"Cut peak {deviations[peak_index]:.1f} dB above target near {center:.0f} Hz",
            )
        )

    if max_boost > 0:
        cold_indices = [index for index, deviation in enumerate(deviations) if deviation < -tolerance]
        for group in _segments(cold_indices):
            if len(filters) >= max_filters:
                break
            dip_index = min(group, key=lambda idx: deviations[idx])
            center = trimmed.frequencies[dip_index]
            gain = _clamp(abs(deviations[dip_index]) - tolerance, 0.0, min(max_boost, max_step))
            if gain <= 0:
                continue
            filters.append(
                PEQFilter(
                    channel=channel,
                    number=len(filters) + 1,
                    frequency_hz=round(center, 1),
                    q=round(q_min, 2),
                    gain_db=round(gain, 2),
                    reason=f"Optional broad boost {abs(deviations[dip_index]):.1f} dB below target near {center:.0f} Hz",
                )
            )

    warnings: list[str] = []
    if not trimmed.frequencies:
        warnings.append("No usable frequency response points were found in the configured analysis range.")
    if max_boost <= 0:
        warnings.append("Boosts are disabled by default; dips are reported but not auto-corrected.")

    status = "pass" if rms_error <= tolerance and peak_error <= tolerance * 2 else "needs_adjustment"
    return CorrectionPlan(
        measurement_name=response.source_name,
        measurement_id=response.measurement_id,
        channel=channel,
        status=status,
        rms_error_db=round(rms_error, 2),
        peak_error_db=round(peak_error, 2),
        filters=filters,
        delays=[],
        warnings=warnings,
    )


def _recommend_profiled_corrections(
    response: FrequencyResponse,
    target: TargetCurve,
    channel: str,
    limits: dict[str, Any],
    profile: dict[str, Any],
    smoothing_fraction: int,
) -> CorrectionPlan:
    validate_channel_profile(profile)
    analysis = limits.get("analysis", {})
    peq_limits = limits.get("peq", {})
    tolerance = float(analysis.get("target_tolerance_db", 2.0))
    eq_min = float(profile["eq_min_hz"])
    eq_max = float(profile["eq_max_hz"])
    smoothed = fractional_octave_smooth(
        response.trimmed(eq_min, eq_max), max(1, int(smoothing_fraction))
    )
    deviations = [
        measured - channel_target_db(target, frequency, profile)
        for frequency, measured in zip(smoothed.frequencies, smoothed.magnitudes_db)
    ]
    rms_error = _rms(deviations)
    peak_error = max((abs(item) for item in deviations), default=0.0)
    max_filters = int(peq_limits.get("max_filters_per_iteration", 10))
    max_cut = min(
        abs(float(peq_limits.get("max_cut_db", 6.0))),
        abs(float(peq_limits.get("max_gain_step_db", 6.0))),
    )
    max_boost = min(
        abs(float(peq_limits.get("max_boost_db", 6.0))),
        abs(float(peq_limits.get("max_gain_step_db", 6.0))),
    )
    q_min = float(peq_limits.get("min_q", 0.4))
    q_max = float(peq_limits.get("max_q", 8.0))
    max_boost_q = float(peq_limits.get("max_boost_q", 4.0))
    min_boost_octaves = float(peq_limits.get("min_boost_octaves", 1 / 6))

    def group_q(group: list[int], peak_index: int) -> tuple[float, float]:
        center = smoothed.frequencies[peak_index]
        left = smoothed.frequencies[group[0]]
        right = smoothed.frequencies[group[-1]]
        if right <= left:
            bandwidth = center * (2 ** (1 / max(1, smoothing_fraction)) - 1)
        else:
            bandwidth = right - left
        return _clamp(center / max(bandwidth, 1e-9), q_min, q_max), center

    filters: list[PEQFilter] = []
    hot_groups = _segments([i for i, value in enumerate(deviations) if value > tolerance])
    hot_groups.sort(key=lambda group: max(deviations[i] for i in group), reverse=True)
    for group in hot_groups:
        if len(filters) >= max_filters:
            break
        peak_index = max(group, key=lambda index: deviations[index])
        q, center = group_q(group, peak_index)
        gain = -min(max_cut, deviations[peak_index])
        filters.append(
            PEQFilter(
                channel,
                len(filters) + 1,
                round(center, 1),
                round(q, 2),
                round(gain, 2),
                f"Cut smoothed peak {deviations[peak_index]:.1f} dB above the channel target",
            )
        )

    candidate_boosts: list[PEQFilter] = []
    verified_boosts = [float(value) for value in profile.get("verified_boost_centers_hz", [])]
    cold_groups = _segments([i for i, value in enumerate(deviations) if value < -tolerance])
    cold_groups.sort(key=lambda group: min(deviations[i] for i in group))
    for group in cold_groups:
        dip_index = min(group, key=lambda index: deviations[index])
        q, center = group_q(group, dip_index)
        left = smoothed.frequencies[group[0]]
        right = smoothed.frequencies[group[-1]]
        octave_width = math.log2(right / left) if right > left > 0 else 0.0
        if q > max_boost_q or octave_width < min_boost_octaves:
            continue
        gain = min(max_boost, abs(deviations[dip_index]))
        candidate = PEQFilter(
            channel,
            len(filters) + len(candidate_boosts) + 1,
            round(center, 1),
            round(q, 2),
            round(gain, 2),
            f"Broad dip {abs(deviations[dip_index]):.1f} dB below target; verify it responds before boosting",
        )
        is_verified = any(
            verified > 0 and abs(math.log2(center / verified)) <= 1 / 12
            for verified in verified_boosts
        )
        if is_verified and len(filters) < max_filters:
            filters.append(
                PEQFilter(
                    candidate.channel,
                    len(filters) + 1,
                    candidate.frequency_hz,
                    candidate.q,
                    candidate.gain_db,
                    "Verified responsive broad dip",
                )
            )
        else:
            candidate_boosts.append(candidate)

    warnings: list[str] = []
    if not smoothed.frequencies:
        warnings.append("No usable response data exists inside the configured EQ range.")
    if candidate_boosts:
        warnings.append(
            "Broad boost candidates are excluded from DSP entry until you test them and mark boosts verified."
        )
    if filters:
        status = "needs_eq"
    elif candidate_boosts:
        status = "needs_boost_verification"
    elif rms_error <= tolerance and peak_error <= tolerance * 2:
        status = "pass"
    else:
        status = "needs_level_or_crossover_review"
        warnings.append(
            "The remaining error cannot be safely corrected with the current PEQ rules; review target level, crossover, or cancellation."
        )
    return CorrectionPlan(
        measurement_name=response.source_name,
        measurement_id=response.measurement_id,
        channel=channel,
        status=status,
        rms_error_db=round(rms_error, 2),
        peak_error_db=round(peak_error, 2),
        filters=filters,
        delays=[],
        warnings=warnings,
        candidate_boosts=candidate_boosts,
        analysis_details={
            "smoothing": f"1/{max(1, int(smoothing_fraction))} octave",
            "eq_min_hz": eq_min,
            "eq_max_hz": eq_max,
            "target_level_db": float(profile["target_level_db"]),
            "dsp_highpass_hz": float(profile.get("highpass_hz", 0.0)),
            "dsp_lowpass_hz": float(profile.get("lowpass_hz", 0.0)),
            "target_highpass_hz": float(
                profile.get("target_highpass_hz", profile.get("highpass_hz", 0.0))
            ),
            "target_lowpass_hz": float(
                profile.get("target_lowpass_hz", profile.get("lowpass_hz", 0.0))
            ),
            "filter_type": str(profile.get("filter_type", "Linkwitz-Riley")),
            "slope_db_oct": int(profile.get("slope_db_oct", 24)),
        },
    )


def write_corrections(output_dir: Path, plan: CorrectionPlan) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "corrections.json"
    csv_path = output_dir / "corrections.csv"
    json_path.write_text(json.dumps(plan.to_dict(), indent=2) + "\n", encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["type", "channel", "number", "frequency_hz", "q", "gain_db", "delay_ms", "reason"])
        for item in plan.filters:
            writer.writerow([
                "peq",
                item.channel,
                item.number,
                item.frequency_hz,
                item.q,
                item.gain_db,
                "",
                item.reason,
            ])
        for item in plan.delays:
            writer.writerow(["delay", item.channel, "", "", "", "", item.delay_ms, item.reason])
    return json_path, csv_path
