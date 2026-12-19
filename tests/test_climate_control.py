"""Isolated unit tests for smart Camping Mode and timed Climate Runtime control logic."""
from __future__ import annotations

import ast
from datetime import UTC, datetime
from pathlib import Path

from logic.climate_control import (
    compute_extended_run_until,
    compute_target_time_timestamp,
    evaluate_camping_step,
    evaluate_climate_runtime_step,
    parse_remaining_minutes,
    score_climate_remaining_candidate,
)


def test_score_climate_remaining_candidate() -> None:
    assert score_climate_remaining_candidate("sensor", "sensor.fordpass_remotestartcountdown rc: countdown", "s") >= 14
    assert score_climate_remaining_candidate("sensor", "sensor.enyaq_climatisation_remaining_time", "min") >= 14
    assert score_climate_remaining_candidate("sensor", "sensor.car_remote_start_time_left", "") >= 12
    assert score_climate_remaining_candidate("binary_sensor", "binary_sensor.fordpass_remotestartcountdown", "s") == 0
    assert score_climate_remaining_candidate("sensor", "sensor.car_charging_remaining_time", "min") == 0
    assert score_climate_remaining_candidate("sensor", "sensor.car_climate_temp", "°C") == 0


def test_parse_remaining_minutes_variants() -> None:
    assert parse_remaining_minutes("600", unit="s") == 10.0
    assert parse_remaining_minutes("18", unit="min") == 18.0
    assert parse_remaining_minutes("1.5", unit="h") == 90.0
    assert parse_remaining_minutes("14:30") == 14.5
    assert parse_remaining_minutes(None, attrs={"remoteStartCountdown": 900, "unit_of_measurement": "s"}) == 15.0
    assert parse_remaining_minutes("unknown") is None


def test_target_time_and_extend() -> None:
    now = datetime(2026, 12, 19, 6, 30, tzinfo=UTC)
    same_day = compute_target_time_timestamp("07:15", now)
    assert same_day is not None and round((same_day - now.timestamp()) / 60.0) == 45
    next_day = compute_target_time_timestamp("06:00", now)
    assert next_day is None  # 23.5h exceeds default 12h cap
    ext = compute_extended_run_until(now.timestamp(), 0.0, 10.0, 30)
    assert round((ext - now.timestamp()) / 60.0) == 40
    ext_cap = compute_extended_run_until(now.timestamp(), now.timestamp() + 5.5 * 3600, None, 60, max_hours=6.0)
    assert round((ext_cap - now.timestamp()) / 3600.0, 1) == 6.0


def test_evaluate_camping_step_smart_and_guards() -> None:
    now_ts = 1_700_000_000.0
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=50.0, min_soc=20.0, camping_end_ts=0.0,
        climate_active=True, has_status_sensor=True, vehicle_remaining_min=15.0,
        last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=True,
    )[0] == "stop_ignition"
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=20.0, min_soc=20.0, camping_end_ts=0.0,
        climate_active=True, has_status_sensor=True, vehicle_remaining_min=15.0,
        last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=False,
    )[0] == "stop_low_soc"
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=60.0, min_soc=20.0, camping_end_ts=now_ts - 1.0,
        climate_active=True, has_status_sensor=True, vehicle_remaining_min=15.0,
        last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=False,
    )[0] == "stop_duration"
    # Preempt restart when remaining countdown <= 2 min
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=60.0, min_soc=20.0, camping_end_ts=now_ts + 7200.0,
        climate_active=True, has_status_sensor=True, vehicle_remaining_min=1.5,
        last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=False,
    )[0] == "restart"
    # Immediate restart when status sensor reports inactive (after cooldown)
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=60.0, min_soc=20.0, camping_end_ts=0.0,
        climate_active=False, has_status_sensor=True, vehicle_remaining_min=None,
        last_start_cmd_ts=now_ts - 120.0, fallback_interval_min=15, ignition_on=False,
    )[0] == "restart"
    # Cooldown prevents rapid restart spam
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=60.0, min_soc=20.0, camping_end_ts=0.0,
        climate_active=False, has_status_sensor=True, vehicle_remaining_min=None,
        last_start_cmd_ts=now_ts - 10.0, fallback_interval_min=15, ignition_on=False,
    )[0] == "wait"
    # Fallback interval when neither status nor remaining sensor exists
    assert evaluate_camping_step(
        now_ts=now_ts, camping_active=True, soc=60.0, min_soc=20.0, camping_end_ts=0.0,
        climate_active=False, has_status_sensor=False, vehicle_remaining_min=None,
        last_start_cmd_ts=now_ts - 905.0, fallback_interval_min=15, ignition_on=False,
    )[0] == "restart"


def test_evaluate_climate_runtime_step() -> None:
    now_ts = 1_700_000_000.0
    assert evaluate_climate_runtime_step(
        now_ts=now_ts, run_until_ts=now_ts + 1200.0, climate_active=True, has_status_sensor=True,
        vehicle_remaining_min=10.0, last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=True,
    ) == "clear_ignition"
    assert evaluate_climate_runtime_step(
        now_ts=now_ts, run_until_ts=now_ts - 5.0, climate_active=True, has_status_sensor=True,
        vehicle_remaining_min=10.0, last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=False,
    ) == "stop_expired"
    # Do not restart if < 90s remaining until target
    assert evaluate_climate_runtime_step(
        now_ts=now_ts, run_until_ts=now_ts + 60.0, climate_active=False, has_status_sensor=True,
        vehicle_remaining_min=0.0, last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=False,
    ) == "keep"
    # Restart when vehicle shut off early with 15 min still left
    assert evaluate_climate_runtime_step(
        now_ts=now_ts, run_until_ts=now_ts + 900.0, climate_active=False, has_status_sensor=True,
        vehicle_remaining_min=None, last_start_cmd_ts=now_ts - 600.0, fallback_interval_min=15, ignition_on=False,
    ) == "restart"


def test_all_relative_imports_resolve() -> None:
    root = Path(__file__).resolve().parents[1] / "custom_components" / "ev_cockpit"
    broken: list[str] = []
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level > 0:
                base = path.parent
                for _ in range(node.level - 1):
                    base = base.parent
                if node.module:
                    target = base.joinpath(*node.module.split("."))
                    ok = target.with_suffix(".py").exists() or (target / "__init__.py").exists()
                else:
                    ok = any(
                        (base / alias.name).with_suffix(".py").exists()
                        or (base / alias.name / "__init__.py").exists()
                        or (base / "__init__.py").exists()
                        for alias in node.names
                    )
                if not ok:
                    dots = "." * node.level
                    names = [alias.name for alias in node.names]
                    broken.append(f"{path.relative_to(root)}:{node.lineno} from {dots}{node.module or ''} import {names}")
    assert not broken, f"Broken relative imports found: {broken}"
