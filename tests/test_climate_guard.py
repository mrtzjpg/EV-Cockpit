"""Unit tests for the opt-in low-battery climate guard."""
from __future__ import annotations

from logic.climate_guard import (
    select_active_entities_to_turn_off,
    should_trigger_low_battery_guard,
)


def test_guard_disabled_does_not_cancel_external_preheat() -> None:
    """When opt-in guard is False and no EV Cockpit timer is active, low SoC must NOT trigger."""
    assert (
        should_trigger_low_battery_guard(
            8.0,
            guard_enabled=False,
            threshold_soc=11.0,
            camping_mode_active=False,
            climate_timer_active=False,
        )
        is False
    )


def test_guard_cancels_ev_cockpit_camping_or_timer_even_when_opt_in_off() -> None:
    """EV Cockpit's own camping mode or climate timer must still be stopped below threshold."""
    assert (
        should_trigger_low_battery_guard(
            10.5,
            guard_enabled=False,
            threshold_soc=11.0,
            camping_mode_active=True,
            climate_timer_active=False,
        )
        is True
    )
    assert (
        should_trigger_low_battery_guard(
            10.5,
            guard_enabled=False,
            threshold_soc=11.0,
            camping_mode_active=False,
            climate_timer_active=True,
        )
        is True
    )


def test_guard_threshold_boundary() -> None:
    """Threshold triggers strictly below threshold_soc and ignores None or sufficient SoC."""
    assert (
        should_trigger_low_battery_guard(
            11.0,
            guard_enabled=True,
            threshold_soc=11.0,
            camping_mode_active=False,
            climate_timer_active=False,
        )
        is False
    )
    assert (
        should_trigger_low_battery_guard(
            None,
            guard_enabled=True,
            threshold_soc=11.0,
            camping_mode_active=True,
            climate_timer_active=True,
        )
        is False
    )
    assert (
        should_trigger_low_battery_guard(
            14.0,
            guard_enabled=True,
            threshold_soc=15.0,
            camping_mode_active=False,
            climate_timer_active=False,
        )
        is True
    )


def test_select_active_entities_skips_already_off_and_blocks_when_not_authorized() -> None:
    """Only active entities receive shutoff commands, preventing API spam when already off."""
    climate_states = {
        "switch.enyaq_climate": "on",
        "switch.enyaq_window_heating": "off",
        "switch.enyaq_rear_defrost": "unavailable",
    }
    seat_states = {
        "select.enyaq_seat_left": "level_2",
        "select.enyaq_seat_right": "off",
    }

    c_none, s_none = select_active_entities_to_turn_off(
        climate_states, seat_states, include_vehicle_controls=False
    )
    assert c_none == []
    assert s_none == []

    c_on, s_on = select_active_entities_to_turn_off(
        climate_states, seat_states, include_vehicle_controls=True
    )
    assert c_on == ["switch.enyaq_climate"]
    assert s_on == ["select.enyaq_seat_left"]
