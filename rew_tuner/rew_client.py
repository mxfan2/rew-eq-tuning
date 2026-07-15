from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


class REWError(RuntimeError):
    pass


@dataclass
class REWClient:
    base_url: str = "http://127.0.0.1:4735"
    timeout: float = 3.0

    def _url(self, path: str, query: dict[str, str] | None = None) -> str:
        path = "/" + path.lstrip("/")
        url = self.base_url.rstrip("/") + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        return url

    def get(self, path: str, query: dict[str, str] | None = None) -> Any:
        return self.request("GET", path, query=query)

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        query: dict[str, str] | None = None,
    ) -> Any:
        url = self._url(path, query)
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            method=method.upper(),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            suffix = f": {detail}" if detail else ""
            raise REWError(f"REW API {method.upper()} {url} returned HTTP {exc.code}{suffix}") from exc
        except urllib.error.URLError as exc:
            raise REWError(f"Could not reach REW API at {url}: {exc}") from exc

        if not body.strip():
            return None
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise REWError(f"REW returned non-JSON data from {url}") from exc

    def post(self, path: str, body: Any) -> Any:
        return self.request("POST", path, body=body)

    def put(self, path: str, body: Any) -> Any:
        return self.request("PUT", path, body=body)

    def set_house_curve(self, path: str) -> Any:
        return self.post("/eq/house-curve", path)

    def is_available(self) -> bool:
        try:
            # `/application` is an API tag/prefix, not a GET endpoint in REW.
            # `/measurements` is available whenever the API server is running,
            # including when no measurements are loaded.
            self.get("/measurements")
            return True
        except REWError:
            return False

    def measurements(self) -> list[dict[str, Any]]:
        value = self.get("/measurements")
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            for key in ("measurements", "items", "data"):
                if isinstance(value.get(key), list):
                    return [item for item in value[key] if isinstance(item, dict)]
            # Current REW versions return an object whose properties are
            # measurement IDs and whose values are MeasurementSummary objects.
            if all(isinstance(item, dict) for item in value.values()):
                return list(value.values())
        raise REWError("Unexpected /measurements response shape.")

    def latest_measurement(self) -> dict[str, Any]:
        measurements = self.measurements()
        if not measurements:
            raise REWError("REW has no loaded measurements.")
        return measurements[-1]

    def measurement_id(self, summary: dict[str, Any]) -> str:
        for key in ("uuid", "UUID", "id", "measurementUUID"):
            value = summary.get(key)
            if value:
                return str(value)
        for key in ("index", "number"):
            value = summary.get(key)
            if value:
                return str(value)
        raise REWError(f"Measurement has no UUID or index: {summary}")

    def frequency_response(self, measurement_id: str, unit: str = "SPL") -> dict[str, Any]:
        return self.get(f"/measurements/{measurement_id}/frequency-response", {"unit": unit})

    def impulse_response(self, measurement_id: str, unit: str = "Percent") -> dict[str, Any]:
        return self.get(
            f"/measurements/{measurement_id}/impulse-response",
            {"unit": unit, "normalised": "true"},
        )

    def group_delay(self, measurement_id: str) -> Any:
        return self.get(f"/measurements/{measurement_id}/group-delay")

    def eq_filters(self, measurement_id: str) -> Any:
        return self.get(f"/measurements/{measurement_id}/eq/filters")

    def target_settings(self, measurement_id: str) -> dict[str, Any]:
        value = self.get(f"/measurements/{measurement_id}/target-settings")
        if not isinstance(value, dict):
            raise REWError("REW returned an unexpected target-settings response.")
        return value

    def target_level(self, measurement_id: str) -> float:
        value = self.get(f"/measurements/{measurement_id}/target-level")
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise REWError(f"REW returned an invalid target level: {value!r}") from exc

    @staticmethod
    def crossover_type(filter_type: str, slope_db_oct: int, active: bool) -> str:
        if not active:
            return "None"
        order = int(slope_db_oct) // 6
        if order < 1:
            raise REWError("Crossover slope must be at least 6 dB/octave.")
        if filter_type == "Linkwitz-Riley":
            if order not in (2, 4, 6, 8):
                raise REWError("REW supports Linkwitz-Riley slopes of 12, 24, 36, or 48 dB/octave.")
            return f"L-R{order}"
        if filter_type == "Butterworth":
            if order > 8:
                raise REWError("REW supports Butterworth slopes up to 48 dB/octave.")
            return f"BU{order}"
        raise REWError(f"Unsupported crossover type: {filter_type}")

    def calculate_target_level(
        self,
        measurement_id: str,
        highpass_hz: float,
        lowpass_hz: float,
        filter_type: str,
        slope_db_oct: int,
    ) -> float:
        """Synchronize a driver's crossovers and ask REW to calculate its target level."""
        highpass_active = highpass_hz > 0
        lowpass_active = lowpass_hz > 0
        if highpass_active and lowpass_active:
            target_shape = "Driver"
        elif highpass_active:
            target_shape = "Bass limited"
        elif lowpass_active:
            target_shape = "Subwoofer"
        else:
            target_shape = "Full range"
        settings: dict[str, Any] = {
            "shape": target_shape,
            "highPassCrossoverType": self.crossover_type(
                filter_type, slope_db_oct, highpass_active
            ),
            "lowPassCrossoverType": self.crossover_type(
                filter_type, slope_db_oct, lowpass_active
            ),
        }
        if highpass_active:
            settings["highPassCutoffHz"] = round(highpass_hz)
        if lowpass_active:
            settings["lowPassCutoffHz"] = round(lowpass_hz)
        self.put(f"/measurements/{measurement_id}/target-settings", settings)

        # Blocking mode makes the following GET deterministic. Preserve the
        # user's existing API and EQ-match preferences once the quick
        # calculation finishes. REW's Calculate target level command uses the
        # global match range, so it must follow this driver's passband.
        previous_blocking = self.get("/application/blocking")
        previous_match_settings = self.get("/eq/match-target-settings")
        if not isinstance(previous_match_settings, dict):
            raise REWError("REW returned unexpected match-target settings.")
        try:
            if previous_blocking is not True:
                self.post("/application/blocking", True)
            self.put(
                "/eq/match-target-settings",
                {
                    "startFrequency": round(highpass_hz) if highpass_active else 20,
                    "endFrequency": round(lowpass_hz) if lowpass_active else 20000,
                },
            )
            self.post(
                f"/measurements/{measurement_id}/eq/command",
                {"command": "Calculate target level", "parameters": []},
            )
            return self.target_level(measurement_id)
        finally:
            self.put("/eq/match-target-settings", previous_match_settings)
            if previous_blocking is not True:
                self.post("/application/blocking", bool(previous_blocking))
