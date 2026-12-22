"""Home Assistant Diagnostics export and in-memory log ring buffer for EV Cockpit."""
from __future__ import annotations

from collections import deque
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import DOMAIN, FRONTEND_CACHE_BUST, VERSION
from .logic.charge_limit_sync import is_cloud_charge_limit_entity
from .logic.diagnostics import (
    build_anonymized_diagnostics_bundle,
    redact_text,
    sanitize_entity_snapshot,
)

_LOG_RING: deque[dict[str, str]] = deque(maxlen=100)
_RING_INSTALLED = False


class _EvCockpitLogRingHandler(logging.Handler):
    """Capture recent EV Cockpit log messages in memory for diagnostics export."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record) if self.formatter else record.getMessage()
            _LOG_RING.append(
                {
                    "time": dt_util.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "level": str(record.levelname),
                    "logger": str(record.name),
                    "message": str(msg)[:600],
                }
            )
        except Exception:
            pass


def install_log_ring_handler() -> None:
    """Attach the bounded ring-buffer log handler once to the ev_cockpit logger."""
    global _RING_INSTALLED
    if _RING_INSTALLED:
        return
    logger = logging.getLogger("custom_components.ev_cockpit")
    if not any(isinstance(h, _EvCockpitLogRingHandler) for h in logger.handlers):
        handler = _EvCockpitLogRingHandler(level=logging.INFO)
        logger.addHandler(handler)
    _RING_INSTALLED = True


def get_recent_log_records() -> list[dict[str, str]]:
    """Return a snapshot list of the most recent captured backend log records."""
    return list(_LOG_RING)


def _collect_extra_secrets(mgr: Any, entry: ConfigEntry, merged: dict[str, Any]) -> list[str]:
    candidates: list[Any] = [
        getattr(mgr, "vehicle_name", None) if mgr else None,
        getattr(entry, "title", None),
        merged.get("name"),
        merged.get("friend_nickname"),
        merged.get("friend_vehicle_label"),
        merged.get("notify_service"),
        merged.get("notification_url"),
        merged.get("carto_api_key"),
        merged.get("here_api_key"),
        merged.get("abrp_token"),
        merged.get("abrp_api_key"),
        merged.get("friend_share_secret"),
        merged.get("friend_mqtt_topic"),
    ]
    return [str(v).strip() for v in candidates if v and len(str(v).strip()) >= 3]


async def async_build_diagnostics_payload(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    """Build an anonymized diagnostics bundle for a configured EV Cockpit entry."""
    mgr = hass.data.get(DOMAIN, {}).get("managers", {}).get(entry.entry_id)
    merged = {**(entry.data or {}), **(entry.options or {})}
    extra_secrets = _collect_extra_secrets(mgr, entry, merged)

    sensors_out: dict[str, Any] = {}
    status_entities_out: list[dict[str, Any]] = []
    capabilities_out: dict[str, Any] = {}
    runtime_out: dict[str, Any] = {}
    storage_counts: dict[str, int] = {}
    recent_trips: list[dict[str, Any]] = []
    recent_charges: list[dict[str, Any]] = []
    planner_log: list[dict[str, Any]] = []

    if mgr is not None:
        capabilities_out = dict(getattr(mgr, "capabilities", {}) or {})
        raw_sensors = getattr(mgr, "sensors", {}) or {}
        for role, eid in sorted(raw_sensors.items()):
            if not eid:
                continue
            st = hass.states.get(eid)
            snap = sanitize_entity_snapshot(
                eid,
                st.state if st else None,
                dict(st.attributes) if (st and isinstance(st.attributes, dict)) else None,
                last_updated=st.last_updated.isoformat() if (st and st.last_updated) else "",
                extra_secrets=extra_secrets,
            )
            if role == "charge_limit":
                snap["is_cloud"] = is_cloud_charge_limit_entity(eid)
            sensors_out[str(role)] = snap

        vs_is_locked: bool | None = None
        vs_builder = getattr(mgr, "_build_vehicle_status_payload", None) or getattr(mgr, "get_vehicle_status_payload", None)
        if callable(vs_builder):
            try:
                vs = vs_builder()
                if isinstance(vs, dict):
                    vs_is_locked = vs.get("is_locked")
                    for item in vs.get("items") or []:
                        if not isinstance(item, dict):
                            continue
                        status_entities_out.append(
                            {
                                "group": str(item.get("group") or ""),
                                "slot": str(item.get("slot") or ""),
                                "status": str(item.get("status") or ""),
                                "count": item.get("count"),
                                "entity_id": redact_text(str(item.get("entity_id") or ""), extra_secrets),
                                "detail": redact_text(str(item.get("detail") or ""), extra_secrets),
                            }
                        )
            except Exception:
                pass

        if vs_is_locked is None and raw_sensors.get("lock_entity"):
            lst = hass.states.get(raw_sensors["lock_entity"])
            if lst is not None:
                ls = str(lst.state or "").strip().lower()
                if ls in ("locked", "off", "true", "closed"):
                    vs_is_locked = True
                elif ls in ("unlocked", "on", "false", "open"):
                    vs_is_locked = False

        storage = getattr(mgr, "storage", None)
        trips = list(getattr(storage, "trips", []) or []) if storage else []
        charges = list(getattr(storage, "charges", []) or []) if storage else []
        clim_sessions = list(getattr(storage, "climate_sessions", []) or []) if storage else []
        p_log = list(getattr(storage, "charge_planner_log", []) or []) if storage else []
        settings = dict(getattr(storage, "settings", {}) or {}) if storage else {}

        storage_counts = {
            "trips": len(trips),
            "charges": len(charges),
            "climate_sessions": len(clim_sessions),
            "planner_log": len(p_log),
        }
        recent_trips = trips
        recent_charges = charges
        planner_log = list(reversed(p_log[:50])) if (len(p_log) >= 2 and float(p_log[0].get("ts") or 0) > float(p_log[-1].get("ts") or 0)) else p_log[-50:]

        runtime_out = {
            "charge_limit_sync": mgr.get_charge_limit_sync_payload() if hasattr(mgr, "get_charge_limit_sync_payload") else {},
            "smart_charge_plan": mgr._build_smart_charge_plan() if hasattr(mgr, "_build_smart_charge_plan") else None,
            "runtime_timers": dict(settings.get("runtime_timers") or {}),
            "evcc_active": bool(mgr.is_evcc_active_for_vehicle()) if hasattr(mgr, "is_evcc_active_for_vehicle") else False,
            "at_home": bool(mgr.is_at_home()) if hasattr(mgr, "is_at_home") else None,
            "is_charging": bool(mgr.is_charging()) if hasattr(mgr, "is_charging") else None,
            "is_plugged": bool(mgr.is_plugged()) if hasattr(mgr, "is_plugged") else None,
            "is_ignition_on": bool(mgr.is_ignition_on()) if hasattr(mgr, "is_ignition_on") else None,
            "is_locked": vs_is_locked,
            "climate_active": bool(mgr.is_climate_active()) if hasattr(mgr, "is_climate_active") else None,
            "charge_timer_active": bool(settings.get("charge_timer_active")),
            "ha_charge_limit_active": bool(settings.get("ha_charge_limit_active")),
            "ha_charge_limit": settings.get("ha_charge_limit"),
        }

    units = getattr(hass.config, "units", None)
    environment = {
        "ev_cockpit_version": VERSION,
        "frontend_cache_bust": FRONTEND_CACHE_BUST,
        "ha_version": HA_VERSION,
        "language": str(getattr(hass.config, "language", "") or ""),
        "currency": str(getattr(hass.config, "currency", "") or ""),
        "length_unit": str(getattr(units, "length_unit", "") or "") if units else "",
        "temperature_unit": str(getattr(units, "temperature_unit", "") or "") if units else "",
        "entry_state": str(getattr(entry, "state", "") or ""),
        "backend_log_level": logging.getLevelName(logging.getLogger("custom_components.ev_cockpit").getEffectiveLevel()),
    }

    return build_anonymized_diagnostics_bundle(
        generated_at=dt_util.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        environment=environment,
        config=merged,
        capabilities=capabilities_out,
        sensors=sensors_out,
        vehicle_status_entities=status_entities_out,
        runtime=runtime_out,
        storage_counts=storage_counts,
        recent_trips=recent_trips,
        recent_charges=recent_charges,
        planner_log=planner_log,
        recent_backend_logs=get_recent_log_records(),
        extra_secrets=extra_secrets,
    )


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    """Return anonymized diagnostics for Home Assistant's built-in Diagnostics download."""
    return await async_build_diagnostics_payload(hass, entry)
