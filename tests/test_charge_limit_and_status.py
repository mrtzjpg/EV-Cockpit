"""Unit tests for Issue #6 cloud charge-limit sync & Issue #7 vehicle status/rain guard."""
from __future__ import annotations

from logic.charge_limit_sync import (
    CHARGE_LIMIT_MAX_ATTEMPTS,
    CHARGE_LIMIT_RETRY_DELAYS_SEC,
    evaluate_charge_limit_request,
    is_cloud_charge_limit_entity,
    next_charge_limit_retry_delay,
)
from logic.vehicle_status import (
    build_vehicle_status_payload,
    classify_status_entity,
    should_send_window_rain_alert,
)


def test_is_cloud_charge_limit_entity() -> None:
    assert is_cloud_charge_limit_entity("number.ev6_gt_line_ac_charging_limit") is True
    assert is_cloud_charge_limit_entity("number.id4_target_soc") is True
    # Local HA / EVCC / input_number stay instant (0 s)
    assert is_cloud_charge_limit_entity("number.ford_capri_ev_cockpit_charge_limit") is False
    assert is_cloud_charge_limit_entity("number.evcc_garage_limit_soc") is False
    assert is_cloud_charge_limit_entity("input_number.charge_limit") is False
    assert is_cloud_charge_limit_entity("") is False
    assert is_cloud_charge_limit_entity(None) is False


def test_evaluate_charge_limit_request() -> None:
    assert evaluate_charge_limit_request(85, 80, 5, is_cloud=True) == {"action": "schedule", "delay_sec": 5}
    # Returning to car's current value cancels send
    assert evaluate_charge_limit_request(80, 80, 5, is_cloud=True) == {"action": "cancel", "delay_sec": 0}
    # Explicit cancel
    assert evaluate_charge_limit_request(85, 80, 5, is_cloud=True, cancel=True) == {"action": "cancel", "delay_sec": 0}
    # Immediate flush (e.g. sheet closed / Now button)
    assert evaluate_charge_limit_request(85, 80, 5, is_cloud=True, immediate=True) == {"action": "send_now", "delay_sec": 0}
    # Local HA entity -> always instant
    assert evaluate_charge_limit_request(85, 80, 5, is_cloud=False) == {"action": "send_now", "delay_sec": 0}
    # Debounce 0 -> instant
    assert evaluate_charge_limit_request(85, 80, 0, is_cloud=True) == {"action": "send_now", "delay_sec": 0}


def test_charge_limit_retry_schedule() -> None:
    assert CHARGE_LIMIT_MAX_ATTEMPTS == 3
    assert CHARGE_LIMIT_RETRY_DELAYS_SEC == (5, 10)
    assert next_charge_limit_retry_delay(0) is None
    assert next_charge_limit_retry_delay(1) == 5
    assert next_charge_limit_retry_delay(2) == 10
    assert next_charge_limit_retry_delay(3) is None


def test_classify_and_build_vehicle_status_issue7() -> None:
    assert classify_status_entity("binary_sensor.ev6_gt_line_tire_pressure_all", "Tire Pressure", "binary_sensor", "problem") == ("warning", "tire_pressure")
    assert classify_status_entity("binary_sensor.ev6_gt_line_washer_fluid_warning", "Washer Fluid", "binary_sensor", "problem") == ("warning", "washer_fluid")
    assert classify_status_entity("sensor.ev6_gt_line_dtc_count", "DTC Count", "sensor", "") == ("warning", "dtc_count")
    assert classify_status_entity("binary_sensor.ev6_gt_line_smart_key_battery_warning", "Key Battery", "binary_sensor", "battery") == ("warning", "key_battery")
    assert classify_status_entity("binary_sensor.ev6_sunroof_open", "Sunroof", "binary_sensor", "window") == ("opening", "sunroof")
    assert classify_status_entity("binary_sensor.car_front_left_door", "Front Left Door", "binary_sensor", "door") == ("opening", "door_fl")
    assert classify_status_entity("binary_sensor.car_door_lock", "Door Lock", "binary_sensor", "lock") is None

    payload = build_vehicle_status_payload(
        [
            {"entity_id": "binary_sensor.ev6_sunroof_open", "group": "opening", "slot": "sunroof", "name": "Sunroof", "state": "on", "attributes": {}},
            {"entity_id": "binary_sensor.car_front_left_door", "group": "opening", "slot": "door_fl", "name": "Front Left Door", "state": "off", "attributes": {}},
            {"entity_id": "binary_sensor.ev6_gt_line_tire_pressure_all", "group": "warning", "slot": "tire_pressure", "name": "Tire Pressure", "state": "on", "attributes": {}},
            {"entity_id": "binary_sensor.ev6_gt_line_washer_fluid_warning", "group": "warning", "slot": "washer_fluid", "name": "Washer Fluid", "state": "off", "attributes": {}},
            {"entity_id": "sensor.ev6_gt_line_dtc_count", "group": "warning", "slot": "dtc_count", "name": "DTC Count", "state": "2", "attributes": {"DTC Text": "P0A1F BMS"}},
        ],
        is_locked=True,
        is_raining=True,
    )
    assert payload["has_any"] is True
    assert payload["overall"] == "alert"
    assert payload["car_diagram"]["sunroof"] is True
    assert payload["car_diagram"]["door_fl"] is False
    assert payload["car_diagram"]["tire_any"] is True
    assert payload["car_diagram"]["rain_risk"] is True
    dtc_badge = next(b for b in payload["rail_badges"] if b["slot"] == "dtc_count")
    assert dtc_badge["count"] == 2
    assert dtc_badge["detail"] == "P0A1F BMS"


def test_should_send_window_rain_alert() -> None:
    assert should_send_window_rain_alert(True, False, True, last_alert_ts=0.0, now_ts=5000.0) is True
    assert should_send_window_rain_alert(True, True, True, last_alert_ts=0.0, now_ts=5000.0) is False
    assert should_send_window_rain_alert(True, False, False, last_alert_ts=0.0, now_ts=5000.0) is False
    assert should_send_window_rain_alert(False, False, True, last_alert_ts=0.0, now_ts=5000.0) is False
    assert should_send_window_rain_alert(True, False, True, last_alert_ts=4000.0, now_ts=5000.0) is False
    assert should_send_window_rain_alert(True, False, True, last_alert_ts=1000.0, now_ts=5000.0) is True


def test_fordpass_composite_sensors_classification_and_diagram() -> None:
    assert classify_status_entity("sensor.fordpass_capri_doorstatus", "Door Status", "sensor", "") == ("opening", "doors_any")
    assert classify_status_entity("sensor.fordpass_capri_windowposition", "Window Position", "sensor", "") == ("opening", "windows_any")
    assert classify_status_entity("sensor.fordpass_capri_tirepressure", "Tire Pressure", "sensor", "") == ("warning", "tire_pressure")
    assert classify_status_entity("sensor.fordpass_capri_battery", "Battery", "sensor", "voltage", "V") == ("warning", "battery_12v")
    assert classify_status_entity("sensor.fordpass_capri_elveh", "ElVeh", "sensor", "battery", "%") is None

    payload = build_vehicle_status_payload(
        [
            {
                "entity_id": "sensor.fordpass_capri_doorstatus",
                "group": "opening",
                "slot": "doors_any",
                "name": "Door Status",
                "state": "Open",
                "attributes": {
                    "driverDoor": "Open",
                    "passengerDoor": "Closed",
                    "tailgateDoor": "Open",
                    "hoodDoor": "Closed",
                    "innerTailgateDoor": "UNSUPPORTED",
                },
            },
            {
                "entity_id": "sensor.fordpass_capri_windowposition",
                "group": "opening",
                "slot": "windows_any",
                "name": "Window Position",
                "state": "Open",
                "attributes": {
                    "driverWindowPosition": "Fully Closed",
                    "passengerWindowPosition": "Partially Open",
                    "rearDriverWindow": "Open",
                },
            },
            {
                "entity_id": "sensor.fordpass_capri_tirepressure",
                "group": "warning",
                "slot": "tire_pressure",
                "name": "Tire Pressure",
                "state": "STATUS_GOOD",
                "attributes": {
                    "leftFrontTireStatus": "Low",
                    "rightFrontTireStatus": "Normal",
                    "outerLeftRearTireStatus": "Normal",
                    "outerRightRearTireStatus": "Normal",
                },
            },
        ],
        is_locked=True,
        is_raining=True,
    )
    diag = payload["car_diagram"]
    assert payload["has_any"] is True
    assert payload["overall"] == "alert"
    assert diag["door_fl"] is True
    assert diag["trunk"] is True
    assert diag["door_fr"] is False
    assert diag["hood"] is False
    assert diag["doors_any"] is False
    assert diag["window_fr"] is True
    assert diag["window_rl"] is True
    assert diag["window_fl"] is False
    assert diag["any_window_open"] is True
    assert diag["rain_risk"] is True
    assert diag["tire_fl"] is True
    assert diag["tire_fr"] is False

    for volt, expected in (("12.6", "ok"), ("11.8", "warn"), ("11.2", "alert")):
        bp = build_vehicle_status_payload(
            [{"entity_id": "sensor.fordpass_capri_battery", "group": "warning", "slot": "battery_12v", "name": "12V", "state": volt, "attributes": {}}],
        )
        assert bp["items"][0]["status"] == expected
        assert bp["items"][0]["detail"] == f"{float(volt):.1f} V"


def test_warnmeldungen_and_indicators_classified_as_dtc_count() -> None:
    assert classify_status_entity("sensor.fordpass_capri_indicators", "Warnmeldungen", "sensor", "") == ("warning", "dtc_count")
    assert classify_status_entity("sensor.car_warnings", "Warnmeldungen", "sensor", "") == ("warning", "dtc_count")
    assert classify_status_entity("binary_sensor.ev6_gt_line_washer_fluid_warning", "Washer Fluid", "binary_sensor", "problem") == ("warning", "washer_fluid")
    assert classify_status_entity("binary_sensor.ev6_gt_line_smart_key_battery_warning", "Key Battery", "binary_sensor", "battery") == ("warning", "key_battery")

    ok_p = build_vehicle_status_payload(
        [{"entity_id": "sensor.fordpass_capri_indicators", "group": "warning", "slot": "dtc_count", "name": "Warnmeldungen", "state": "0", "attributes": {}}],
    )
    assert ok_p["items"][0]["status"] == "ok"
    assert ok_p["items"][0]["count"] == 0

    alert_p = build_vehicle_status_payload(
        [{
            "entity_id": "sensor.fordpass_capri_indicators",
            "group": "warning",
            "slot": "dtc_count",
            "name": "Warnmeldungen",
            "state": "2",
            "attributes": {"friendly_name": "Warnmeldungen", "absWarning": "Active", "tpmsWarning": "Active", "doorAjar": "OFF"},
        }],
    )
    assert alert_p["items"][0]["status"] == "alert"
    assert alert_p["items"][0]["count"] == 2
    assert "absWarning: Active" in alert_p["items"][0]["detail"]
    assert "tpmsWarning: Active" in alert_p["items"][0]["detail"]
    assert "doorAjar" not in alert_p["items"][0]["detail"]
