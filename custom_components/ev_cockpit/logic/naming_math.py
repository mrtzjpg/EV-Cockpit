"""Pure geocoding cache key, CPO extraction, placeholder detection, and trip naming math."""
from __future__ import annotations

import re
from typing import Any

from . import safe_float
from .trip_math import format_trip_pair_names

_CPO_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("ionity",), "IONITY"),
    (("enbw", "hypernetz", "mobility+"), "EnBW"),
    (("aral pulse", "aral"), "Aral pulse"),
    (("ewe go", "ewe-go", "ewego"), "EWE Go"),
    (("tesla", "supercharger"), "Tesla Supercharger"),
    (("fastned",), "Fastned"),
    (("allego",), "Allego"),
    (("shell recharge", "shell"), "Shell Recharge"),
    (("vattenfall", "incharge"), "Vattenfall"),
    (("e.on", "eon drive", "edri"), "E.ON Drive"),
    (("pfalzwerke",), "Pfalzwerke"),
    (("citywatt",), "Citywatt"),
    (("maingau", "einfachstromladen"), "Maingau"),
    (("aldi süd", "aldi sued", "aldi nord", "aldi"), "Aldi"),
    (("lidl",), "Lidl"),
    (("kaufland",), "Kaufland"),
    (("totalenergies", "total energies"), "TotalEnergies"),
    (("comfort charge",), "Comfort Charge"),
    (("lichtblick",), "LichtBlick"),
    (("teag", "thüringer energie"), "TEAG"),
    (("swlb", "stadtwerke ludwigsburg"), "SWLB"),
    (("stadtwerke stuttgart",), "Stadtwerke Stuttgart"),
    (("enercity",), "enercity"),
    (("badenova",), "badenova"),
    (("mainova",), "Mainova"),
    (("n-ergie",), "N-ERGIE"),
    (("entega",), "ENTEGA"),
    (("wirelane",), "Wirelane"),
    (("ladenetz",), "ladenetz.de"),
    (("deer",), "deer"),
    (("mvv",), "MVV"),
    (("rheinenergie",), "RheinEnergie"),
    (("stadtwerke münchen", "swm"), "SWM"),
    (("hamburger energiewerke", "stromnetz hamburg"), "Hamburg Energie"),
    (("edeka",), "Edeka"),
    (("rewe",), "REWE"),
    (("ikea",), "IKEA"),
    (("porsche charging",), "Porsche Charging"),
    (("audi charging",), "Audi charging hub"),
    (("mercedes-benz", "mercedes me charge"), "Mercedes-Benz Charging"),
    (("bp pulse",), "bp pulse"),
    (("circle k",), "Circle K"),
    (("electra",), "Electra"),
    (("atlante",), "Atlante"),
    (("be charge", "plenitude"), "Plenitude"),
    (("enel x", "ewiva"), "Ewiva"),
    (("iberdrola",), "Iberdrola"),
    (("endesa", "zunder"), "Zunder"),
    (("virta",), "Virta"),
    (("chargepoint",), "ChargePoint"),
    (("mennekes",), "Mennekes"),
    (("compleo",), "Compleo"),
    (("wallbe",), "Wallbe"),
    (("mer germany", "mer "), "Mer"),
)


def geo_cache_key(lat: float, lon: float) -> str:
    """Return rounded 4-decimal lat,lon cache key (~11 m grid)."""
    return f"{lat:.4f},{lon:.4f}"


def is_placeholder_place(val: Any) -> bool:
    """Return True for missing or generic placeholder trip/charge place labels."""
    s = str(val or "").strip()
    if not s:
        return True
    low = s.lower()
    if low in (
        "unterwegs",
        "away",
        "unknown",
        "unavailable",
        "not_home",
        "en route",
        "en camino",
        "zuhause (wallbox)",
        "zuhause (evcc)",
        "home (wallbox)",
        "home (evcc)",
    ):
        return True
    if low.startswith(
        (
            "fahrt (",
            "langstrecke (",
            "trip (",
            "trajet (",
            "viaje (",
            "dc schnellladung",
            "ac ladevorgang",
            "ladestation",
            "dc fast charge",
            "ac charging",
            "charging station",
        )
    ):
        return True
    return False


def extract_cpo_name(raw_text: Any, allow_generic_operator: bool = False) -> str:
    """Extract and normalize a clean CPO brand name from station text or OSM operator/brand."""
    txt = str(raw_text or "").strip()
    if not txt:
        return ""
    low = txt.lower()
    for tokens, canonical in _CPO_RULES:
        if any(tok in low for tok in tokens):
            return canonical

    if allow_generic_operator:
        clean = re.sub(
            r"\b(GmbH|mbH|UG|AG|SE|eG|KG|und\s+Co\.?\s*KG|Co\.?\s*KG|B\.?V\.?|S\.?A\.?|S\.?r\.?l\.?|Ltd\.?|Inc\.?|Deutschland|Germany|e\.?V\.?|Mobilität|Mobility|Ladeinfrastruktur|Energieversorgung)\b",
            "",
            txt,
            flags=re.IGNORECASE,
        )
        clean = re.sub(r"\s{2,}", " ", clean).strip(" ,;-")
        if 2 <= len(clean) <= 45 and not re.match(r"^\d", clean):
            return clean
    m_sw = re.match(r"^(stadtwerke\s+[a-zäöüß][a-zäöüß\-\s]{1,28})$", txt, re.IGNORECASE)
    if m_sw and not re.search(r"(str\.|straße|strasse|weg|platz|allee|ring)\b", txt, re.IGNORECASE):
        return re.sub(r"\s{2,}", " ", m_sw.group(1)).strip()
    return ""


def normalize_arcgis_query_url(raw_url: str) -> list[str]:
    """Expand an ArcGIS FeatureServer/MapServer URL into concrete layer query endpoints."""
    u = str(raw_url or "").strip().rstrip("/")
    if not u or ("FeatureServer" not in u and "MapServer" not in u):
        return []
    if re.search(r"/\d+$", u):
        return [f"{u}/query"]
    if u.endswith("/query"):
        return [u]
    return [f"{u}/0/query", f"{u}/7/query"]


def apply_geo_to_trip_dict(
    trip: dict[str, Any],
    cache: dict[str, dict[str, str]],
    force: bool = True,
    include_manual: bool = False,
) -> bool:
    """Apply cached reverse-geocoded start/end names and city/state/country metadata onto a trip, its legs, and its stops."""
    changed = False
    can_rename = (not trip.get("nameManual")) or include_manual
    trk = trip.get("track") if isinstance(trip.get("track"), list) else []
    if len(trk) >= 2:
        s_pt, e_pt = trk[0], trk[-1]
        if (
            isinstance(s_pt, (list, tuple))
            and len(s_pt) >= 2
            and isinstance(e_pt, (list, tuple))
            and len(e_pt) >= 2
        ):
            s_lat, s_lon = safe_float(s_pt[0]), safe_float(s_pt[1])
            e_lat, e_lon = safe_float(e_pt[0]), safe_float(e_pt[1])
            if s_lat is not None and s_lon is not None and e_lat is not None and e_lon is not None:
                s_geo = cache.get(geo_cache_key(s_lat, s_lon))
                e_geo = cache.get(geo_cache_key(e_lat, e_lon))
                s_ok = isinstance(s_geo, dict) and "district" in s_geo
                e_ok = isinstance(e_geo, dict) and "district" in e_geo
                if s_ok:
                    for src_k, dst_k in (("city", "startCity"), ("country_code", "startCountry"), ("state", "startState")):
                        val = str(s_geo.get(src_k) or "").strip()
                        if val and trip.get(dst_k) != val:
                            trip[dst_k] = val
                            changed = True
                if e_ok:
                    for src_k, dst_k in (("city", "endCity"), ("country_code", "endCountry"), ("state", "endState")):
                        val = str(e_geo.get(src_k) or "").strip()
                        if val and trip.get(dst_k) != val:
                            trip[dst_k] = val
                            changed = True
                if s_ok and e_ok and can_rename:
                    new_from, new_to = format_trip_pair_names(s_geo, e_geo)
                    can_update = force or not trip.get("geoNamedV2")
                    if new_from and (can_update or is_placeholder_place(trip.get("from"))):
                        if trip.get("from") != new_from:
                            trip["from"] = new_from
                            changed = True
                    if new_to and (can_update or is_placeholder_place(trip.get("to"))):
                        if trip.get("to") != new_to:
                            trip["to"] = new_to
                            changed = True
                    if not trip.get("geoNamedV2"):
                        trip["geoNamedV2"] = True
                        changed = True

    if isinstance(trip.get("legs"), list):
        for leg in trip["legs"]:
            if isinstance(leg, dict) and apply_geo_to_trip_dict(
                leg, cache, force=force, include_manual=include_manual
            ):
                changed = True

    if can_rename and isinstance(trip.get("stops"), list):
        for st in trip["stops"]:
            if not isinstance(st, dict):
                continue
            if not is_placeholder_place(st.get("location")):
                continue
            la = safe_float(st.get("lat"))
            lo = safe_float(st.get("lon"))
            if la is None or lo is None:
                continue
            g = cache.get(geo_cache_key(la, lo))
            if g:
                loc_lbl = str(g.get("city") or g.get("address") or "").strip()
                if loc_lbl and st.get("location") != loc_lbl:
                    st["location"] = loc_lbl
                    changed = True

    return changed
