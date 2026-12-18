"""Shared Home Assistant helper utilities for EV Cockpit."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.util import dt as dt_util


def _safe_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        f = float(val)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def _parse_iso_to_dt(val: Any) -> datetime | None:
    if not val:
        return None
    try:
        dt = dt_util.parse_datetime(str(val))
        return dt_util.as_local(dt) if dt else None
    except Exception:
        return None
