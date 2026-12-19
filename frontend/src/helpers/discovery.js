export function discoverDeviceEntities(hass, deviceId) {
  if (!deviceId || !hass?.entities) return {};
  const entityEntries = Object.values(hass.entities);
  const items = entityEntries
    .filter((e) => e.device_id === deviceId && !e.disabled_by && !e.hidden_by)
    .map((e) => {
      const st = hass.states?.[e.entity_id];
      if (!st) return null;
      const domain = e.entity_id.split(".")[0];
      const text = `${e.entity_id} ${st.attributes?.friendly_name || ""}`.toLowerCase();
      return {
        id: e.entity_id,
        domain,
        text,
        dc: String(st.attributes?.device_class || "").toLowerCase(),
        unit: String(st.attributes?.unit_of_measurement || "").toLowerCase(),
        attrs: st.attributes || {},
      };
    })
    .filter(Boolean);

  const pick = (candidates, scorer) => {
    let bestId = "";
    let bestScore = 0;
    for (const item of candidates) {
      const s = scorer(item);
      if (s > bestScore) {
        bestScore = s;
        bestId = item.id;
      }
    }
    return bestId;
  };

  const sensors = items.filter((i) => i.domain === "sensor");
  const sensorsAndBin = items.filter((i) => i.domain === "sensor" || i.domain === "binary_sensor");
  const discovered = {};

  discovered.soc_entity = pick(sensors, (i) => {
    if (/(12v|aux|key|fob|limit|target|soh|health|temp|volt|pressure|tire|reifen)/.test(i.text)) return 0;
    let s = 0;
    if (i.dc === "battery") s += 5;
    if (i.unit === "%") s += 3;
    if (/(^|[_\s])(soc|elvsoc|hv_battery|battery_level|state_of_charge|akkustand|ladezustand)/.test(i.text)) s += 8;
    else if (/(soc|battery|akku)/.test(i.text)) s += 4;
    return s;
  });

  discovered.range_entity = pick(sensors, (i) => {
    if (/(odometer|mileage|total|trip|fuel|gas|petrol|diesel|oil|service|adblue|charging|plug|energytransfer)/.test(i.text)) return 0;
    let s = 0;
    if (i.dc === "distance") s += 3;
    if (i.unit === "km" || i.unit === "mi") s += 3;
    if (/(elverange|electric_range|ev_range|battery_range|reichweite)/.test(i.text)) s += 8;
    else if (/(range|autonomy)/.test(i.text)) s += 5;
    return s;
  });

  discovered.odometer_entity = pick(sensors, (i) => {
    if (/(range|trip|service|next|oil|remaining|rest)/.test(i.text)) return 0;
    let s = 0;
    if (i.dc === "distance") s += 3;
    if (i.unit === "km" || i.unit === "mi") s += 3;
    if (/(odometer|kilometerstand|km_stand|mileage)/.test(i.text)) s += 9;
    return s;
  });

  discovered.ignition_entity = pick(sensorsAndBin, (i) => {
    if (/(remote|button|switch|key_fob|battery|12v)/.test(i.text) && !/(ignition|zuendung|zündung)/.test(i.text)) return 0;
    let s = 0;
    if (/(ignition_?status|ignition_?state|ignition|zuendung|zündung)/.test(i.text)) s += 10;
    if (i.domain === "binary_sensor" && /(driving|moving|engine|motor)/.test(i.text)) s += 6;
    return s;
  });

  discovered.charging_entity = pick(sensorsAndBin, (i) => {
    if (/(power|rate|limit|time|duration|dauer|plug|cable|port|flap|door|cost|energy|kwh|volt|amp|current|temp|schedule|timer|logentry)/.test(i.text)) return 0;
    let s = 0;
    if (i.attrs.chargingStatus !== undefined) s += 10;
    if (i.dc === "battery_charging") s += 8;
    if (/(elvehcharging|charging_status|charging_state|charge_state|ladestatus)/.test(i.text)) s += 8;
    else if (/(charging|laden)/.test(i.text)) s += 3;
    return s;
  });

  discovered.plug_entity = pick(sensorsAndBin, (i) => {
    if (/(power|limit|lock|door|flap|time|temp|logentry)/.test(i.text)) return 0;
    let s = 0;
    if (i.dc === "plug") s += 8;
    if (/(elvehplug|plug_status|plug_state|charger_connected|cable_connected|stecker|ladekabel)/.test(i.text)) s += 9;
    else if (/(plug|cable)/.test(i.text)) s += 4;
    return s;
  });

  discovered.power_entity = pick(sensors, (i) => {
    if (/(max|limit|energy|kwh|total|consumption|verbrauch|12v|logentry)/.test(i.text)) return 0;
    let s = 0;
    if (i.dc === "power") s += 5;
    if (i.unit === "kw" || i.unit === "w") s += 4;
    if (/(charge_power|charging_power|charger_power|ladeleistung)/.test(i.text)) s += 9;
    else if (/(power|leistung)/.test(i.text) && (i.unit === "kw" || i.unit === "w")) s += 4;
    return s;
  });

  discovered.location_entity = pick(items, (i) => (i.domain === "device_tracker" ? 10 : 0));

  discovered.lock_entity = pick(items, (i) => {
    if (!["lock", "binary_sensor", "sensor"].includes(i.domain)) return 0;
    if (/(child|kind|charge|cable|plug|port|flap|trunk|boot|frunk|hood|bonnet|window|fenster|sunroof|roof|steer|wheel|glove)/.test(i.text)) return 0;
    if (i.domain === "lock") return 14;
    let s = 0;
    if (i.dc === "lock") s += 9;
    if (/(door_?lock|central_?lock|vehicle_?lock|verriegel|abgeschlossen|schloss|locked)/.test(i.text)) s += 9;
    return s;
  });

  discovered.refresh_entity = pick(items, (i) => {
    if (i.domain !== "button") return 0;
    if (/(refresh|update|poll|sync|aktualisier)/.test(i.text)) return 10;
    return 0;
  });

  discovered.climate_entity = pick(items, (i) => {
    if (/(timer|schedule|temp|seat|sitz|wheel|lenkrad|defrost|window|fenster)/.test(i.text)) return 0;
    if (i.domain === "climate") return 12;
    if (["switch", "button"].includes(i.domain)) {
      if (/_ignition$/.test(i.id) || /(remote[\s_]?start|fernstart)/.test(i.text)) return 9;
      if (/(climate|hvac|precondition|klima|standklima|ac_)/.test(i.text)) return 7;
    }
    return 0;
  });

  discovered.climate_status_entity = pick(sensorsAndBin, (i) => {
    if (/(temp|timer|schedule|seat|sitz|defrost|window|fenster|wheel|lenkrad|duration|countdown|remaining|restzeit|error|fehler|fan_?speed|battery|akku|12v|charging|laden|plug|lock|verriegel|odometer|range|speed|power|kw|energy|kwh)/.test(i.text)) return 0;
    let s = 0;
    if (/(remote_?start_?status|remotestartstatus|remote_?start|fernstart|climatisation_?stat|climate_?stat|hvac_?stat|precondition.*stat|standklima.*stat|ac_?status|air_?conditioning_?stat)/.test(i.text)) s = 12;
    else if (/(climatisation|precondition|standklima|remote_?climate|cabin_?climate|air_?condition)/.test(i.text)) s = 8;
    if (!s) return 0;
    if (i.domain === "binary_sensor" || /(status|state|active|running|fernstart)/.test(i.text)) s += 2;
    return s;
  });

  discovered.climate_remaining_entity = pick(sensors, (i) => {
    if (/(temp|seat|sitz|defrost|window|fenster|wheel|lenkrad|charging|laden|charge|plug|lock|verriegel|odometer|range|reichweite|trip|speed|power|kw|energy|kwh|battery|akku|12v|service|oil|pressure|tire|reifen|schedule|timer_?time|error|fehler)/.test(i.text)) return 0;
    if (!/(remotestart.*countdown|remote_?start.*(?:countdown|remain|left|time|min|duration)|fernstart.*(?:countdown|rest|zeit|dauer|min)|(?:climatisation|climate|hvac|precondition|standklima).*(?:remain|left|countdown|restzeit))/.test(i.text)) return 0;
    let s = 12;
    if (["min", "mins", "minute", "minutes", "m", "s", "sec", "secs", "second", "seconds", "h", "hr", "hrs", "hour", "hours"].includes(i.unit) || /countdown/.test(i.text)) s += 2;
    return s;
  });

  discovered.climate_temp_entity = pick(items, (i) => {
    if (i.domain !== "number") return 0;
    if (/(outside|ambient|battery|akku|aussen|außen)/.test(i.text)) return 0;
    if (/(rcctemperature|target_?temp|climate_?temp|climatisation_?temp|zieltemp)/.test(i.text)) return 10;
    if (i.dc === "temperature" || i.unit === "°c" || i.unit === "°f") return 5;
    return 0;
  });

  discovered.charge_pause_entity = pick(items, (i) => {
    if (!["switch", "button"].includes(i.domain)) return 0;
    if (/(evpause|charge_?pause|pause_?charg|stop_?charg|lade.*pause|lade.*stop)/.test(i.text)) return 9;
    return 0;
  });

  discovered.charge_reduced_entity = pick(items, (i) => {
    if (!["switch", "select", "number"].includes(i.domain)) return 0;
    if (/(climate|klima|seat|sitz|defrost|lock|verriegel|target_?soc|limit_?soc|charge_?limit|ladelimit|dc|v2l|v2x|schedule|timer|logentry)/.test(i.text)) return 0;
    if (/(reduced.*?(ac|charg|current)|reduziert.*?(lade|strom)|low_?current|ac_?current|charge_?current|charging_?current|ladestrom|max_?current)/.test(i.text)) {
      return i.domain === "switch" ? 11 : 9;
    }
    return 0;
  });

  discovered.defrost_front_entity = pick(items, (i) => {
    if (!["switch", "button", "input_boolean"].includes(i.domain)) return 0;
    if (/(rear|heck|back|timer)/.test(i.text)) return 0;
    if (/(rccdefrostfront|defrost_?front|front_?defrost|frontscheibe|windshield)/.test(i.text)) return 10;
    return 0;
  });

  discovered.defrost_rear_entity = pick(items, (i) => {
    if (!["switch", "button", "input_boolean"].includes(i.domain)) return 0;
    if (/(front|windshield|timer)/.test(i.text)) return 0;
    if (/(rccdefrostrear|defrost_?rear|rear_?defrost|heckscheibe|rear_?window)/.test(i.text)) return 10;
    return 0;
  });

  discovered.seat_left_entity = pick(items, (i) => {
    if (!["select", "switch", "number", "input_select", "input_boolean", "button"].includes(i.domain)) return 0;
    if (/(rear|hinten|back|timer|right|rechts|passenger|beifahrer)/.test(i.text)) return 0;
    let s = 0;
    if (/(rccseatfrontleft|seat_?front_?left|front_?left_?seat|seat_?left|left_?seat|driver_?seat|fahrersitz|sitz.*links)/.test(i.text)) s += 10;
    if (i.domain === "select" || i.domain === "switch") s += 2;
    return s;
  });

  discovered.seat_right_entity = pick(items, (i) => {
    if (!["select", "switch", "number", "input_select", "input_boolean", "button"].includes(i.domain)) return 0;
    if (/(rear|hinten|back|timer|left|links|driver|fahrer)/.test(i.text)) return 0;
    let s = 0;
    if (/(rccseatfrontright|seat_?front_?right|front_?right_?seat|seat_?right|right_?seat|passenger_?seat|beifahrersitz|sitz.*rechts)/.test(i.text)) s += 10;
    if (i.domain === "select" || i.domain === "switch") s += 2;
    return s;
  });

  discovered.charge_limit_entity = pick(items, (i) => {
    if (!["number", "sensor"].includes(i.domain)) return 0;
    if (/(current|amp|volt|power|kw|temp|seat|sitz|defrost|logentry)/.test(i.text)) return 0;
    if (!/(charge_?limit|charging_?limit|target_?soc|ladelimit|max_?soc|soc_?limit)/.test(i.text)) return 0;
    return i.domain === "number" ? 13 : 9;
  });

  discovered.charge_switch_entity = pick(items, (i) => {
    if (!["switch", "button"].includes(i.domain)) return 0;
    if (/(limit|door|flap|port|lock|schedule|timer|cable|plug|cancel|pause|stop)/.test(i.text)) return 0;
    if (/(evstart|start_?charg|charging|charge|laden)/.test(i.text)) return i.domain === "switch" ? 8 : 5;
    return 0;
  });

  discovered.image_entity = pick(items, (i) => {
    if (i.domain === "image") return 10;
    if (i.domain === "camera") return 6;
    return 0;
  });

  return discovered;
}
