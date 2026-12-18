"""Pure domain calculation modules for EV Cockpit (no Home Assistant runtime dependencies)."""
from __future__ import annotations

import math
from typing import Any


def safe_float(val: Any) -> float | None:
    """Parse val into a finite float, returning None for invalid/non-finite inputs."""
    if val is None:
        return None
    if isinstance(val, bool):
        return None
    try:
        out = float(str(val).strip().replace(",", "."))
        return out if math.isfinite(out) else None
    except (TypeError, ValueError):
        return None
