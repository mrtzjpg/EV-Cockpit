"""Constants and metadata for EV Cockpit."""
from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "ev_cockpit"
VERSION = "0.15.5"
DATA_SCHEMA_VERSION = 5
# Bump CALC_ENGINE_VERSION, TRIP_NAMING_VERSION, or CHARGE_NAMING_VERSION whenever
# an update changes calculation or naming logic so existing history updates once automatically on startup.
CALC_ENGINE_VERSION = 24
TRIP_NAMING_VERSION = 3
CHARGE_NAMING_VERSION = 8
FRONTEND_CACHE_BUST = "0.15.5"
STORAGE_VERSION = 1

FRONTEND_URL_BASE = "/ev_cockpit"
FRONTEND_JS_FILENAME = "ev-hero-card.js"
FRONTEND_JS_URL = f"{FRONTEND_URL_BASE}/{FRONTEND_JS_FILENAME}"
FRONTEND_ADMIN_JS_FILENAME = "ev-admin-card.js"
FRONTEND_ADMIN_JS_URL = f"{FRONTEND_URL_BASE}/{FRONTEND_ADMIN_JS_FILENAME}"
FRONTEND_VENDOR_URL = f"{FRONTEND_URL_BASE}/vendor"

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.TIME,
    Platform.SELECT,
]

# Entry config keys
CONF_VEHICLE_DEVICE_ID = "vehicle_device_id"
CONF_VEHICLE_NAME = "name"
CONF_BATTERY_CAPACITY = "battery_capacity_kwh"
CONF_AVG_PRICE = "avg_price_per_kwh"
CONF_MONTHLY_ABO = "monthly_abo_cost"
CONF_DYNAMIC_POLLING = "dynamic_charge_polling"
CONF_DC_POLL_INTERVAL = "dc_poll_interval"
CONF_AC_POLL_INTERVAL = "ac_poll_interval"
CONF_DRIVING_POLLING = "driving_polling"
CONF_DRIVING_POLL_INTERVAL = "driving_poll_interval"
CONF_ACTIVE_DRIVE_REFRESH = "active_drive_refresh"
CONF_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL = "active_drive_refresh_min_interval"
CONF_SENSORS = "sensors"
CONF_RESCAN_SENSORS = "rescan_sensors"

# Optional ABRP Telemetry keys
CONF_ABRP_ENABLED = "abrp_enabled"
CONF_ABRP_TOKEN = "abrp_token"
CONF_ABRP_API_KEY = "abrp_api_key"
CONF_ABRP_INTERVAL = "abrp_interval"
CONF_AC_CHARGING_LOSS_PCT = "ac_charging_loss_pct"
CONF_DC_CHARGING_LOSS_PCT = "dc_charging_loss_pct"
CONF_LOW_BATTERY_GUARD = "low_battery_climate_guard"
CONF_LOW_BATTERY_GUARD_SOC = "low_battery_climate_guard_soc"

# Optional Evening Weather Check & Morning Preconditioning keys
CONF_EVENING_PROMPT_ENABLED = "evening_prompt_enabled"
CONF_EVENING_PROMPT_TIME = "evening_prompt_time"
CONF_WEATHER_ENTITY = "weather_entity"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_FROST_THRESHOLD = "frost_temp_threshold"
CONF_CLIMATE_LEAD_MINUTES = "climate_lead_minutes"
CONF_NOTIFICATION_URL = "notification_url"

# Optional Live Charging Notification & Power-Drop / DC-Corridor Alert keys
CONF_LIVE_CHARGE_NOTIFY = "live_charge_notify"
CONF_LIVE_CLIMATE_NOTIFY = "live_climate_notify"
CONF_CHARGE_COMPLETE_NOTIFY = "charge_complete_notify"
CONF_CHARGE_NOTIFY_TARGET_SOC = "charge_notify_target_soc"
CONF_AC_POWER_DROP_ALERT = "ac_power_drop_alert"
CONF_AC_POWER_DROP_PCT = "ac_power_drop_pct"
CONF_DC_CORRIDOR_ALERT = "dc_corridor_alert"
CONF_DC_CORRIDOR_PCT = "dc_corridor_pct"
CONF_UNLOCKED_ALERT = "unlocked_alert"
CONF_UNLOCKED_ALERT_MINUTES = "unlocked_alert_minutes"
CONF_WRAPPED_NOTIFY = "wrapped_notify"
CONF_WINDOW_RAIN_ALERT = "window_rain_alert"
CONF_CHARGE_LIMIT_DEBOUNCE_SEC = "charge_limit_debounce_sec"

# Optional Vehicle Profile, 1-100 Efficiency Score & Winter Tire Calibration keys
CONF_VEHICLE_PROFILE = "vehicle_profile_id"
CONF_VEHICLE_HAS_HEAT_PUMP = "vehicle_has_heat_pump"
CONF_REF_URBAN_KWH_100 = "ref_urban_kwh_100"
CONF_REF_RURAL_KWH_100 = "ref_rural_kwh_100"
CONF_REF_MOTORWAY_KWH_100 = "ref_motorway_kwh_100"
CONF_WINTER_TIRE_PENALTY_PCT = "winter_tire_penalty_pct"
CONF_WINTER_TIRE_AUTO_CAL = "winter_tire_auto_calibrate"
CONF_SCORE_CALIBRATION = "score_calibration_factor"

# Optional Dynamic Home Tariff & Wallbox Meter keys (car-, wallbox- & provider-agnostic)
CONF_HOME_TARIFF_ENTITY = "home_tariff_entity"
CONF_HOME_TARIFF_SURCHARGE = "home_tariff_surcharge"
CONF_HOME_WALLBOX_DEVICE_ID = "home_wallbox_device_id"
CONF_HOME_WALLBOX_POWER_ENTITY = "home_wallbox_power_entity"
CONF_HOME_WALLBOX_ENERGY_ENTITY = "home_wallbox_energy_entity"
CONF_HOME_WALLBOX_SESSION_ENERGY_ENTITY = "home_wallbox_session_energy_entity"
CONF_HOME_WALLBOX_STATUS_ENTITY = "home_wallbox_status_entity"
CONF_HOME_WALLBOX_CONNECTED_ENTITY = "home_wallbox_connected_entity"
CONF_HOME_WALLBOX_TRUST_PLUG = "home_wallbox_trust_plug"
CONF_HOME_SOLAR_SHARE_ENTITY = "home_solar_share_entity"
CONF_HOME_ZONE_ENTITY = "home_zone_entity"
CONF_HOME_SMART_CHARGE = "home_smart_charge_enabled"

# Optional EVCC (ha-evcc / MQTT) Loadpoint integration keys
CONF_EVCC_DEVICE_ID = "evcc_loadpoint_device_id"
CONF_EVCC_VEHICLE_MATCH = "evcc_vehicle_match"
CONF_EVCC_MODE_ENTITY = "evcc_mode_entity"
CONF_EVCC_SOLAR_PCT_ENTITY = "evcc_solar_pct_entity"
CONF_EVCC_SESSION_ENERGY_ENTITY = "evcc_session_energy_entity"
CONF_EVCC_SESSION_PRICE_ENTITY = "evcc_session_price_entity"
CONF_EVCC_LIMIT_SOC_ENTITY = "evcc_limit_soc_entity"
CONF_EVCC_VEHICLE_NAME_ENTITY = "evcc_vehicle_name_entity"

# Optional ICE (Petrol/Diesel) Fuel & CO2 Comparison keys
CONF_ICE_COMPARISON_ENABLED = "ice_comparison_enabled"
CONF_SHOW_CO2_SAVINGS = "show_co2_savings"
CONF_SHOW_ENERGY_EQUIVALENT = "show_energy_equivalent"
CONF_ICE_FUEL_TYPE = "ice_fuel_type"
CONF_ICE_CONSUMPTION = "ice_consumption_l_100km"
CONF_ICE_FUEL_PRICE_ENTITY = "ice_fuel_price_entity"
CONF_ICE_FUEL_PRICE_FALLBACK = "ice_fuel_price_fallback"
CONF_ICE_COUNTRY_CODE = "ice_country_code"
CONF_ICE_CO2_INTENSITY_ENTITY = "ice_co2_intensity_entity"
CONF_HOME_GREEN_ELECTRICITY = "home_green_electricity"

# Optional Hybrid Smartphone GPS Tracking & Sub-Odometer Calibration keys
CONF_PHONE_TRACKERS = "phone_tracker_entities"
CONF_PHONE_BT_SENSORS = "phone_bt_sensors"
CONF_VEHICLE_BT_MATCH = "vehicle_bt_match"
CONF_SUB_ODOMETER_ENABLED = "sub_odometer_enabled"
CONF_OSRM_MAP_MATCHING = "osrm_map_matching"
CONF_VEHICLE_WEIGHT_KG = "vehicle_weight_kg"
CONF_DC_BASE_AVG_KW = "dc_base_avg_kw"
CONF_HERE_API_KEY = "here_api_key"
CONF_HERE_MONTHLY_LIMIT = "here_monthly_limit"
CONF_CARTO_API_KEY = "carto_api_key"

# Optional Peer-to-Peer Friends Comparison (Webhook / MQTT) keys
CONF_FRIENDS_ENABLED = "friends_enabled"
CONF_FRIEND_NICKNAME = "friend_nickname"
CONF_FRIEND_VEHICLE_LABEL = "friend_vehicle_label"
CONF_FRIEND_SHARE_SECRET = "friend_share_secret"
CONF_FRIEND_WEBHOOK_URLS = "friend_webhook_urls"
CONF_FRIEND_MQTT_ENABLED = "friend_mqtt_enabled"
CONF_FRIEND_MQTT_TOPIC = "friend_mqtt_topic"

DEFAULT_BATTERY_CAPACITY = 77.0
DEFAULT_AVG_PRICE = 0.49
DEFAULT_MONTHLY_ABO = 0.0
DEFAULT_DYNAMIC_POLLING = True
DEFAULT_DC_POLL_INTERVAL = 30
DEFAULT_AC_POLL_INTERVAL = 300
DEFAULT_DRIVING_POLLING = True
DEFAULT_DRIVING_POLL_INTERVAL = 300
DEFAULT_ACTIVE_DRIVE_REFRESH = False
DEFAULT_ACTIVE_DRIVE_REFRESH_MIN_INTERVAL = 180

DEFAULT_ABRP_ENABLED = False
DEFAULT_ABRP_API_KEY = "32b2162f-9599-4647-8139-66e9f9528370"
DEFAULT_ABRP_INTERVAL = 300

DEFAULT_EVENING_PROMPT_ENABLED = False
DEFAULT_EVENING_PROMPT_TIME = "20:30:00"
DEFAULT_FROST_THRESHOLD = 3.0
DEFAULT_CLIMATE_LEAD_MINUTES = 30
DEFAULT_LOW_BATTERY_GUARD = False
DEFAULT_LOW_BATTERY_GUARD_SOC = 11
DEFAULT_AC_CHARGING_LOSS_PCT = 10.0
DEFAULT_DC_CHARGING_LOSS_PCT = 5.0
DEFAULT_NOTIFICATION_URL = ""

DEFAULT_LIVE_CHARGE_NOTIFY = False
DEFAULT_LIVE_CLIMATE_NOTIFY = False
DEFAULT_CHARGE_COMPLETE_NOTIFY = False
DEFAULT_CHARGE_NOTIFY_TARGET_SOC = 80
DEFAULT_AC_POWER_DROP_ALERT = False
DEFAULT_AC_POWER_DROP_PCT = 25
DEFAULT_DC_CORRIDOR_ALERT = False
DEFAULT_DC_CORRIDOR_PCT = 20
DEFAULT_UNLOCKED_ALERT = True
DEFAULT_UNLOCKED_ALERT_MINUTES = 5
DEFAULT_WRAPPED_NOTIFY = True
DEFAULT_WINDOW_RAIN_ALERT = True
DEFAULT_CHARGE_LIMIT_DEBOUNCE_SEC = 5

DEFAULT_VEHICLE_PROFILE = "custom"
DEFAULT_VEHICLE_HAS_HEAT_PUMP = True
DEFAULT_REF_URBAN_KWH_100 = 14.7
DEFAULT_REF_RURAL_KWH_100 = 16.7
DEFAULT_REF_MOTORWAY_KWH_100 = 23.1
DEFAULT_WINTER_TIRE_PENALTY_PCT = 6.0
DEFAULT_WINTER_TIRE_AUTO_CAL = False
DEFAULT_SCORE_CALIBRATION = 1.0

OPEN_METEO_WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

DEFAULT_HOME_TARIFF_ENTITY = ""
DEFAULT_HOME_TARIFF_SURCHARGE = 0.0
DEFAULT_HOME_WALLBOX_DEVICE_ID = ""
DEFAULT_HOME_WALLBOX_POWER_ENTITY = ""
DEFAULT_HOME_WALLBOX_ENERGY_ENTITY = ""
DEFAULT_HOME_WALLBOX_SESSION_ENERGY_ENTITY = ""
DEFAULT_HOME_WALLBOX_STATUS_ENTITY = ""
DEFAULT_HOME_WALLBOX_CONNECTED_ENTITY = ""
DEFAULT_HOME_WALLBOX_TRUST_PLUG = False
DEFAULT_HOME_SOLAR_SHARE_ENTITY = ""
DEFAULT_HOME_ZONE_ENTITY = "zone.home"
DEFAULT_HOME_SMART_CHARGE = False

DEFAULT_EVCC_DEVICE_ID = ""
DEFAULT_EVCC_VEHICLE_MATCH = ""

DEFAULT_ICE_COMPARISON_ENABLED = True
DEFAULT_SHOW_CO2_SAVINGS = True
DEFAULT_SHOW_ENERGY_EQUIVALENT = True
DEFAULT_ICE_FUEL_TYPE = "petrol"
DEFAULT_ICE_CONSUMPTION = 7.5
DEFAULT_ICE_FUEL_PRICE_ENTITY = ""
DEFAULT_ICE_FUEL_PRICE_FALLBACK = 1.75
DEFAULT_ICE_COUNTRY_CODE = ""
DEFAULT_ICE_CO2_INTENSITY_ENTITY = ""
DEFAULT_HOME_GREEN_ELECTRICITY = False

DEFAULT_VEHICLE_BT_MATCH = ""
DEFAULT_SUB_ODOMETER_ENABLED = True
DEFAULT_OSRM_MAP_MATCHING = True
DEFAULT_VEHICLE_WEIGHT_KG = 2100.0
DEFAULT_DC_BASE_AVG_KW = 95.0
DEFAULT_HERE_API_KEY = ""
DEFAULT_HERE_MONTHLY_LIMIT = 2000
DEFAULT_CARTO_API_KEY = ""

DEFAULT_FRIENDS_ENABLED = False
DEFAULT_FRIEND_MQTT_ENABLED = False
DEFAULT_FRIEND_MQTT_TOPIC = "ev_cockpit/friends"

OPEN_METEO_ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
HERE_ISOLINE_URL = "https://isoline.router.hereapi.com/v8/isolines"

FUEL_PRICES_EU_BOARD_URL = "https://www.fuel-prices.eu/live/board_now.php"
FUEL_PRICES_EU_HISTORY_URL = "https://www.fuel-prices.eu/lang/api/country-history.php"
LITERS_PER_US_GALLON = 3.785411784
ENERGY_KWH_PER_LITER_PETROL = 8.5
ENERGY_KWH_PER_LITER_DIESEL = 9.8
CO2_KG_PER_LITER_PETROL = 2.37
CO2_KG_PER_LITER_DIESEL = 2.65
DEFAULT_GRID_CO2_G_KWH = 250.0

# Average electricity grid carbon intensity by country (g CO2 / kWh; UBA 2025 & Ember 2024/2025)
COUNTRY_GRID_CO2_G_KWH: dict[str, float] = {
    "DE": 344.0, "AT": 110.0, "CH": 35.0, "FR": 35.0, "GB": 165.0,
    "ES": 140.0, "IT": 285.0, "NL": 230.0, "BE": 130.0, "LU": 150.0,
    "DK": 115.0, "SE": 35.0, "NO": 25.0, "FI": 55.0, "IS": 20.0,
    "PL": 595.0, "CZ": 385.0, "SK": 120.0, "HU": 215.0, "HR": 175.0,
    "SI": 205.0, "PT": 130.0, "IE": 260.0, "GR": 280.0, "RO": 240.0,
    "BG": 310.0, "EE": 340.0, "LV": 115.0, "LT": 125.0, "MT": 360.0,
    "CY": 560.0, "AD": 80.0, "US": 370.0, "CA": 115.0, "AU": 490.0,
    "NZ": 95.0,
}

ISO3_TO_ISO2: dict[str, str] = {
    "DEU": "DE", "AUT": "AT", "CHE": "CH", "FRA": "FR", "GBR": "GB",
    "ESP": "ES", "ITA": "IT", "NLD": "NL", "BEL": "BE", "LUX": "LU",
    "DNK": "DK", "SWE": "SE", "NOR": "NO", "FIN": "FI", "POL": "PL",
    "CZE": "CZ", "SVK": "SK", "HUN": "HU", "HRV": "HR", "SVN": "SI",
    "PRT": "PT", "IRL": "IE", "GRC": "GR", "ROU": "RO", "BGR": "BG",
    "EST": "EE", "LVA": "LV", "LTU": "LT", "MLT": "MT", "CYP": "CY",
    "ISL": "IS", "AND": "AD", "USA": "US", "CAN": "CA", "AUS": "AU",
    "NZL": "NZ",
}

ABRP_TELEMETRY_URL = "https://api.iternio.com/1/tlm/send"

PRECIP_CONDITIONS = {
    "rainy", "pouring", "snowy", "snowy-rainy", "hail", "lightning-rainy", "sleet",
}

# Sensor mapping keys (1:1 aligned with ev-hero-card.js)
SENSOR_SOC = "soc_entity"
SENSOR_RANGE = "range_entity"
SENSOR_ODOMETER = "odometer_entity"
SENSOR_IGNITION = "ignition_entity"
SENSOR_LOCATION = "location_entity"
SENSOR_CHARGING = "charging_entity"
SENSOR_PLUG = "plug_entity"
SENSOR_POWER = "power_entity"
SENSOR_CHARGE_LOG = "charge_log_entity"
SENSOR_CHARGE_LIMIT = "charge_limit_entity"
SENSOR_CHARGE_SWITCH = "charge_switch_entity"
SENSOR_CHARGE_PAUSE = "charge_pause_entity"
SENSOR_CHARGE_REDUCED = "charge_reduced_entity"
SENSOR_CLIMATE = "climate_entity"
SENSOR_CLIMATE_STATUS = "climate_status_entity"
SENSOR_CLIMATE_REMAINING = "climate_remaining_entity"
SENSOR_CLIMATE_TEMP = "climate_temp_entity"
SENSOR_DEFROST_FRONT = "defrost_front_entity"
SENSOR_DEFROST_REAR = "defrost_rear_entity"
SENSOR_SEAT_LEFT = "seat_left_entity"
SENSOR_SEAT_RIGHT = "seat_right_entity"
SENSOR_LOCK = "lock_entity"
SENSOR_REFRESH = "refresh_entity"
SENSOR_REMOTE_REFRESH = "remote_refresh_entity"
SENSOR_IMAGE = "image_entity"

# V2L / V2X (Vehicle-to-Load / Home / Grid) & Battery Cycles keys
SENSOR_V2X_STATUS = "v2x_status_entity"
SENSOR_V2X_POWER = "v2x_power_entity"
SENSOR_V2X_ENERGY = "v2x_energy_entity"
SENSOR_V2X_LIMIT = "v2x_limit_entity"
SENSOR_BATTERY_CYCLES = "battery_cycles_entity"
SENSOR_OUTDOOR_TEMP = "outdoor_temp_entity"
CONF_V2X_INVERT_POWER = "v2x_invert_power"
CONF_V2X_EFFICIENCY = "v2x_efficiency_pct"
CONF_V2X_GRID_PRICE = "v2x_grid_price_per_kwh"

DEFAULT_V2X_INVERT_POWER = False
DEFAULT_V2X_EFFICIENCY = 88.0
DEFAULT_V2X_GRID_PRICE = 0.32

SENSOR_KEYS: tuple[str, ...] = (
    SENSOR_SOC,
    SENSOR_RANGE,
    SENSOR_ODOMETER,
    SENSOR_IGNITION,
    SENSOR_LOCATION,
    SENSOR_CHARGING,
    SENSOR_PLUG,
    SENSOR_POWER,
    SENSOR_CHARGE_LOG,
    SENSOR_CHARGE_LIMIT,
    SENSOR_CHARGE_SWITCH,
    SENSOR_CHARGE_PAUSE,
    SENSOR_CHARGE_REDUCED,
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_STATUS,
    SENSOR_CLIMATE_REMAINING,
    SENSOR_CLIMATE_TEMP,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_LOCK,
    SENSOR_REFRESH,
    SENSOR_REMOTE_REFRESH,
    SENSOR_IMAGE,
    SENSOR_V2X_STATUS,
    SENSOR_V2X_POWER,
    SENSOR_V2X_ENERGY,
    SENSOR_V2X_LIMIT,
    SENSOR_BATTERY_CYCLES,
    SENSOR_OUTDOOR_TEMP,
)

# Metadata for Config Flow selectors & discovery summaries
SENSOR_META: dict[str, dict] = {
    SENSOR_SOC: {
        "label_de": "Akkustand (SoC)",
        "label_en": "Battery State of Charge (SoC)",
        "domains": ["sensor"],
        "effect_de": "Akku-Kachel & Ladekurven",
        "effect_en": "Battery tile & charging curves",
    },
    SENSOR_RANGE: {
        "label_de": "Reichweite",
        "label_en": "Range",
        "domains": ["sensor"],
        "effect_de": "Reichweitenanzeige",
        "effect_en": "Range display",
    },
    SENSOR_ODOMETER: {
        "label_de": "Kilometerstand",
        "label_en": "Odometer",
        "domains": ["sensor"],
        "effect_de": "Fahrtenbuch & Verbrauch",
        "effect_en": "Trip log & consumption",
    },
    SENSOR_IGNITION: {
        "label_de": "Zündungsstatus",
        "label_en": "Ignition / Driving State",
        "domains": ["sensor", "binary_sensor"],
        "effect_de": "Exakte Fahrtentrennung (Fallback: 20-Min-Pause)",
        "effect_en": "Exact trip detection (fallback: 20 min idle)",
    },
    SENSOR_LOCATION: {
        "label_de": "Standort / GPS-Tracker",
        "label_en": "Location / GPS Tracker",
        "domains": ["device_tracker", "sensor"],
        "effect_de": "Standort-Kachel & Routenkarte",
        "effect_en": "Location tile & trip map",
    },
    SENSOR_CHARGING: {
        "label_de": "Ladestatus",
        "label_en": "Charging Status",
        "domains": ["sensor", "binary_sensor"],
        "effect_de": "Live-Ladestatus, Ladeleistung-Attribut & AC/DC-Intervall",
        "effect_en": "Live charging status, power attribute & AC/DC polling",
    },
    SENSOR_PLUG: {
        "label_de": "Steckerstatus",
        "label_en": "Plug Status",
        "domains": ["sensor", "binary_sensor"],
        "effect_de": "Angesteckt-Anzeige",
        "effect_en": "Plugged-in indicator",
    },
    SENSOR_POWER: {
        "label_de": "Ladeleistung (separater kW/W-Sensor)",
        "label_en": "Charging Power (separate kW/W sensor)",
        "domains": ["sensor"],
        "effect_de": "Live-kW & exakte Ladekurven (optional, falls im Ladestatus-Attribut enthalten)",
        "effect_en": "Live kW & exact curves (optional if provided via charging status attribute)",
    },
    SENSOR_CHARGE_LOG: {
        "label_de": "Letzter Ladevorgang / Energie-Log",
        "label_en": "Last Charging Session / Energy Transfer Log",
        "domains": ["sensor"],
        "effect_de": "Exakte geladene kWh, Dauer, DC/AC-Typ & Stationsadresse",
        "effect_en": "Exact charged kWh, duration, DC/AC type & station address",
    },
    SENSOR_CHARGE_LIMIT: {
        "label_de": "Fahrzeug-Ladelimit (nativ)",
        "label_en": "Native Vehicle Charge Limit",
        "domains": ["number", "input_number", "sensor"],
        "effect_de": "Fahrzeug-Ladelimit (optional: EV Cockpit erstellt sonst eigenes HA-Ladelimit)",
        "effect_en": "Native limit (optional: EV Cockpit creates HA charge limit otherwise)",
    },
    SENSOR_CHARGE_SWITCH: {
        "label_de": "Laden Start / Schalter",
        "label_en": "Charge Start / Switch",
        "domains": ["switch", "button", "input_boolean", "script"],
        "effect_de": "Laden starten & AC-Abfahrts-Timer",
        "effect_en": "Start charging & departure schedule",
    },
    SENSOR_CHARGE_PAUSE: {
        "label_de": "Laden Pause / Stopp (Button)",
        "label_en": "Charge Pause / Stop (Button)",
        "domains": ["button", "switch", "script"],
        "effect_de": "Laden pausieren & automatisches HA-Ladelimit",
        "effect_en": "Pause charging & automatic HA charge limit",
    },
    SENSOR_CHARGE_REDUCED: {
        "label_de": "Reduzierter AC-Ladestrom (5,5 kW)",
        "label_en": "Reduced AC Charging Current (5.5 kW)",
        "domains": ["switch", "select", "number"],
        "effect_de": "AC-Ladeleistung auf ~5,5 kW drosseln (Standzeit an öffentlicher Säule strecken)",
        "effect_en": "Throttle AC charging to ~5.5 kW (stretch public AC session duration)",
    },
    SENSOR_CLIMATE: {
        "label_de": "Klima-Steuerung",
        "label_en": "Climate Control",
        "domains": ["climate", "switch", "button", "input_boolean", "script"],
        "effect_de": "Klima-Kachel, Abfahrts-Timer & Camping-Modus",
        "effect_en": "Climate tile, departure timer & Camping Mode",
    },
    SENSOR_CLIMATE_STATUS: {
        "label_de": "Klima-Status-Sensor (optional)",
        "label_en": "Climate Status Sensor (optional)",
        "domains": ["sensor", "binary_sensor"],
        "effect_de": "Exakte Erkennung aktiver Standklima-/Fernstart-Vorgänge (live & rückwirkend)",
        "effect_en": "Exact active preconditioning/remote-start detection (live & retroactive)",
    },
    SENSOR_CLIMATE_REMAINING: {
        "label_de": "Klima-Restzeit-Sensor (optional)",
        "label_en": "Climate Remaining Time Sensor (optional)",
        "domains": ["sensor"],
        "effect_de": "Zeigt Restlaufzeit & steuert automatischen Neustart im Camping-/Laufzeit-Modus",
        "effect_en": "Shows remaining runtime & drives smart auto-restart in Camping/Runtime mode",
    },
    SENSOR_CLIMATE_TEMP: {
        "label_de": "Zieltemperatur",
        "label_en": "Target Temperature",
        "domains": ["number", "input_number"],
        "effect_de": "Temperaturregler im Klima-Sheet",
        "effect_en": "Temperature control in climate sheet",
    },
    SENSOR_DEFROST_FRONT: {
        "label_de": "Frontscheibenheizung",
        "label_en": "Front Defrost",
        "domains": ["switch", "button", "input_boolean", "script"],
        "effect_de": "Button Frontscheibe",
        "effect_en": "Front defrost button",
    },
    SENSOR_DEFROST_REAR: {
        "label_de": "Heckscheibenheizung",
        "label_en": "Rear Defrost",
        "domains": ["switch", "button", "input_boolean", "script"],
        "effect_de": "Button Heckscheibe",
        "effect_en": "Rear defrost button",
    },
    SENSOR_SEAT_LEFT: {
        "label_de": "Sitzheizung vorne links",
        "label_en": "Front Left Seat Heater",
        "domains": ["select", "switch", "number", "input_select", "input_boolean", "input_number", "button"],
        "effect_de": "Button Sitz links",
        "effect_en": "Left seat heater button",
    },
    SENSOR_SEAT_RIGHT: {
        "label_de": "Sitzheizung vorne rechts",
        "label_en": "Front Right Seat Heater",
        "domains": ["select", "switch", "number", "input_select", "input_boolean", "input_number", "button"],
        "effect_de": "Button Sitz rechts",
        "effect_en": "Right seat heater button",
    },
    SENSOR_LOCK: {
        "label_de": "Türverriegelung / Schloss",
        "label_en": "Door Lock Status",
        "domains": ["lock", "binary_sensor", "sensor"],
        "effect_de": "Schloss-Symbol auf der Karte (abgeschlossen / offen)",
        "effect_en": "Lock status icon directly on the card",
    },
    SENSOR_REFRESH: {
        "label_de": "Fahrzeug aktualisieren (Button)",
        "label_en": "Vehicle Refresh Button",
        "domains": ["button", "script"],
        "effect_de": "Aktives Polling beim Tippen auf Datenstand",
        "effect_en": "Active poll on status pill tap",
    },
    SENSOR_REMOTE_REFRESH: {
        "label_de": "Remote-Sync / Fahrzeug aufwecken (Button)",
        "label_en": "Remote Sync / Wake Vehicle (Button)",
        "domains": ["button", "script"],
        "effect_de": "Gezielter Fahrzeug-Abruf beim Edge-Seeking & Fahrtende",
        "effect_en": "Targeted vehicle wake-poll on edge-seeking & trip end",
    },
    SENSOR_IMAGE: {
        "label_de": "Fahrzeugbild",
        "label_en": "Vehicle Image",
        "domains": ["image", "camera"],
        "effect_de": "Dynamisches Autobild",
        "effect_en": "Dynamic vehicle image",
    },
    SENSOR_V2X_STATUS: {
        "label_de": "V2L / V2X Entladestatus",
        "label_en": "V2L / V2X Discharge Status",
        "domains": ["sensor", "binary_sensor"],
        "effect_de": "V2L/V2X-Reiter im Akku-Pop-up & Entlade-Sessions",
        "effect_en": "V2L/V2X tab in battery modal & discharge sessions",
    },
    SENSOR_V2X_POWER: {
        "label_de": "V2L / V2X Entladeleistung",
        "label_en": "V2L / V2X Discharge Power",
        "domains": ["sensor"],
        "effect_de": "Live-Entladeleistung & Restlaufzeit bis V2L-Limit",
        "effect_en": "Live discharge power & runtime to V2L cutoff",
    },
    SENSOR_V2X_ENERGY: {
        "label_de": "V2L / V2X Entladeenergie (Zähler)",
        "label_en": "V2L / V2X Discharge Energy Counter",
        "domains": ["sensor"],
        "effect_de": "Exakte kWh-Erfassung für V2L/V2X-Sessions",
        "effect_en": "Exact kWh tracking for V2L/V2X sessions",
    },
    SENSOR_V2X_LIMIT: {
        "label_de": "V2L / V2X Mindest-SoC-Limit",
        "label_en": "V2L / V2X Minimum SoC Limit",
        "domains": ["number", "input_number", "sensor"],
        "effect_de": "Berechnet verbleibende Energie & Laufzeit bis Limit",
        "effect_en": "Calculates remaining energy & runtime to cutoff",
    },
    SENSOR_BATTERY_CYCLES: {
        "label_de": "Akkuzyklen (Fahrzeug-Sensor)",
        "label_en": "Battery Cycles (Vehicle Sensor)",
        "domains": ["sensor"],
        "effect_de": "Direkter Zyklenwert (sonst fortlaufend aus geladenen kWh berechnet)",
        "effect_en": "Direct cycle count (otherwise calculated from charged kWh)",
    },
    SENSOR_OUTDOOR_TEMP: {
        "label_de": "Außentemperatur am Fahrzeug",
        "label_en": "Vehicle Outdoor Temperature",
        "domains": ["sensor"],
        "effect_de": "Exakte Außentemperatur für Effizienz-Score (sonst Open-Meteo am GPS-Standort)",
        "effect_en": "Exact outdoor temperature for Efficiency Score (fallback: Open-Meteo at vehicle GPS)",
    },
}

CHARGING_STATES = {
    "charging", "fast_charging", "dc_charging", "ac_charging",
    "in_progress", "in progress",
    "on", "true", "active", "1",
}

PLUGGED_STATES = {
    "connected", "plugged", "plugged in", "plugged_in",
    "on", "true", "1", "ready", "complete", "paused", "notready", "wait",
}

IGNITION_ON_STATES = {
    "on", "run", "running", "start", "driving", "active",
    "ready", "true", "1", "ignition_on", "ein", "an",
}

IGNITION_OFF_STATES = {
    "off", "key_out", "key_in", "accessory", "acc", "parked",
    "inactive", "false", "0", "ignition_off", "aus",
}

CLIMATE_ACTIVE_STATES = {
    "on", "heat", "cool", "heat_cool", "auto", "fan_only",
    "dry", "active", "running", "true", "1",
    "heating", "cooling", "ventilation", "preconditioning",
    "manual", "comfort", "auxiliary_heating", "remote_start",
}

CLIMATE_OFF_STATES = {
    "off", "idle", "inactive", "false", "0", "aus", "none",
}


KM_PER_MILE = 1.609344

CURRENCY_SYMBOLS: dict[str, str] = {
    "EUR": "€",
    "USD": "$",
    "GBP": "£",
    "CHF": "CHF",
    "CAD": "CA$",
    "AUD": "A$",
    "NZD": "NZ$",
    "SEK": "kr",
    "NOK": "kr",
    "DKK": "kr",
    "PLN": "zł",
    "CZK": "Kč",
    "JPY": "¥",
}


def get_currency_symbol(currency_code: str | None) -> str:
    code = str(currency_code or "EUR").strip().upper()
    return CURRENCY_SYMBOLS.get(code, code or "€")
