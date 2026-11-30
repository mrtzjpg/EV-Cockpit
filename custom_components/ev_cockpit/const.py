"""Constants and metadata for EV Cockpit."""
from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "ev_cockpit"
VERSION = "0.5.1"
DATA_SCHEMA_VERSION = 3
CALC_ENGINE_VERSION = 7
FRONTEND_CACHE_BUST = "0.5.1"
STORAGE_VERSION = 1

FRONTEND_URL_BASE = "/ev_cockpit"
FRONTEND_JS_FILENAME = "ev-hero-card.js"
FRONTEND_JS_URL = f"{FRONTEND_URL_BASE}/{FRONTEND_JS_FILENAME}"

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
CONF_SENSORS = "sensors"
CONF_RESCAN_SENSORS = "rescan_sensors"

# Optional ABRP Telemetry keys
CONF_ABRP_ENABLED = "abrp_enabled"
CONF_ABRP_TOKEN = "abrp_token"
CONF_ABRP_API_KEY = "abrp_api_key"
CONF_ABRP_INTERVAL = "abrp_interval"

# Optional Evening Weather Check & Morning Preconditioning keys
CONF_EVENING_PROMPT_ENABLED = "evening_prompt_enabled"
CONF_EVENING_PROMPT_TIME = "evening_prompt_time"
CONF_WEATHER_ENTITY = "weather_entity"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_FROST_THRESHOLD = "frost_temp_threshold"
CONF_CLIMATE_LEAD_MINUTES = "climate_lead_minutes"
CONF_NOTIFICATION_URL = "notification_url"

# Optional Dynamic Home Tariff & Wallbox Meter keys (car-, wallbox- & provider-agnostic)
CONF_HOME_TARIFF_ENTITY = "home_tariff_entity"
CONF_HOME_TARIFF_SURCHARGE = "home_tariff_surcharge"
CONF_HOME_WALLBOX_POWER_ENTITY = "home_wallbox_power_entity"
CONF_HOME_WALLBOX_ENERGY_ENTITY = "home_wallbox_energy_entity"
CONF_HOME_ZONE_ENTITY = "home_zone_entity"
CONF_HOME_SMART_CHARGE = "home_smart_charge_enabled"

DEFAULT_BATTERY_CAPACITY = 77.0
DEFAULT_AVG_PRICE = 0.49
DEFAULT_MONTHLY_ABO = 0.0
DEFAULT_DYNAMIC_POLLING = True
DEFAULT_DC_POLL_INTERVAL = 30
DEFAULT_AC_POLL_INTERVAL = 300
DEFAULT_DRIVING_POLLING = True
DEFAULT_DRIVING_POLL_INTERVAL = 300

DEFAULT_ABRP_ENABLED = False
DEFAULT_ABRP_API_KEY = "32b2162f-9599-4647-8139-66e9f9528370"
DEFAULT_ABRP_INTERVAL = 300

DEFAULT_EVENING_PROMPT_ENABLED = False
DEFAULT_EVENING_PROMPT_TIME = "20:30:00"
DEFAULT_FROST_THRESHOLD = 3.0
DEFAULT_CLIMATE_LEAD_MINUTES = 30
DEFAULT_NOTIFICATION_URL = ""

DEFAULT_HOME_TARIFF_ENTITY = ""
DEFAULT_HOME_TARIFF_SURCHARGE = 0.0
DEFAULT_HOME_WALLBOX_POWER_ENTITY = ""
DEFAULT_HOME_WALLBOX_ENERGY_ENTITY = ""
DEFAULT_HOME_ZONE_ENTITY = "zone.home"
DEFAULT_HOME_SMART_CHARGE = False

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
SENSOR_CLIMATE = "climate_entity"
SENSOR_CLIMATE_TEMP = "climate_temp_entity"
SENSOR_DEFROST_FRONT = "defrost_front_entity"
SENSOR_DEFROST_REAR = "defrost_rear_entity"
SENSOR_SEAT_LEFT = "seat_left_entity"
SENSOR_SEAT_RIGHT = "seat_right_entity"
SENSOR_REFRESH = "refresh_entity"
SENSOR_IMAGE = "image_entity"

# V2L / V2X (Vehicle-to-Load / Home / Grid) & Battery Cycles keys
SENSOR_V2X_STATUS = "v2x_status_entity"
SENSOR_V2X_POWER = "v2x_power_entity"
SENSOR_V2X_ENERGY = "v2x_energy_entity"
SENSOR_V2X_LIMIT = "v2x_limit_entity"
SENSOR_BATTERY_CYCLES = "battery_cycles_entity"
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
    SENSOR_CLIMATE,
    SENSOR_CLIMATE_TEMP,
    SENSOR_DEFROST_FRONT,
    SENSOR_DEFROST_REAR,
    SENSOR_SEAT_LEFT,
    SENSOR_SEAT_RIGHT,
    SENSOR_REFRESH,
    SENSOR_IMAGE,
    SENSOR_V2X_STATUS,
    SENSOR_V2X_POWER,
    SENSOR_V2X_ENERGY,
    SENSOR_V2X_LIMIT,
    SENSOR_BATTERY_CYCLES,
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
    SENSOR_CLIMATE: {
        "label_de": "Klima-Steuerung",
        "label_en": "Climate Control",
        "domains": ["climate", "switch", "button", "input_boolean", "script"],
        "effect_de": "Klima-Kachel, Abfahrts-Timer & Camping-Modus",
        "effect_en": "Climate tile, departure timer & Camping Mode",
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
    SENSOR_REFRESH: {
        "label_de": "Fahrzeug aktualisieren (Button)",
        "label_en": "Vehicle Refresh Button",
        "domains": ["button", "script"],
        "effect_de": "Aktives Polling beim Tippen auf Datenstand",
        "effect_en": "Active poll on status pill tap",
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
}

CHARGING_STATES = {
    "charging", "fast_charging", "dc_charging", "ac_charging",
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
