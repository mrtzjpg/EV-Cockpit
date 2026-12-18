"""ICE fuel comparison and virtual battery cost ledger mixin."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.util import dt as dt_util

from ..const import (
    CO2_KG_PER_LITER_DIESEL,
    CO2_KG_PER_LITER_PETROL,
    COUNTRY_GRID_CO2_G_KWH,
    DEFAULT_AVG_PRICE,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_GRID_CO2_G_KWH,
    ISO3_TO_ISO2,
    LITERS_PER_US_GALLON,
)
from ..costs.ice_comparison import (
    async_backfill_fuel_prices,
    async_fetch_fuel_board_now,
    async_fetch_fuel_country_history,
    async_resolve_fuel_price_for_charge,
)
from ..logic.cost_ledger import (
    add_months_iso_str,
    build_charge_effective_tags_map,
    compute_active_monthly_abo_cost,
    compute_charge_abo_allocations,
    replay_virtual_battery_cost_ledger,
)
from ..logic.ice_math import (
    compute_ice_comparison_summary,
    lookup_history_price_for_date,
    parse_sensor_fuel_price_per_liter,
    parse_sensor_grid_co2_g_kwh,
    resolve_cached_fuel_price_per_liter,
    resolve_fuel_country,
    resolve_grid_co2_g_kwh,
)

_LOGGER = logging.getLogger(__name__)


class CostLedgerMixin:
    """ICE fuel comparison and virtual battery cost ledger mixin."""

    # ------------------------------------------------------------------
    # Per-Charge ICE (Petrol / Diesel) Fuel Price & Savings Engine
    # ------------------------------------------------------------------
    def _resolve_fuel_country(self, charge: dict[str, Any] | None = None) -> str:
        return resolve_fuel_country(
            charge,
            configured_country=self.ice_country_code,
            ha_country=str(getattr(self.hass.config, "country", "") or ""),
            iso3_to_iso2=ISO3_TO_ISO2,
        )

    def _get_fuel_price_cache(self) -> dict[str, Any]:
        raw = self.storage.settings.get("fuel_price_cache")
        if not isinstance(raw, dict):
            raw = {}
            self.storage.settings["fuel_price_cache"] = raw
        return raw

    def get_sensor_fuel_price_per_liter(self) -> float | None:
        if not self.ice_fuel_price_entity:
            return None
        st = self.hass.states.get(self.ice_fuel_price_entity)
        if not st:
            return None
        return parse_sensor_fuel_price_per_liter(
            st.state,
            str(st.attributes.get("unit_of_measurement") or ""),
            liters_per_us_gallon=LITERS_PER_US_GALLON,
        )

    def get_sensor_grid_co2_g_kwh(self) -> float | None:
        if not self.ice_co2_intensity_entity:
            return None
        st = self.hass.states.get(self.ice_co2_intensity_entity)
        if not st:
            return None
        return parse_sensor_grid_co2_g_kwh(
            st.state,
            str(st.attributes.get("unit_of_measurement") or ""),
        )

    def get_grid_co2_g_kwh(self, cc: str | None = None, is_today: bool = True) -> tuple[float, str]:
        """Resolve electricity grid CO2 intensity (g CO2/kWh) from optional HA sensor or country electricity mix."""
        country = (cc or self._resolve_fuel_country()).upper()
        return resolve_grid_co2_g_kwh(
            country,
            sensor_val=self.get_sensor_grid_co2_g_kwh() if is_today else None,
            is_today=is_today,
            country_grid_co2_map=COUNTRY_GRID_CO2_G_KWH,
            default_grid_co2=float(DEFAULT_GRID_CO2_G_KWH),
        )

    async def _async_fetch_fuel_board_now(self) -> dict[str, Any] | None:
        return await async_fetch_fuel_board_now(
            self.hass,
            self._get_fuel_price_cache(),
            vehicle_name=self.vehicle_name,
        )

    async def _async_fetch_fuel_country_history(self, cc: str) -> dict[str, Any] | None:
        return await async_fetch_fuel_country_history(
            self.hass,
            self._get_fuel_price_cache(),
            cc,
            vehicle_name=self.vehicle_name,
        )

    @staticmethod
    def _lookup_history_price_for_date(hist_entry: dict[str, Any] | None, fuel_type: str, target_date: str) -> float | None:
        return lookup_history_price_for_date(hist_entry, fuel_type, target_date)

    def get_cached_fuel_price_per_liter(self, cc: str | None = None, date_iso: str = "") -> tuple[float, str]:
        """Synchronously resolve best available fuel price per liter from sensor, cache, or fallback."""
        today_iso = dt_util.now().strftime("%Y-%m-%d")
        is_today = not date_iso or date_iso >= today_iso
        return resolve_cached_fuel_price_per_liter(
            self._get_fuel_price_cache(),
            country=(cc or self._resolve_fuel_country()).upper(),
            fuel_type=self.ice_fuel_type,
            currency_code=self.currency_code,
            fallback_price=self.ice_fuel_price_fallback,
            today_iso=today_iso,
            date_iso=date_iso,
            sensor_val=self.get_sensor_fuel_price_per_liter() if is_today else None,
        )

    async def async_resolve_fuel_price_for_charge(self, charge: dict[str, Any]) -> tuple[float, str, str]:
        """Fetch & attach the fuel price for a charging session's country and date."""
        today_iso = dt_util.now().strftime("%Y-%m-%d")
        date_iso = str(charge.get("date") or "")[:10]
        is_today = not date_iso or date_iso >= today_iso
        return await async_resolve_fuel_price_for_charge(
            self.hass,
            self._get_fuel_price_cache(),
            charge,
            country=self._resolve_fuel_country(charge),
            fuel_type=self.ice_fuel_type,
            currency_code=self.currency_code,
            fallback_price=self.ice_fuel_price_fallback,
            today_iso=today_iso,
            sensor_val=self.get_sensor_fuel_price_per_liter() if is_today else None,
            vehicle_name=self.vehicle_name,
        )

    async def _async_backfill_fuel_prices(self) -> None:
        """Warm today's country fuel price and backfill historical charge fuel prices in background."""
        try:
            changed = await async_backfill_fuel_prices(
                self.hass,
                self._get_fuel_price_cache(),
                self.storage.charges,
                resolve_country=self._resolve_fuel_country,
                resolve_charge_price=self.async_resolve_fuel_price_for_charge,
                fuel_type=self.ice_fuel_type,
                currency_code=self.currency_code,
                vehicle_name=self.vehicle_name,
            )
            if changed:
                await self.async_recompute_cost_ledger()
            else:
                await self.storage.async_save()
                self.notify_listeners()
        except asyncio.CancelledError:
            return
        except Exception:
            _LOGGER.debug("EV Cockpit (%s): background fuel price backfill skipped", self.vehicle_name, exc_info=True)

    def _compute_ice_comparison_summary(self) -> dict[str, Any]:
        cc = self._resolve_fuel_country()
        cur_price, cur_src = self.get_cached_fuel_price_per_liter(cc)
        cur_grid_co2, cur_grid_co2_src = self.get_grid_co2_g_kwh(cc, is_today=True)
        return compute_ice_comparison_summary(
            self.storage.charges,
            enabled=self.ice_comparison_enabled,
            show_co2=self.show_co2_savings,
            show_energy_equivalent=self.show_energy_equivalent,
            fuel_type=self.ice_fuel_type,
            consumption_l_100km=self.ice_consumption_l_100km,
            country=cc,
            current_price_per_liter=cur_price,
            current_price_source=cur_src,
            current_grid_co2_g_kwh=cur_grid_co2,
            current_grid_co2_source=cur_grid_co2_src,
            liters_per_us_gallon=LITERS_PER_US_GALLON,
        )

    # ------------------------------------------------------------------
    # Virtual Battery Cost Ledger (Moving-Average kWh Price + Abo Allocation)
    # ------------------------------------------------------------------
    @staticmethod
    def _add_months_iso_str(iso_date: str, months: int) -> str:
        return add_months_iso_str(iso_date, months)

    def compute_active_monthly_abo_cost(self, target_ym: str | None = None) -> float:
        """Compute recurring / month-specific subscription cost from persisted abos (survives restarts)."""
        return compute_active_monthly_abo_cost(
            self.storage.settings.get("abos"),
            fallback_monthly_abo=self.monthly_abo_cost or 0.0,
            today_iso=dt_util.now().strftime("%Y-%m-%d"),
            target_ym=target_ym,
        )

    def _build_charge_effective_tags_map(self) -> dict[str, set[str]]:
        """Return explicitly assigned lowercase tags per charge (no automatic tag inheritance)."""
        return build_charge_effective_tags_map(self.storage.charges)

    def _compute_charge_abo_allocations(self) -> dict[str, float]:
        """Allocate one-time and recurring charging subscriptions to matching charges by tag, provider, or active window."""
        return compute_charge_abo_allocations(
            self.storage.settings.get("abos"),
            self.storage.charges,
            today_iso=dt_util.now().strftime("%Y-%m-%d"),
        )

    def _recompute_cost_ledger(self) -> None:
        """Chronologically replay charges and trips to compute moving-average battery kWh price and exact trip costs."""
        learned_cons = max(8.0, float(self._get_learned_consumption_kwh_per_100km() or 18.0))
        avg_cons = max(6.0, float(self.compute_avg_consumption_kwh_per_100km(fallback=learned_cons)))
        co2_factor_l = CO2_KG_PER_LITER_DIESEL if self.ice_fuel_type == "diesel" else CO2_KG_PER_LITER_PETROL
        self._current_battery_price_eur_kwh = replay_virtual_battery_cost_ledger(
            self.storage.charges,
            self.storage.trips,
            abos=self.storage.settings.get("abos"),
            battery_capacity_kwh=self.battery_capacity_kwh or DEFAULT_BATTERY_CAPACITY,
            fallback_price=self.avg_price_per_kwh or DEFAULT_AVG_PRICE,
            learned_cons_kwh_100=learned_cons,
            avg_cons_kwh_100=avg_cons,
            today_iso=dt_util.now().strftime("%Y-%m-%d"),
            ice_consumption_l_100km=self.ice_consumption_l_100km,
            ice_fuel_type=self.ice_fuel_type,
            home_green_electricity=self.home_green_electricity,
            co2_kg_per_liter=co2_factor_l,
            country_grid_co2_map=COUNTRY_GRID_CO2_G_KWH,
            resolve_fuel_country=self._resolve_fuel_country,
            get_cached_fuel_price=self.get_cached_fuel_price_per_liter,
            get_grid_co2=self.get_grid_co2_g_kwh,
        )
        self._recompute_all_efficiency_scores()

    async def async_recompute_cost_ledger(self) -> None:
        self._recompute_cost_ledger()
        await self.storage.async_save()
        self.notify_listeners()
