"""Unit tests for 5-minute unlocked-vehicle alert and notification deep-link URLs."""
from __future__ import annotations

from logic.notifications_math import (
    attach_notification_navigation,
    build_notification_target_url,
    evaluate_unlocked_alert_state,
    is_valid_dashboard_path,
    normalize_notification_base_url,
    parse_lock_status,
)


def test_parse_lock_status_all_domains() -> None:
    assert parse_lock_status("lock.car_door", "locked") == "locked"
    assert parse_lock_status("lock.car_door", "unlocked") == "unlocked"
    assert parse_lock_status("lock.car_door", "jammed") == "unlocked"
    assert parse_lock_status("lock.car_door", "unavailable") is None

    # HA binary_sensor with device_class=lock: on = unlocked, off = locked
    assert parse_lock_status("binary_sensor.car_lock", "on", {"device_class": "lock"}) == "unlocked"
    assert parse_lock_status("binary_sensor.car_lock", "off", {"device_class": "lock"}) == "locked"
    assert parse_lock_status("binary_sensor.doors_unlocked", "on", {}) == "unlocked"

    # Generic sensor (e.g. FordPass doorLockStatus attribute)
    assert parse_lock_status("sensor.fordpass_doorlock", "LOCKED", {}) == "locked"
    assert parse_lock_status("sensor.fordpass_doorlock", "unknown", {}) is None
    assert parse_lock_status("sensor.car_state", "ok", {"doorLockStatus": "UNLOCKED"}) == "unlocked"


def test_evaluate_unlocked_alert_state_5min_lifecycle() -> None:
    # Start unlocked while parked -> starts 5-min timer without firing immediately
    s1 = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status="unlocked",
        ignition_on=False,
        active_trip=False,
        now_ts=1000.0,
        unlocked_since_ts=None,
        alert_sent=False,
        delay_minutes=5,
    )
    assert s1["unlocked_since_ts"] == 1000.0
    assert s1["should_send"] is False
    assert s1["alert_sent"] is False

    # After 4m59s -> still waits
    s2 = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status="unlocked",
        ignition_on=False,
        active_trip=False,
        now_ts=1299.0,
        unlocked_since_ts=s1["unlocked_since_ts"],
        alert_sent=s1["alert_sent"],
        delay_minutes=5,
    )
    assert s2["should_send"] is False

    # At 5m00s -> fires once
    s3 = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status="unlocked",
        ignition_on=False,
        active_trip=False,
        now_ts=1300.0,
        unlocked_since_ts=s2["unlocked_since_ts"],
        alert_sent=s2["alert_sent"],
        delay_minutes=5,
    )
    assert s3["should_send"] is True
    assert s3["alert_sent"] is True

    # Next tick while still unlocked -> does NOT re-send
    s4 = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status="unlocked",
        ignition_on=False,
        active_trip=False,
        now_ts=1360.0,
        unlocked_since_ts=s3["unlocked_since_ts"],
        alert_sent=s3["alert_sent"],
        delay_minutes=5,
    )
    assert s4["should_send"] is False
    assert s4["should_clear"] is False

    # Momentary unavailable sensor preserves state without false clearing
    s_none = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status=None,
        ignition_on=False,
        active_trip=False,
        now_ts=1400.0,
        unlocked_since_ts=s4["unlocked_since_ts"],
        alert_sent=s4["alert_sent"],
        delay_minutes=5,
    )
    assert s_none["alert_sent"] is True
    assert s_none["should_clear"] is False

    # Vehicle locked -> resets timer and requests clear_notification
    s_locked = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status="locked",
        ignition_on=False,
        active_trip=False,
        now_ts=1420.0,
        unlocked_since_ts=s_none["unlocked_since_ts"],
        alert_sent=s_none["alert_sent"],
        delay_minutes=5,
    )
    assert s_locked["unlocked_since_ts"] is None
    assert s_locked["should_clear"] is True
    assert s_locked["alert_sent"] is False

    # Ignition turned ON -> resets timer immediately (no alert while driving)
    s_ign = evaluate_unlocked_alert_state(
        enabled=True,
        has_lock_sensor=True,
        lock_status="unlocked",
        ignition_on=True,
        active_trip=False,
        now_ts=1500.0,
        unlocked_since_ts=1450.0,
        alert_sent=False,
        delay_minutes=5,
    )
    assert s_ign["unlocked_since_ts"] is None
    assert s_ign["should_send"] is False


def test_notification_deeplink_url_and_payload() -> None:
    assert is_valid_dashboard_path("/dashboard-auto/0") is True
    assert is_valid_dashboard_path("/lovelace/car") is True
    assert is_valid_dashboard_path("/") is False
    assert is_valid_dashboard_path("/config/integrations") is False

    assert normalize_notification_base_url("", "/dashboard-auto/0") == "/dashboard-auto/0"
    assert normalize_notification_base_url("dashboard-ev/home", "/ignored") == "/dashboard-ev/home"
    assert normalize_notification_base_url("", "/config/integrations") == "/"

    url = build_notification_target_url(
        "/dashboard-auto/0#section",
        sheet="charge",
        tab="plan",
        vehicle_id="abcd1234",
    )
    assert url == "/dashboard-auto/0?ev_sheet=charge&ev_tab=plan&ev_vehicle=abcd1234#section"

    # Both url (iOS) & clickAction (Android) are set automatically
    nav_data = attach_notification_navigation(
        {"tag": "test"},
        configured_url="",
        learned_dashboard_url="/dashboard-auto/ev",
        sheet="climate",
        vehicle_id="abcd1234",
    )
    assert nav_data["url"] == "/dashboard-auto/ev?ev_sheet=climate&ev_vehicle=abcd1234"
    assert nav_data["clickAction"] == nav_data["url"]

    # clear_notification must NOT attach url/clickAction
    clr_data = attach_notification_navigation(
        {"tag": "test"},
        configured_url="/dashboard-auto/ev",
        learned_dashboard_url="",
        sheet="charge",
        is_clear=True,
    )
    assert "url" not in clr_data and "clickAction" not in clr_data
