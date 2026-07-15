from __future__ import annotations

import base64
import math
import struct
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class FrequencyResponse:
    frequencies: list[float]
    magnitudes_db: list[float]
    source_name: str = ""
    measurement_id: str = ""
    system_delay_ms: float | None = None

    def trimmed(self, start_hz: float, end_hz: float) -> "FrequencyResponse":
        pairs = [
            (freq, mag)
            for freq, mag in zip(self.frequencies, self.magnitudes_db)
            if start_hz <= freq <= end_hz and math.isfinite(freq) and math.isfinite(mag)
        ]
        return FrequencyResponse(
            [p[0] for p in pairs],
            [p[1] for p in pairs],
            self.source_name,
            self.measurement_id,
            self.system_delay_ms,
        )


def decode_rew_float_array(value: str) -> list[float]:
    raw = base64.b64decode(value)
    if len(raw) % 4 != 0:
        raise ValueError("Base64 float array length is not divisible by 4.")
    return [item[0] for item in struct.iter_unpack(">f", raw)]


def _first_list(data: dict[str, Any], keys: Iterable[str]) -> list[Any] | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, list):
            return value
    return None


def _first_encoded_array(data: dict[str, Any], keys: Iterable[str]) -> list[float] | None:
    for key in keys:
        value = data.get(key)
        if isinstance(value, str):
            return decode_rew_float_array(value)
    return None


def _frequency_axis(data: dict[str, Any], count: int) -> list[float]:
    explicit = _first_list(data, ("frequencies", "frequency", "freqs", "x"))
    if explicit:
        return [float(item) for item in explicit[:count]]

    start = data.get("startFrequency") or data.get("startFreq") or data.get("startHz")
    ppo = data.get("pointsPerOctave") or data.get("ppo")
    step = data.get("frequencyStep") or data.get("freqStep")
    if start and ppo:
        start_f = float(start)
        ppo_f = float(ppo)
        return [start_f * (2 ** (index / ppo_f)) for index in range(count)]
    if start and step:
        start_f = float(start)
        step_f = float(step)
        return [start_f + step_f * index for index in range(count)]
    return [float(index + 1) for index in range(count)]


def parse_frequency_response(
    payload: dict[str, Any],
    summary: dict[str, Any] | None = None,
    measurement_id: str = "",
) -> FrequencyResponse:
    mags = _first_list(payload, ("magnitudes", "magnitude", "spl", "response", "y"))
    if mags is None:
        mags = _first_encoded_array(
            payload,
            (
                "magnitude",
                "magnitudesEncoded",
                "magnitudeEncoded",
                "responseEncoded",
                "data",
                "magnitudeData",
            ),
        )
    if mags is None:
        raise ValueError(f"Could not find magnitudes in REW response keys: {sorted(payload)}")

    magnitudes = [float(item) for item in mags]
    frequencies = _frequency_axis(payload, len(magnitudes))
    if len(frequencies) != len(magnitudes):
        pair_count = min(len(frequencies), len(magnitudes))
        frequencies = frequencies[:pair_count]
        magnitudes = magnitudes[:pair_count]

    summary = summary or {}
    name = str(
        summary.get("title")
        or summary.get("name")
        or summary.get("measurementName")
        or payload.get("name")
        or ""
    )
    system_delay = None
    for key in ("systemDelayMs", "system delay ms", "delayMs"):
        if key in summary:
            try:
                system_delay = float(summary[key])
            except (TypeError, ValueError):
                pass
    if system_delay is None:
        for key in ("systemDelay", "delay"):
            if key in summary:
                try:
                    system_delay = float(summary[key]) * 1000.0
                except (TypeError, ValueError):
                    pass

    return FrequencyResponse(
        frequencies=frequencies,
        magnitudes_db=magnitudes,
        source_name=name,
        measurement_id=measurement_id,
        system_delay_ms=system_delay,
    )
