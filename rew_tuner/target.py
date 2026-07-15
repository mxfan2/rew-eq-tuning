from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TargetCurve:
    points: list[tuple[float, float]]

    def at(self, frequency_hz: float) -> float:
        if not self.points:
            return 0.0
        if frequency_hz <= self.points[0][0]:
            return self.points[0][1]
        if frequency_hz >= self.points[-1][0]:
            return self.points[-1][1]

        log_f = math.log10(frequency_hz)
        for (f1, db1), (f2, db2) in zip(self.points, self.points[1:]):
            if f1 <= frequency_hz <= f2:
                span = math.log10(f2) - math.log10(f1)
                if span <= 0:
                    return db1
                ratio = (log_f - math.log10(f1)) / span
                return db1 + ratio * (db2 - db1)
        return self.points[-1][1]


def load_target_curve(path: Path) -> TargetCurve:
    points: list[tuple[float, float]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.replace(",", " ").split()
        if len(parts) < 2:
            continue
        points.append((float(parts[0]), float(parts[1])))
    points.sort(key=lambda item: item[0])
    return TargetCurve(points)
