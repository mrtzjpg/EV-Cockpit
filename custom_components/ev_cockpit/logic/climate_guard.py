"""Low-battery climate guard eligibility and active-entity selection."""
from __future__ import annotations

OFF_STATES = frozenset({"off", "unavailable", "unknown", "none", ""})
SEAT_OFF_STATES = frozenset({"off", "0", "none", "unavailable", "unknown", ""})


def should_trigger_low_battery_guard(
    soc: float | None,
    *,
    guard_enabled: bool,
    threshold_soc: float,
    camping_mode_active: bool,
    climate_timer_active: bool,
) -> bool:
    """Return True only if SoC is below threshold and guard is enabled or an EV Cockpit timer is active."""
    if soc is None or soc >= float(threshold_soc):
        return False
    return bool(guard_enabled or camping_mode_active or climate_timer_active)


def select_active_entities_to_turn_off(
    climate_states: dict[str, str],
    seat_states: dict[str, str],
    *,
    include_vehicle_controls: bool,
) -> tuple[list[str], list[str]]:
    """Return only climate and seat entities that are currently active (avoids redundant shutoff commands)."""
    if not include_vehicle_controls:
        return ([], [])

    climate_to_turn_off = [
        eid
        for eid, raw_state in climate_states.items()
        if eid and str(raw_state or "").strip().lower() not in OFF_STATES
    ]
    seats_to_turn_off = [
        eid
        for eid, raw_state in seat_states.items()
        if eid and str(raw_state or "").strip().lower() not in SEAT_OFF_STATES
    ]
    return (climate_to_turn_off, seats_to_turn_off)
