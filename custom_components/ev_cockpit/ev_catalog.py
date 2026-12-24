"""Open EV Vehicle Catalog (MIT/Public-Domain reference dataset) for EV Cockpit.

Provides net usable battery capacity, operating weight (curb + 75 kg driver),
heat-pump default, AC/DC charging specs, 5-% DC reference curves, and
ab-Akku (battery-to-wheel, excluding charging losses) reference consumption
for Urban, Rural, and Motorway (130 km/h) at mild 20 °C.
"""
from __future__ import annotations

import re
from typing import Any

# Normalized DC reference shape (ratio of peak kW vs SoC %) used when a profile omits a custom curve
DEFAULT_DC_SHAPE: tuple[tuple[int, float], ...] = (
    (10, 0.96), (15, 1.00), (20, 1.00), (25, 0.99), (30, 0.96),
    (35, 0.90), (40, 0.84), (45, 0.77), (50, 0.71), (55, 0.65),
    (60, 0.59), (65, 0.53), (70, 0.48), (75, 0.44), (80, 0.39),
    (85, 0.30), (90, 0.22), (95, 0.14),
)

# Curated open EV dataset (reference values: ab-Akku kWh/100km @ 20 °C mild flat road)
# Columns: id, make, model, variant, usable_kwh, weight_kg, heat_pump, ac_kw, dc_peak_kw, dc_avg_10_80_kw, ref_urban, ref_rural, ref_motorway_130
_RAW_PROFILES: tuple[tuple[Any, ...], ...] = (
    # --- Ford ---
    ("ford_capri_er_rwd", "Ford", "Capri", "Extended Range RWD (77 kWh)", 77.0, 2173, True, 11.0, 135.0, 108.0, 13.8, 15.6, 21.8),
    ("ford_capri_er_awd", "Ford", "Capri", "Extended Range AWD (79 kWh)", 79.0, 2249, True, 11.0, 185.0, 128.0, 14.5, 16.4, 22.8),
    ("ford_capri_sr_rwd", "Ford", "Capri", "Standard Range RWD (52 kWh)", 52.0, 1989, True, 11.0, 145.0, 98.0, 13.5, 15.2, 21.2),
    ("ford_explorer_er_rwd", "Ford", "Explorer EV", "Extended Range RWD (77 kWh)", 77.0, 2165, True, 11.0, 135.0, 108.0, 14.2, 16.2, 22.8),
    ("ford_explorer_er_awd", "Ford", "Explorer EV", "Extended Range AWD (79 kWh)", 79.0, 2242, True, 11.0, 185.0, 128.0, 14.8, 16.9, 23.8),
    ("ford_mache_sr_rwd", "Ford", "Mustang Mach-E", "Standard Range RWD (72 kWh)", 72.6, 2168, False, 11.0, 150.0, 102.0, 15.0, 16.8, 23.2),
    ("ford_mache_er_rwd", "Ford", "Mustang Mach-E", "Extended Range RWD (91 kWh)", 91.0, 2210, False, 11.0, 150.0, 108.0, 15.4, 17.2, 23.6),
    ("ford_mache_er_awd", "Ford", "Mustang Mach-E", "Extended Range AWD (91 kWh)", 91.0, 2285, False, 11.0, 150.0, 108.0, 16.2, 18.0, 24.8),
    # --- Volkswagen ---
    ("vw_id3_pro_58", "Volkswagen", "ID.3", "Pro (58 kWh)", 58.0, 1890, True, 11.0, 125.0, 88.0, 12.8, 14.6, 20.4),
    ("vw_id3_pro_s_77", "Volkswagen", "ID.3", "Pro S (77 kWh)", 77.0, 2005, True, 11.0, 175.0, 118.0, 13.2, 15.0, 20.8),
    ("vw_id4_pro_77", "Volkswagen", "ID.4", "Pro (77 kWh)", 77.0, 2195, True, 11.0, 135.0, 108.0, 14.4, 16.4, 23.0),
    ("vw_id4_gtx_77", "Volkswagen", "ID.4", "GTX AWD (77 kWh)", 77.0, 2285, True, 11.0, 175.0, 122.0, 15.2, 17.2, 24.0),
    ("vw_id5_pro_77", "Volkswagen", "ID.5", "Pro (77 kWh)", 77.0, 2205, True, 11.0, 135.0, 108.0, 14.0, 15.9, 22.1),
    ("vw_id7_pro_77", "Volkswagen", "ID.7", "Pro (77 kWh)", 77.0, 2247, True, 11.0, 175.0, 125.0, 13.0, 14.5, 19.6),
    ("vw_id7_pro_s_86", "Volkswagen", "ID.7", "Pro S / Tourer (86 kWh)", 86.0, 2305, True, 11.0, 200.0, 142.0, 13.4, 14.9, 20.2),
    ("vw_id_buzz_77", "Volkswagen", "ID. Buzz", "Pro (77 kWh)", 77.0, 2545, True, 11.0, 170.0, 118.0, 17.8, 20.5, 29.8),
    # --- Skoda / Cupra / Audi ---
    ("skoda_enyaq_85", "Škoda", "Enyaq", "85 / 85x (77 kWh)", 77.0, 2210, True, 11.0, 135.0, 110.0, 14.2, 16.1, 22.5),
    ("skoda_enyaq_60", "Škoda", "Enyaq", "60 (58 kWh)", 58.0, 2040, True, 11.0, 125.0, 88.0, 13.8, 15.7, 22.0),
    ("skoda_elroq_85", "Škoda", "Elroq", "85 (77 kWh)", 77.0, 2190, True, 11.0, 175.0, 122.0, 14.0, 15.9, 22.2),
    ("cupra_born_58", "Cupra", "Born", "58 / 60 kWh", 58.0, 1890, True, 11.0, 125.0, 88.0, 13.0, 14.8, 20.6),
    ("cupra_born_77", "Cupra", "Born", "e-Boost / VZ (77 kWh)", 77.0, 2010, True, 11.0, 175.0, 118.0, 13.4, 15.2, 21.0),
    ("cupra_raval_52", "Cupra", "Raval", "Endurance (52 kWh)", 52.0, 1628, False, 11.0, 113.0, 91.0, 12.5, 14.3, 20.2),
    ("cupra_tavascan_77", "Cupra", "Tavascan", "Endurance / VZ (77 kWh)", 77.0, 2250, True, 11.0, 135.0, 108.0, 14.2, 16.0, 22.3),
    ("audi_q4_45_etron", "Audi", "Q4 e-tron", "45 / 45 quattro (77 kWh)", 77.0, 2220, True, 11.0, 135.0, 108.0, 14.6, 16.6, 23.2),
    ("audi_q6_etron_95", "Audi", "Q6 e-tron", "quattro / Performance (95 kWh)", 94.9, 2400, True, 11.0, 270.0, 195.0, 15.4, 17.4, 24.0),
    # --- Tesla ---
    ("tesla_m3_rwd_60", "Tesla", "Model 3", "RWD Highland / LFP (57.5 kWh)", 57.5, 1840, True, 11.0, 170.0, 105.0, 11.8, 13.2, 18.0),
    ("tesla_m3_lr_75", "Tesla", "Model 3", "Long Range AWD (75 kWh)", 75.0, 1915, True, 11.0, 250.0, 125.0, 12.4, 13.8, 18.8),
    ("tesla_my_rwd_60", "Tesla", "Model Y", "RWD LFP (57.5 kWh)", 57.5, 1985, True, 11.0, 170.0, 108.0, 13.2, 15.0, 20.8),
    ("tesla_my_lr_75", "Tesla", "Model Y", "Long Range RWD / AWD (75 kWh)", 75.0, 2065, True, 11.0, 250.0, 125.0, 13.8, 15.6, 21.6),
    # --- Hyundai / Kia / Genesis ---
    ("hyundai_ioniq5_77", "Hyundai", "IONIQ 5", "77.4 / 84 kWh (800V)", 77.4, 2110, True, 11.0, 235.0, 185.0, 14.4, 16.4, 23.4),
    ("hyundai_ioniq6_77", "Hyundai", "IONIQ 6", "77.4 kWh (800V)", 77.4, 2060, True, 11.0, 235.0, 185.0, 12.2, 13.6, 18.6),
    ("hyundai_kona_65", "Hyundai", "Kona Electric", "65.4 kWh", 65.4, 1775, True, 11.0, 102.0, 74.0, 12.6, 14.5, 20.5),
    ("hyundai_inst_49", "Hyundai", "Inster", "Long Range (49 kWh)", 49.0, 1410, True, 11.0, 85.0, 62.0, 11.8, 13.8, 20.2),
    ("kia_ev6_77", "Kia", "EV6", "77.4 / 84 kWh (800V)", 77.4, 2105, True, 11.0, 235.0, 185.0, 14.0, 15.8, 22.0),
    ("kia_ev3_81", "Kia", "EV3", "Long Range (81.4 kWh)", 81.4, 1960, True, 11.0, 128.0, 104.0, 13.4, 15.3, 21.6),
    ("kia_ev9_99", "Kia", "EV9", "99.8 kWh (800V)", 96.0, 2640, True, 11.0, 210.0, 175.0, 17.5, 20.2, 28.8),
    ("kia_niro_ev_65", "Kia", "Niro EV", "64.8 kWh", 64.8, 1765, True, 11.0, 80.0, 62.0, 12.8, 14.7, 20.6),
    # --- BMW / Mini ---
    ("bmw_i4_edrive40", "BMW", "i4", "eDrive40 (80.7 kWh)", 80.7, 2200, True, 11.0, 205.0, 128.0, 13.6, 15.2, 20.6),
    ("bmw_ix1_edrive20", "BMW", "iX1", "eDrive20 / xDrive30 (64.7 kWh)", 64.7, 2020, True, 11.0, 130.0, 96.0, 14.0, 16.0, 22.4),
    ("bmw_i5_edrive40", "BMW", "i5", "eDrive40 (81.2 kWh)", 81.2, 2280, True, 11.0, 205.0, 132.0, 14.2, 15.8, 21.2),
    ("bmw_ix_xdrive50", "BMW", "iX", "xDrive50 (105.2 kWh)", 105.2, 2585, True, 11.0, 195.0, 135.0, 16.6, 18.8, 25.8),
    ("mini_cooper_se_54", "MINI", "Cooper", "SE (49.2 kWh)", 49.2, 1680, True, 11.0, 95.0, 72.0, 12.4, 14.2, 19.8),
    # --- Mercedes-Benz ---
    ("mb_eqa_250_plus", "Mercedes-Benz", "EQA", "250+ (70.5 kWh)", 70.5, 2115, True, 11.0, 100.0, 88.0, 14.0, 15.8, 22.0),
    ("mb_eqb_250_plus", "Mercedes-Benz", "EQB", "250+ (70.5 kWh)", 70.5, 2180, True, 11.0, 100.0, 88.0, 14.8, 16.8, 23.6),
    ("mb_eqe_350_plus", "Mercedes-Benz", "EQE", "350+ (90.6 kWh)", 90.6, 2430, True, 11.0, 170.0, 132.0, 14.0, 15.5, 20.5),
    # --- Volvo / Polestar / Smart ---
    ("volvo_ex30_er", "Volvo", "EX30", "Single Motor ER (64 kWh)", 64.0, 1915, True, 11.0, 153.0, 108.0, 13.8, 15.6, 21.8),
    ("volvo_ex40_er", "Volvo", "EX40 / XC40", "Single Motor ER (79 kWh)", 79.0, 2150, True, 11.0, 200.0, 128.0, 15.2, 17.2, 24.2),
    ("polestar_2_lr_sm", "Polestar", "2", "Long Range Single Motor (79 kWh)", 79.0, 2110, True, 11.0, 205.0, 132.0, 13.8, 15.4, 21.0),
    ("polestar_4_lr_sm", "Polestar", "4", "Long Range Single Motor (94 kWh)", 94.0, 2305, True, 11.0, 200.0, 140.0, 14.8, 16.5, 22.6),
    ("smart_1_pro_plus", "smart", "#1", "Pro+ / Premium (62 kWh)", 62.0, 1895, True, 22.0, 150.0, 106.0, 14.2, 16.2, 22.8),
    ("smart_3_premium", "smart", "#3", "Pro+ / Premium (62 kWh)", 62.0, 1885, True, 22.0, 150.0, 106.0, 13.8, 15.6, 21.8),
    # --- Renault / Dacia ---
    ("renault_megane_ev60", "Renault", "Mégane E-Tech", "EV60 (60 kWh)", 60.0, 1780, True, 22.0, 130.0, 86.0, 13.0, 14.8, 20.8),
    ("renault_scenic_ev87", "Renault", "Scénic E-Tech", "EV87 (87 kWh)", 87.0, 1965, True, 22.0, 150.0, 104.0, 13.8, 15.6, 21.8),
    ("renault_5_52", "Renault", "5 E-Tech", "52 kWh Comfort Range", 52.0, 1525, True, 11.0, 100.0, 72.0, 12.2, 14.0, 19.8),
    ("renault_zoe_r135", "Renault", "Zoe", "ZE50 R135 (52 kWh)", 52.0, 1577, True, 22.0, 46.0, 38.0, 12.6, 14.6, 21.2),
    ("dacia_spring_26", "Dacia", "Spring", "Electric 45 / 65 (25 kWh)", 25.0, 1050, False, 6.6, 30.0, 24.0, 11.2, 13.2, 19.5),
    # --- Stellantis (Peugeot / Opel / Fiat / Citroën) ---
    ("peugeot_e208_51", "Peugeot", "e-208", "51 kWh (156 PS)", 48.1, 1530, True, 11.0, 100.0, 74.0, 12.2, 14.0, 19.6),
    ("peugeot_e2008_54", "Peugeot", "e-2008", "54 kWh (156 PS)", 50.8, 1625, True, 11.0, 100.0, 74.0, 13.2, 15.1, 21.4),
    ("peugeot_e3008_73", "Peugeot", "e-3008", "73 kWh", 73.0, 2180, True, 11.0, 160.0, 102.0, 14.6, 16.6, 23.0),
    ("opel_corsa_e_51", "Opel", "Corsa Electric", "51 kWh", 48.1, 1545, True, 11.0, 100.0, 74.0, 12.3, 14.1, 19.8),
    ("fiat_500e_42", "Fiat", "500e", "42 kWh (37.3 kWh netto)", 37.3, 1440, False, 11.0, 85.0, 62.0, 11.8, 13.8, 20.0),
    ("citroen_ec3_44", "Citroën", "ë-C3", "44 kWh", 44.0, 1490, False, 11.0, 100.0, 68.0, 12.8, 14.8, 21.4),
    # --- MG / BYD / Porsche / XPeng ---
    ("mg_4_64", "MG", "MG4 Electric", "Standard / Luxury (61.7 kWh)", 61.7, 1760, True, 11.0, 140.0, 98.0, 13.4, 15.2, 21.2),
    ("mg_4_77", "MG", "MG4 Electric", "Extended Range (74.4 kWh)", 74.4, 1825, True, 11.0, 144.0, 102.0, 13.6, 15.4, 21.4),
    ("byd_atto3_60", "BYD", "Atto 3", "60.5 kWh", 60.5, 1825, True, 11.0, 88.0, 66.0, 14.0, 16.0, 22.8),
    ("byd_seal_82", "BYD", "Seal", "Design / Excellence (82.5 kWh)", 82.5, 2130, True, 11.0, 150.0, 106.0, 13.6, 15.2, 20.6),
    ("byd_dolphin_60", "BYD", "Dolphin", "60.4 kWh", 60.4, 1733, True, 11.0, 88.0, 68.0, 13.0, 14.8, 20.8),
    ("porsche_taycan_97", "Porsche", "Taycan", "Performance Plus (97 kWh)", 97.0, 2320, True, 11.0, 320.0, 230.0, 14.8, 16.4, 21.8),
    ("porsche_macan_95", "Porsche", "Macan Electric", "4 / 4S (95 kWh)", 95.0, 2405, True, 11.0, 270.0, 195.0, 15.2, 17.0, 23.4),
    ("xpeng_g6_lr_87", "XPeng", "G6", "Long Range (87.5 kWh, 800V)", 87.5, 2100, True, 11.0, 280.0, 195.0, 14.0, 15.8, 22.0),
)


def validate_profile(profile: dict[str, Any]) -> bool:
    """Validate physical plausibility of a vehicle profile."""
    try:
        cap = float(profile["usable_kwh"])
        wt = float(profile["weight_kg"])
        u = float(profile["ref_urban"])
        r = float(profile["ref_rural"])
        m = float(profile["ref_motorway_130"])
        dc_avg = float(profile["dc_avg_10_80_kw"])
    except (KeyError, TypeError, ValueError):
        return False
    if not (15.0 <= cap <= 220.0):
        return False
    if not (850.0 <= wt <= 3800.0):
        return False
    if not (9.0 <= u <= 30.0 and 10.0 <= r <= 32.0 and 14.0 <= m <= 40.0):
        return False
    if r > m or u > m:
        return False
    if not (18.0 <= dc_avg <= 350.0):
        return False
    return True


def _build_dc_curve(dc_peak_kw: float, dc_avg_10_80_kw: float) -> list[tuple[float, float]]:
    """Construct a plausible 5%-step DC reference curve anchored to peak & 10-80% average kW."""
    raw = [(float(s), round(dc_peak_kw * frac, 1)) for s, frac in DEFAULT_DC_SHAPE]
    # Scale gently so 10-80% average matches dc_avg_10_80_kw within physical bounds
    in_win = [kw for s, kw in raw if 10.0 <= s <= 80.0]
    raw_avg = sum(in_win) / max(1, len(in_win))
    if raw_avg > 1.0:
        scale = max(0.70, min(1.30, dc_avg_10_80_kw / raw_avg))
        out = [(s, round(min(dc_peak_kw, max(10.0, kw * scale)), 1)) for s, kw in raw]
        return out
    return raw


# Measured custom 5%-step DC curves for vehicles whose peak occurs later than 15-20% SoC
_CUSTOM_DC_CURVES: dict[str, tuple[tuple[float, float], ...]] = {
    "cupra_raval_52": (
        (10.0, 65.0), (15.0, 68.0), (20.0, 70.0), (25.0, 72.0), (30.0, 73.0),
        (35.0, 84.0), (40.0, 95.0), (45.0, 106.0), (50.0, 110.0), (55.0, 112.0),
        (60.0, 113.0), (65.0, 112.0), (70.0, 108.0), (75.0, 97.0), (80.0, 82.0),
        (85.0, 60.0), (90.0, 40.0), (95.0, 22.0),
    ),
}

# Real-world battery-to-wheel uplift applied uniformly over the norm/WLTP-oriented
# baseline entries in _RAW_PROFILES so all vehicles start on realistic 20 °C values
# (calibrated against EV Database real-world figures, without double-counting cold/winter tires).
REALWORLD_UPLIFT_URBAN = 1.05
REALWORLD_UPLIFT_RURAL = 1.06
REALWORLD_UPLIFT_MOTORWAY_130 = 1.05

EV_CATALOG: dict[str, dict[str, Any]] = {}
for _row in _RAW_PROFILES:
    (
        _pid, _make, _model, _variant, _cap, _wt, _hp,
        _ac_kw, _dc_pk, _dc_avg, _ref_u, _ref_r, _ref_m,
    ) = _row
    _real_u = round(float(_ref_u) * REALWORLD_UPLIFT_URBAN, 1)
    _real_r = round(float(_ref_r) * REALWORLD_UPLIFT_RURAL, 1)
    _real_m = round(float(_ref_m) * REALWORLD_UPLIFT_MOTORWAY_130, 1)
    _prof = {
        "id": _pid,
        "make": _make,
        "model": _model,
        "variant": _variant,
        "label": f"{_make} {_model} – {_variant}",
        "usable_kwh": float(_cap),
        "weight_kg": float(_wt),
        "has_heat_pump": bool(_hp),
        "ac_max_kw": float(_ac_kw),
        "dc_peak_kw": float(_dc_pk),
        "dc_avg_10_80_kw": float(_dc_avg),
        "ref_urban": _real_u,
        "ref_rural": _real_r,
        "ref_motorway_130": _real_m,
        "legacy_ref_urban": float(_ref_u),
        "legacy_ref_rural": float(_ref_r),
        "legacy_ref_motorway_130": float(_ref_m),
        "dc_curve": list(_CUSTOM_DC_CURVES[_pid]) if _pid in _CUSTOM_DC_CURVES else _build_dc_curve(float(_dc_pk), float(_dc_avg)),
    }
    if validate_profile(_prof):
        EV_CATALOG[_pid] = _prof


def get_profile(profile_id: str | None) -> dict[str, Any] | None:
    if not profile_id:
        return None
    return EV_CATALOG.get(str(profile_id).strip().lower())


def get_catalog_select_options(lang: str = "de") -> list[dict[str, str]]:
    custom_lbl = {
        "de": "Benutzerdefiniert (eigene Werte)",
        "en": "Custom (manual specs)",
        "fr": "Personnalisé (valeurs manuelles)",
        "es": "Personalizado (valores manuales)",
        "pt": "Personalizado (valores manuais)",
    }.get(lang, "Custom (manual specs)")
    opts = [{"value": "custom", "label": custom_lbl}]
    for pid, p in sorted(EV_CATALOG.items(), key=lambda kv: kv[1]["label"].lower()):
        opts.append({"value": pid, "label": p["label"]})
    return opts


def suggest_profile_id(vehicle_name: str | None) -> str:
    """Best-effort initial match of a vehicle name to a catalog profile (returns 'custom' if unsure)."""
    name = str(vehicle_name or "").strip().lower()
    if not name:
        return "custom"
    tokens = set(re.findall(r"[a-z0-9]+", name))
    best_id = "custom"
    best_score = 0
    for pid, p in EV_CATALOG.items():
        score = 0
        mk = p["make"].lower()
        md = p["model"].lower()
        var_low = p["variant"].lower()
        if mk in name:
            score += 2
        if md in name:
            score += 4
        if score >= 4:
            if "awd" in tokens and "awd" in var_low:
                score += 2
            if "rwd" in tokens and "rwd" in var_low:
                score += 2
            if ("er" in tokens or "extended" in tokens) and "extended" in var_low:
                score += 2
            if ("lr" in tokens or "long" in tokens) and "long range" in var_low:
                score += 2
            if ("sr" in tokens or "standard" in tokens) and "standard" in var_low:
                score += 2
            if "gtx" in tokens and "gtx" in var_low:
                score += 2
            for num_tok in ("52", "58", "60", "64", "75", "77", "79", "85", "86", "87", "95", "97"):
                if num_tok in tokens and num_tok in var_low:
                    score += 2
            if score > best_score:
                best_score = score
                best_id = pid
    return best_id
