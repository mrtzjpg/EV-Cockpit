"""Reconcile delayed odometer reports with Recorder data, without HA dependencies."""
from __future__ import annotations

from math import isfinite
from typing import Any, Callable


def odometer_lead_seconds(km: float) -> float:
    """Match the history extractor's estimate before the first odometer update."""
    return min(25 * 60, max(120, km * 1.15 * 60))


def separate_odometer_ranges(a: dict, b: dict) -> bool:
    """Adjacent journeys can overlap in time when one timestamp is estimated."""
    a0, a1 = a.get("startKm"), a.get("endKm")
    b0, b1 = b.get("startKm"), b.get("endKm")
    if not all(type(x) in (int, float) and isfinite(x) for x in (a0, a1, b0, b1)):
        return False
    return 0 <= a0 < a1 and 0 <= b0 < b1 and (a1 <= b0 or b1 <= a0)


def _points(states: list[Any], end: float) -> list[dict]:
    points = []
    for state in states:
        # Attribute-only GPS updates may all have the same last_changed.
        try:
            ts = state.last_updated.timestamp()
            attrs = state.attributes
            lat, lon = float(attrs["latitude"]), float(attrs["longitude"])
            acc = float(attrs.get("gps_accuracy") or 0)
        except (AttributeError, KeyError, ValueError, TypeError):
            continue
        if ts <= end and -90 <= lat <= 90 and -180 <= lon <= 180 and 0 <= acc <= 65:
            points.append({"ts": ts, "lat": lat, "lon": lon, "acc": acc or None})
    return sorted(points, key=lambda p: p["ts"])


def recover_route(
    car_states: list[Any],
    phone_states: list[Any],
    destination: list[float],
    arrival: float,
    km: float,
    distance_m: Callable,
) -> tuple[list[list[float]], list[dict]]:
    """Recover parked endpoints and, only if corroborated, the bound phone's trace."""
    def coords(point: dict) -> list[float]:
        return [point["lat"], point["lon"]]

    car = _points(car_states, arrival)
    # Require a fresh arrival and a distinct, plausible previous parked position.
    if not car or car[-1]["ts"] < arrival - 120 or distance_m(*coords(car[-1]), *destination) > 150:
        return [], []
    origin = next(
        (
            coords(p) for p in reversed(car)
            if p["ts"] <= arrival - 60 and distance_m(*coords(p), *destination) > 150
        ),
        None,
    )
    if not origin or distance_m(*origin, *destination) > km * 1000 + 1000:
        return [], []

    endpoints = [origin, destination]
    samples = []
    length = 0.0
    for p in _points(phone_states, arrival):
        if p["ts"] < arrival - 25 * 60:
            continue
        if distance_m(*coords(p), *origin) <= 150:
            samples = [p]
            length = 0.0
        elif samples:
            gap = p["ts"] - samples[-1]["ts"]
            step = distance_m(*coords(samples[-1]), *coords(p))
            if gap <= 0 or step < 8:
                continue
            if gap > 180 or step / gap * 3.6 > 235:
                return endpoints, []
            length += step
            samples.append(p)
    if (
        len(samples) < 4
        or samples[-1]["ts"] < arrival - 120
        or distance_m(*coords(samples[-1]), *destination) > 150
        or abs(length - km * 1000) > max(500, km * 180)
    ):
        return endpoints, []
    return endpoints, samples
