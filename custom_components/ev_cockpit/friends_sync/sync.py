"""Zero-server catalog export and P2P webhook/MQTT friends comparison mixin."""
from __future__ import annotations

import json
import logging
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from ..const import (
    DOMAIN,
    VERSION,
)
from ..ev_catalog import DEFAULT_DC_SHAPE
from ..logic.friends_math import (
    build_anonymized_catalog_profile_data,
    build_friend_stats_packet_data,
    sanitize_friend_packet_data,
)


_LOGGER = logging.getLogger(__name__)


class FriendsSyncMixin:
    """Zero-server catalog export and P2P webhook/MQTT friends comparison mixin."""

    # ------------------------------------------------------------------
    # Community & Zero-Server Features: Catalog Export & Friends Sync
    # ------------------------------------------------------------------
    def build_anonymized_catalog_profile(self) -> dict[str, Any]:
        """Build a strictly anonymized JSON profile (20 C refs & 10-80% DC curve) for ev_catalog.py."""
        wp = self._learned_weather_profile or self._compute_learned_weather_profile()
        return build_anonymized_catalog_profile_data(
            self.storage.trips,
            self.storage.charges,
            vehicle_profile=self._vehicle_profile,
            ref_urban_kwh_100=self.ref_urban_kwh_100,
            ref_rural_kwh_100=self.ref_rural_kwh_100,
            ref_motorway_kwh_100=self.ref_motorway_kwh_100,
            dc_base_avg_kw=self.dc_base_avg_kw,
            battery_capacity_kwh=self.battery_capacity_kwh,
            vehicle_weight_kg=self.vehicle_weight_kg,
            vehicle_has_heat_pump=self.vehicle_has_heat_pump,
            vehicle_profile_id=self.vehicle_profile_id,
            friend_vehicle_label=self.friend_vehicle_label,
            vehicle_name=self.vehicle_name,
            ev_cockpit_version=VERSION,
            default_dc_shape=DEFAULT_DC_SHAPE,
            learned_weather_profile=wp,
        )

    def build_friend_stats_packet(self) -> dict[str, Any]:
        """Build a tiny, privacy-safe summary packet for peer-to-peer Friends Comparison (zero GPS/trips)."""
        sender_id, _, _ = self.storage.ensure_friend_identity()
        eff = self._build_efficiency_summary_payload()
        ym = dt_util.as_local(dt_util.now()).strftime("%Y-%m")
        return build_friend_stats_packet_data(
            sender_id=sender_id,
            efficiency_summary=eff,
            ym=ym,
            updated_at_iso=dt_util.utcnow().isoformat(),
            friend_nickname=self.friend_nickname,
            friend_vehicle_label=self.friend_vehicle_label,
            vehicle_profile_label=str((self._vehicle_profile or {}).get("label") or ""),
            vehicle_name=self.vehicle_name,
        )

    def _sanitize_friend_packet(self, raw: Any, source: str = "webhook") -> dict[str, Any] | None:
        """Strictly validate and allowlist-filter an incoming peer packet."""
        own_id, _, _ = self.storage.ensure_friend_identity()
        return sanitize_friend_packet_data(
            raw,
            own_sender_id=own_id,
            default_month=dt_util.as_local(dt_util.now()).strftime("%Y-%m"),
            default_updated_at=dt_util.utcnow().isoformat(),
            source=source,
        )

    async def _async_setup_friends_sync(self) -> None:
        """Register local webhook endpoint and optional MQTT subscription for P2P friends sync."""
        _, webhook_id, _ = self.storage.ensure_friend_identity()
        if webhook_id and self._friend_webhook_registered_id != webhook_id:
            try:
                from homeassistant.components import webhook as ha_webhook

                try:
                    ha_webhook.async_unregister(self.hass, webhook_id)
                except Exception:
                    pass
                ha_webhook.async_register(
                    self.hass,
                    DOMAIN,
                    f"EV Cockpit Friends ({self.vehicle_name})",
                    webhook_id,
                    self._async_handle_friend_webhook,
                    allowed_methods=["POST"],
                )
                self._friend_webhook_registered_id = webhook_id
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): webhook registration skipped (%s)", self.vehicle_name, err)

        if self.friend_mqtt_enabled and self.friend_mqtt_topic and self._friend_mqtt_unsub is None:
            try:
                from homeassistant.components import mqtt as ha_mqtt

                if "mqtt" in self.hass.config.components:
                    sub_topic = f"{self.friend_mqtt_topic}/+"

                    @callback
                    def _on_mqtt_message(msg: Any) -> None:
                        try:
                            payload_str = msg.payload if isinstance(msg.payload, str) else msg.payload.decode("utf-8")
                            data = json.loads(payload_str)
                        except Exception:
                            return
                        pkt = self._sanitize_friend_packet(data, source="mqtt")
                        if pkt is None:
                            return

                        async def _store() -> None:
                            await self.storage.async_upsert_friend(pkt)
                            self.notify_listeners()

                        self.hass.async_create_task(_store())

                    self._friend_mqtt_unsub = await ha_mqtt.async_subscribe(self.hass, sub_topic, _on_mqtt_message)
            except Exception as err:
                _LOGGER.debug("EV Cockpit (%s): MQTT friends subscribe skipped (%s)", self.vehicle_name, err)

    async def _async_teardown_friends_sync(self) -> None:
        """Unregister friends webhook and MQTT listener cleanly on unload/reload."""
        if self._friend_webhook_registered_id:
            try:
                from homeassistant.components import webhook as ha_webhook

                ha_webhook.async_unregister(self.hass, self._friend_webhook_registered_id)
            except Exception:
                pass
            self._friend_webhook_registered_id = None
        if self._friend_mqtt_unsub is not None:
            try:
                self._friend_mqtt_unsub()
            except Exception:
                pass
            self._friend_mqtt_unsub = None

    async def _async_handle_friend_webhook(self, hass: HomeAssistant, webhook_id: str, request: Any) -> Any:
        """Handle incoming P2P friend stats POST on /api/webhook/<friend_webhook_id>."""
        from aiohttp import web

        try:
            body = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "invalid_json"}, status=400)

        if not isinstance(body, dict):
            return web.json_response({"ok": False, "error": "invalid_payload"}, status=400)

        if self.friend_share_secret:
            hdr_sec = str(request.headers.get("X-EV-Cockpit-Secret") or "").strip()
            body_sec = str(body.get("secret") or "").strip()
            if hdr_sec != self.friend_share_secret and body_sec != self.friend_share_secret:
                return web.json_response({"ok": False, "error": "forbidden"}, status=403)

        pkt = self._sanitize_friend_packet(body, source="webhook")
        if pkt is None:
            return web.json_response({"ok": False, "error": "invalid_packet"}, status=400)

        await self.storage.async_upsert_friend(pkt)
        self.notify_listeners()
        return web.json_response({"ok": True, "received": pkt["sender_id"]})

    async def async_publish_friend_stats(self, force: bool = False) -> dict[str, Any]:
        """Push tiny anonymized summary stats to configured friend webhooks and/or MQTT topic."""
        now_ts = dt_util.now().timestamp()
        if not force and (now_ts - self._friend_last_push_ts) < 120.0:
            return {"ok": True, "throttled": True, "packet": self.build_friend_stats_packet()}
        self._friend_last_push_ts = now_ts

        packet = self.build_friend_stats_packet()
        sent = 0
        failed = 0
        mqtt_published = False

        if self.friend_webhook_urls:
            session = async_get_clientsession(self.hass)
            headers: dict[str, str] = {"Content-Type": "application/json"}
            if self.friend_share_secret:
                headers["X-EV-Cockpit-Secret"] = self.friend_share_secret
            timeout = aiohttp.ClientTimeout(total=8)
            for url in self.friend_webhook_urls:
                try:
                    async with session.post(url, json=packet, headers=headers, timeout=timeout) as resp:
                        if 200 <= resp.status < 300:
                            sent += 1
                        else:
                            failed += 1
                            _LOGGER.debug("EV Cockpit friend webhook %s returned HTTP %s", url, resp.status)
                except Exception as err:
                    failed += 1
                    _LOGGER.debug("EV Cockpit friend webhook %s failed: %s", url, err)

        if self.friend_mqtt_enabled and self.friend_mqtt_topic:
            try:
                from homeassistant.components import mqtt as ha_mqtt

                if "mqtt" in self.hass.config.components:
                    pub_topic = f"{self.friend_mqtt_topic}/{packet['sender_id']}"
                    await ha_mqtt.async_publish(self.hass, pub_topic, json.dumps(packet), qos=0, retain=True)
                    mqtt_published = True
            except Exception as err:
                _LOGGER.debug("EV Cockpit friend MQTT publish failed: %s", err)

        self.storage.settings["friend_last_sync_at"] = dt_util.utcnow().isoformat()
        await self.storage.async_save()
        self.notify_listeners()
        return {
            "ok": True,
            "webhooks_sent": sent,
            "webhooks_failed": failed,
            "mqtt_published": mqtt_published,
            "packet": packet,
        }

    async def async_import_friend_packet(self, raw: Any) -> dict[str, Any]:
        """Import a manually shared friend JSON packet (zero-config peer exchange)."""
        pkt = self._sanitize_friend_packet(raw, source="manual")
        if pkt is None:
            return {"ok": False, "error": "invalid_packet", "friends_sync": self._build_friends_sync_payload()}
        await self.storage.async_upsert_friend(pkt)
        self.notify_listeners()
        return {"ok": True, "friend": pkt, "friends_sync": self._build_friends_sync_payload()}

    async def async_delete_friend(self, sender_id: str) -> dict[str, Any]:
        """Remove a friend entry by sender_id."""
        removed = await self.storage.async_delete_friend(sender_id)
        if removed:
            self.notify_listeners()
        return {"ok": removed, "friends_sync": self._build_friends_sync_payload()}

    def _build_friends_sync_payload(self) -> dict[str, Any]:
        sender_id, webhook_id, _ = self.storage.ensure_friend_identity()
        return {
            "enabled": bool(self.friends_enabled),
            "sender_id": sender_id,
            "webhook_id": webhook_id,
            "webhook_path": f"/api/webhook/{webhook_id}" if webhook_id else "",
            "webhook_targets_count": len(self.friend_webhook_urls),
            "mqtt_enabled": bool(self.friend_mqtt_enabled),
            "mqtt_topic": self.friend_mqtt_topic,
            "last_sync_at": str(self.storage.settings.get("friend_last_sync_at") or ""),
            "self_packet": self.build_friend_stats_packet(),
            "friends": self.storage.get_friends(),
        }
