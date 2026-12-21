"""Pure cloud charge-limit debounce & confirmation decision logic (0 HA imports)."""
from __future__ import annotations

from typing import Any

from . import safe_float

_LOCAL_LIMIT_MARKERS = ("ev_cockpit", "evcc", "ha_charge_limit")


def is_cloud_charge_limit_entity(entity_id: str | None) -> bool:
    """Return True when charge limit points at an external vehicle cloud number.* entity."""
    eid = str(entity_id or "").strip().lower()
    if not eid.startswith("number."):
        return False
    return not any(marker in eid for marker in _LOCAL_LIMIT_MARKERS)


def evaluate_charge_limit_request(
    target: float | None,
    current_car_val: float | None,
    debounce_sec: int,
    *,
    is_cloud: bool,
    immediate: bool = False,
    cancel: bool = False,
) -> dict[str, Any]:
    """Decide whether to cancel, send immediately, or schedule a debounced charge-limit send."""
    if cancel:
        return {"action": "cancel", "delay_sec": 0}
    tgt = safe_float(target)
    if tgt is None:
        return {"action": "cancel", "delay_sec": 0}
    cur = safe_float(current_car_val)
    if cur is not None and abs(tgt - cur) < 0.5:
        return {"action": "cancel", "delay_sec": 0}
    deb = max(0, min(15, int(debounce_sec or 0)))
    if not is_cloud or immediate or deb <= 0:
        return {"action": "send_now", "delay_sec": 0}
    return {"action": "schedule", "delay_sec": deb}
