# Created by Meng Kong on 7/23/2026 to update site_configurations_ph2 equipment sizes from design loads.
# This script automates the sizing logic for
# AC:
#     Q_ac_design = (-0.000026*T_cool^2 + 0.000027*T_cool + 1.157872) * AC_size_MBH
#     choose the smallest AC_size_MBH with Q_ac_design / Q_cool_design >= 1.15
# CS HP:
#     Q_cs_hp_design = (-0.000026*T_cool^2 - 0.00004*T_cool + 1.181909) * CS_HP_size_MBH
#     choose the smallest CS_HP_size_MBH with Q_cs_hp_design / Q_cool_design >= 1.15
# HS HP:
#     Q_hs_hp_design = (0.00327*T_heat^2 + 0.596*T_heat + 24.3) * HS_HP_size_MBH / 60
#     choose the smallest 6-MBH increment with Q_hs_hp_design / Q_heat_design >= 1.15,
#     capped at 60 MBH.
# ccASHP:
#     Q_ccashp_cool_design = (-0.0000246*T_cool^2 + 0.000846*T_cool + 1) * ccASHP_size_MBH
#     Q_ccashp_heat_design = (0.34*T_heat + 28) * ccASHP_size_MBH / 48
#     solve required size from heating load:
#     ccASHP_size_MBH = Q_heat_design * 1.0 * 48 / (0.34*T_heat + 28)
#     final size = smallest 6-MBH increment greater than or equal to the required size,
#     capped at 60 MBH. The script logs whether the 60-MBH cap prevents the selected
#     size from meeting the heating design load.
# 
# Modified by Meng Kong on 8/4/2026 to 
# 1. add a plot to summarize the size of AC, CS HP, HS HP, and ccASHP and design cooling 
# and heating loads for each location and vintage year.
# 2. optionally size ccASHP from the design cooling load when the design heating load is 
# lower than the design cooling load.
#
# Modified by Meng Kong on 8/14/2026 to manually change the final size of each equipment
# to make sure the Max Cooling Load / Capacity < 1
#
# Modified by Meng Kong on 9/21/2026 to:
# 1. Expand the 1800-sqft site-configuration template to 1800, 2400, and 3000 sqft.
# 2. Auto-size furnace in 5-MBH increments to a 1.40 heating sizing factor, with a 40-MBH 
# minimum and 120-MBH maximum.
# 3. Auto-size HS HP in 6-MBH increments to a 1.15 heating sizing factor, capped at 60 MBH.
# 4. Add COP King and Mild Master ccASHP sizing using product-specific heating/cooling 
# capacity curves.
#
# Modified by Meng Kong on 9/22/2026 to:
# 1. Add total installed furnace, central AC, and regular ASHP cost calculations.
# These furnace/AC/regular-HP equations were subsequently updated to use REMDB-based
# regressions supplied for furnace AFUE/size, SEER-14 AC, and SEER-15 regular ASHP.
# 2. Add total installed cost estimates for ccASHP, COP King, and Mild Master using
# NEEA (VSHP Levelized Cost Tool v1.37 1) -specified labor, parts, equipment, permit, 
# other-cost, and dealer-markup assumptions.
# 3. Costs are calculated from the final equipment sizes after automatic sizing and any 
# manual override.
# 4. Costs are expressed in USD.
#
# Modified by Meng Kong on 9/23/2026 to:
# 1. Enforce HP_HS_sz >= HP_CS_sz for the same location, vintage, and floor area.
# After automatic sizing and any manual size overrides, if HS HP is smaller than
# the corresponding CS HP, set HS HP size equal to the CS HP size.
#
# Modified by Meng Kong on 9/24/2026 to:
# 1. Remove redundant baseline-specific rows from the site-configuration output.
# Equipment sizes and equipment-level installed costs are independent of the selected
# furnace baseline in this script, so each location + vintage + floor area now appears
# only once instead of once for AFUE-95% and once for AFUE-80%.
# 2. Keep baseline_system as a user-editable field (default AFUE-95%) for Script 6.
# Changing baseline_system later does not require rerunning Script 5.
# 3. Override the size for a few cases to make sure the system will provide enough 
# cooling capacity.


from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Any
import matplotlib
matplotlib.use("Agg")  # Save figures without opening an interactive window.
import matplotlib.pyplot as plt

import numpy as np
import pandas as pd


# -----------------------------------------------------------------------------
# User-editable file paths
# -----------------------------------------------------------------------------

# Default original site configuration file
DEFAULT_SITE_CONFIG_CSV = Path("site_configurations_ph2_original.csv")
DEFAULT_DESIGN_SELECTION_CSV = Path(
    "Energy Simulation/Load_Fit_Results_All_Sizes/all_files_design_condition_selection.csv"
)

# Default output file
DEFAULT_OUTPUT_CSV = Path("site_configurations_ph2.csv")
DEFAULT_LOG_CSV = None  # None means: create log name from output filename.

# Summary plot output. None means: create plot name from output filename.
DEFAULT_SIZING_SUMMARY_PLOT_PNG = None
SAVE_SIZING_SUMMARY_PLOT = True
SIZING_SUMMARY_PLOT_DPI = 300


# -----------------------------------------------------------------------------
# Sizing assumptions
# -----------------------------------------------------------------------------

# Building sizes to generate from the existing 1800-sqft site configuration rows.
BUILDING_SIZES_SQFT = (1800, 2400, 3000)
BUILDING_SIZE_COL = "floor_area_sqft"

# AC and CS HP cooling-size factor threshold.
COOLING_SIZE_FACTOR_MIN = 1.15

# AC / CS HP / HS HP / ccASHP family size increment.
SIZE_INCREMENT_MBH = 6.0

# Furnace sizing.
FURNACE_SIZE_FACTOR_MIN = 1.40
FURNACE_SIZE_INCREMENT_MBH = 5.0
FURNACE_MIN_SIZE_MBH = 40.0
FURNACE_MAX_SIZE_MBH = 120.0

# REMDB-based furnace / AC / regular ASHP cost equations.
#
# Furnace size is in MBH and AFUE is entered as percent (80, 90, or 95):
#     Cost = 6.45 * Furnace_size_MBH + 43.25 * AFUE - 2780 + 2217.753
#
# Central AC uses nominal tons and SEER = 14:
#     Cost = 492.415238 * Ton + 14.210476 * 14 + 2025.375721 + 2309.712963
#
# CS HP and HS HP use nominal tons and SEER = 15:
#     Cost = 817.051429 * Ton + 402.025714 * 15 - 1972.905453
#
# Cost output column names use a generic _USD suffix; no dollar year is embedded
# in the column name.
MBH_PER_TON = 12.0

REMDB_FURNACE_COST_PER_MBH = 6.45
REMDB_FURNACE_COST_PER_AFUE_POINT = 43.25
REMDB_FURNACE_COST_INTERCEPT = -2780.0 + 2217.753

REMDB_AC_COST_PER_TON = 492.415238
REMDB_AC_COST_PER_SEER_POINT = 14.210476
REMDB_AC_SEER = 14.0
REMDB_AC_COST_INTERCEPT = 2025.375721 + 2309.712963

REMDB_REGULAR_HP_COST_PER_TON = 817.051429
REMDB_REGULAR_HP_COST_PER_SEER_POINT = 402.025714
REMDB_REGULAR_HP_SEER = 15.0
REMDB_REGULAR_HP_COST_INTERCEPT = -1972.905453

# ccASHP / COP King / Mild Master total installed cost assumptions.
#
# Total installed cost for each product:
#     Total Cost = (Labor + Parts + Equipment + Permit + Other) / (1 - Dealer Mark Up)
#
# Shared assumptions:
#     Labor = $1,440
#     Parts = $800
#     Other = $200
#     Dealer Mark Up = 35%
#
# Product-specific equipment costs:
#     ccASHP Equipment = 37.667 * ccASHP_size_MBH + 2708
#     COP King Equipment = 40.0 * COPKing_size_MBH + 3545
#     Mild Master Equipment = 37.667 * MildMaster_size_MBH + 2708
#
# Permit:
#     ccASHP = $0
#     COP King = 5% * (Labor + Parts + Equipment)
#     Mild Master = 5% * (Labor + Parts + Equipment)
#
# Cost output columns use a generic _USD suffix.
CCASHP_FAMILY_LABOR_COST_USD = 1440.0
CCASHP_FAMILY_PARTS_COST_USD = 800.0
CCASHP_FAMILY_OTHER_COST_USD = 200.0
CCASHP_FAMILY_DEALER_MARKUP = 0.35

CCASHP_EQUIPMENT_COST_PER_MBH_USD = 37.667
CCASHP_EQUIPMENT_COST_FIXED_USD = 2708.0

COPKING_EQUIPMENT_COST_PER_MBH_USD = 40.0
COPKING_EQUIPMENT_COST_FIXED_USD = 3545.0

MILDMASTER_EQUIPMENT_COST_PER_MBH_USD = 37.667
MILDMASTER_EQUIPMENT_COST_FIXED_USD = 2708.0

CCASHP_PERMIT_RATE = 0.0
COPKING_PERMIT_RATE = 0.05
MILDMASTER_PERMIT_RATE = 0.05

# HS HP heating sizing.
HS_HP_HEATING_SIZE_FACTOR_MIN = 1.15
HS_HP_SIZE_INCREMENT_MBH = 6.0
HS_HP_MAX_SIZE_MBH = 60.0

# ccASHP family sizing.
CCASHP_HEATING_SIZE_FACTOR_MIN = 1.00
CCASHP_HEATING_SIZE_FACTOR_PREFERRED_MAX = 1.15
CCASHP_COOLING_SIZE_FACTOR = 1.15
CCASHP_MAX_SIZE_MBH = 60.0

# If True, size each ccASHP family member from cooling instead of heating in
# warm climates where design heating load is lower than design cooling load.
CCASHP_USE_COOLING_BASED_SIZING_WHEN_COOLING_LOAD_DOMINATES = True

# Column names in site_configurations_ph2.
SITE_NAME_COL = "site_name"
BASELINE_SYSTEM_COL = "baseline_system"
DEFAULT_BASELINE_SYSTEM = "AFUE-95%"
FURNACE_SIZE_COL = "Furnace_sz"
AC_SIZE_COL = "AC_sz"
CS_HP_SIZE_COL = "HP_CS_sz"
HS_HP_SIZE_COL = "HP_HS_sz"
CCASHP_SIZE_COL = "ccASHP_sz"
COPKING_SIZE_COL = "COPKing_sz"
MILDMASTER_SIZE_COL = "MildMaster_sz"

# Furnace total installed cost columns.
FURNACE_80_COST_COL = "Furnace80_total_cost_USD"
FURNACE_90_COST_COL = "Furnace90_total_cost_USD"
FURNACE_95_COST_COL = "Furnace95_total_cost_USD"

# SEER 14 central AC total installed cost column.
AC_SEER14_COST_COL = "AC_SEER14_total_cost_USD"

# Regular ducted ASHP total installed cost columns.
CS_HP_COST_COL = "HP_CS_total_cost_USD"
HS_HP_COST_COL = "HP_HS_total_cost_USD"

# ccASHP-family total installed cost columns.
# Dollar year is not specified in the user-provided cost assumptions.
CCASHP_TOTAL_COST_COL = "ccASHP_total_cost_USD"
COPKING_TOTAL_COST_COL = "COPKing_total_cost_USD"
MILDMASTER_TOTAL_COST_COL = "MildMaster_total_cost_USD"

# Legacy strategy-level cost columns from the old site-configuration template.
# These are no longer used by Script 6 because strategy installed costs are
# assembled there from the equipment-level total installed-cost columns above.
LEGACY_STRATEGY_COST_COLUMNS = [
    "AFUE-80%",
    "AFUE-90%",
    "AFUE-95%",
    "Hybrid 1 Smart Control-Cost",
    "Hybrid 1 Smart Control-Emission",
    "Hybrid 1 Switchover-40°F",
    "Hybrid 2 Smart Control-Cost",
    "Hybrid 2 Smart Control-Emission",
    "Hybrid 2 Switchover-10°F",
    "Hybrid 2 Switchover-20°F",
    "Hybrid 2 Switchover-30°F",
    "Hybrid 2 Switchover-40°F",
    "9 HSPF ASHP",
    "10.5 HSPF ccASHP",
]

# Optional manual final-size overrides applied AFTER the automatic sizing logic.
# Key format:
#     (location_key, vintage_year, floor_area_sqft)
#
# Existing manual AC / CS HP overrides are retained for the original 1800-sqft
# cases only. Add separate 2400/3000 entries later only if QA shows they are needed.
MANUAL_FINAL_SIZE_OVERRIDES_MBH_BY_SITE_KEY: dict[
    tuple[str, int, int], dict[str, float]
] = {
    # -------------------------------------------------------------------------
    # Bend
    # -------------------------------------------------------------------------
    ("bend", 1980, 1800): {"AC_sz": 42, "HP_CS_sz": 42},
    ("bend", 1980, 2400): {"AC_sz": 48, "HP_CS_sz": 48},
    ("bend", 1980, 3000): {"AC_sz": 54, "HP_CS_sz": 48},

    ("bend", 2006, 1800): {"AC_sz": 24},
    ("bend", 2006, 2400): {"AC_sz": 24, "HP_CS_sz": 24},
    ("bend", 2006, 3000): {"AC_sz": 24, "HP_CS_sz": 24},

    # -------------------------------------------------------------------------
    # Chicago
    # -------------------------------------------------------------------------
    ("chicago", 1980, 1800): {"AC_sz": 36, "HP_CS_sz": 36},
    ("chicago", 1980, 2400): {"AC_sz": 42, "HP_CS_sz": 42},
    ("chicago", 1980, 3000): {"AC_sz": 48, "HP_CS_sz": 42},

    # -------------------------------------------------------------------------
    # Long Branch
    # -------------------------------------------------------------------------
    ("longbranch", 1980, 3000): {"HP_CS_sz": 42},

    # -------------------------------------------------------------------------
    # Minneapolis
    # -------------------------------------------------------------------------
    ("minneapolis", 1980, 1800): {"AC_sz": 42, "HP_CS_sz": 42},
    ("minneapolis", 1980, 2400): {"AC_sz": 48, "HP_CS_sz": 48},
    ("minneapolis", 1980, 3000): {"AC_sz": 54, "HP_CS_sz": 48},

    # -------------------------------------------------------------------------
    # Toronto
    # -------------------------------------------------------------------------
    ("toronto", 1980, 1800): {"AC_sz": 30, "HP_CS_sz": 30},
    ("toronto", 1980, 2400): {"HP_CS_sz": 30},
    ("toronto", 1980, 3000): {"AC_sz": 36, "HP_CS_sz": 36},

    # -------------------------------------------------------------------------
    # Vancouver
    # -------------------------------------------------------------------------
    ("vancouver", 1980, 1800): {"AC_sz": 36, "HP_CS_sz": 36},
    ("vancouver", 1980, 2400): {"AC_sz": 42, "HP_CS_sz": 42},
    ("vancouver", 1980, 3000): {"AC_sz": 48, "HP_CS_sz": 42},

    ("vancouver", 2006, 1800): {"AC_sz": 18},
    ("vancouver", 2006, 2400): {"AC_sz": 18, "HP_CS_sz": 18},
    ("vancouver", 2006, 3000): {"AC_sz": 18, "HP_CS_sz": 18},
}

MANUAL_FINAL_SIZE_OVERRIDE_COLUMNS = {
    FURNACE_SIZE_COL,
    AC_SIZE_COL,
    CS_HP_SIZE_COL,
    HS_HP_SIZE_COL,
    CCASHP_SIZE_COL,
    COPKING_SIZE_COL,
    MILDMASTER_SIZE_COL,
}

MANUAL_FINAL_SIZE_OVERRIDE_LOG_LABELS = {
    FURNACE_SIZE_COL: "Furnace",
    AC_SIZE_COL: "AC",
    CS_HP_SIZE_COL: "HP_CS",
    HS_HP_SIZE_COL: "HP_HS",
    CCASHP_SIZE_COL: "ccASHP",
    COPKING_SIZE_COL: "COPKing",
    MILDMASTER_SIZE_COL: "MildMaster",
}

# -----------------------------------------------------------------------------
# Matching helpers
# -----------------------------------------------------------------------------

def normalize_match_key(value: Any) -> str:
    """Normalize names for tolerant matching between files and site names."""
    text = str(value).lower().strip()
    text = re.sub(r"\.(xlsx|xls|csv)$", "", text)
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def extract_vintage(value: Any) -> int | None:
    """Extract building vintage year from site/file text."""
    text = str(value)
    match = re.search(r"(?<!\d)(1980|2006)(?!\d)", text)
    if not match:
        return None
    return int(match.group(1))


def extract_location_key(value: Any) -> str:
    """Extract a normalized city/location key from a site name or simulation file name.

    This intentionally uses the city name only so that labels such as:
        Vancouver_BC_2022_2006_HYB95
        Vancouver_CA_2022_2006
        Vancouver, Canada 2022 2006
    can match each other as Vancouver + vintage.
    """
    text = Path(str(value)).stem

    # Remove common trailing strategy/building tokens.
    text = re.sub(r"_HYB\d+$", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\bHYB\d+\b", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\bRD\b", "", text, flags=re.IGNORECASE)

    # Keep the location part before weather year/vintage.
    if "_2022_" in text:
        location_text = text.split("_2022_", 1)[0]
    else:
        location_text = re.split(r"(?<!\d)(1980|2006)(?!\d)", text)[0]

    # Use only the city part before state/province/country.
    # Examples:
    #   Vancouver_BC -> Vancouver
    #   Vancouver_CA -> Vancouver
    #   Vancouver, Canada -> Vancouver
    #   Chicago_IL -> Chicago
    city_text = re.split(r"[_,-]+", location_text.strip())[0]

    return normalize_match_key(city_text)


def extract_floor_area_sqft(value: Any) -> int | None:
    """Extract floor area such as 1800sqft, 2400sqft, or 3000sqft from text."""
    text = str(value)
    match = re.search(r"(?<!\d)(1800|2400|3000)\s*sqft(?!\d)", text, flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def add_or_replace_floor_area_in_site_name(site_name: str, floor_area_sqft: int) -> str:
    """Return a site_name with _<floor_area>sqft inserted before the HYB tag."""
    stem = str(site_name).strip()

    # Remove an existing size token first.
    stem = re.sub(
        r"_(?:1800|2400|3000)sqft(?=_HYB\d+$|$)",
        "",
        stem,
        flags=re.IGNORECASE,
    )

    match = re.search(r"(_HYB\d+)$", stem, flags=re.IGNORECASE)
    if match:
        return f"{stem[:match.start()]}_{int(floor_area_sqft)}sqft{match.group(1)}"
    return f"{stem}_{int(floor_area_sqft)}sqft"



def strip_baseline_variant_suffix(site_name: Any) -> str:
    """Remove legacy _HYB95 / _HYB80 suffixes from a site name."""
    return re.sub(
        r"_HYB(?:95|80)$",
        "",
        str(site_name).strip(),
        flags=re.IGNORECASE,
    )


def collapse_baseline_site_variants(site_df: pd.DataFrame) -> pd.DataFrame:
    """Keep one row per location/vintage/floor-area combination.

    Equipment sizing and equipment-level installed-cost calculations in this
    script do not depend on baseline_system. Legacy templates can therefore
    contain redundant AFUE-95% and AFUE-80% rows for the same physical site.

    Behavior:
      - Remove legacy _HYB95 / _HYB80 suffixes from site_name.
      - If duplicate baseline rows exist for the same site, keep one row.
      - Prefer DEFAULT_BASELINE_SYSTEM when both AFUE-95% and AFUE-80% rows
        are present.
      - If only one row exists, preserve its current baseline_system value.
      - Keep baseline_system in the output so Script 6 can use it as a
        user-editable choice without rerunning Script 5.
    """
    out = site_df.copy()

    if SITE_NAME_COL not in out.columns:
        raise ValueError(
            f"Site configuration CSV is missing required column: {SITE_NAME_COL}"
        )

    out["_canonical_site_name"] = out[SITE_NAME_COL].apply(
        strip_baseline_variant_suffix
    )

    selected_rows: list[pd.Series] = []

    for canonical_name, group in out.groupby(
        "_canonical_site_name",
        sort=False,
        dropna=False,
    ):
        chosen_group = group

        if BASELINE_SYSTEM_COL in group.columns:
            preferred = group.loc[
                group[BASELINE_SYSTEM_COL].astype(str).str.strip()
                == DEFAULT_BASELINE_SYSTEM
            ]
            if not preferred.empty:
                chosen_group = preferred

        chosen = chosen_group.iloc[0].copy()
        chosen[SITE_NAME_COL] = canonical_name

        if len(group) > 1:
            chosen[BASELINE_SYSTEM_COL] = DEFAULT_BASELINE_SYSTEM
        elif BASELINE_SYSTEM_COL not in chosen.index or pd.isna(
            chosen.get(BASELINE_SYSTEM_COL, np.nan)
        ):
            chosen[BASELINE_SYSTEM_COL] = DEFAULT_BASELINE_SYSTEM

        if "duplicate_site_name" in chosen.index:
            chosen["duplicate_site_name"] = 0

        selected_rows.append(chosen)

    collapsed = pd.DataFrame(selected_rows).drop(
        columns=["_canonical_site_name"],
        errors="ignore",
    )

    return collapsed.reset_index(drop=True)


def expand_site_configurations_for_building_sizes(site_df: pd.DataFrame) -> pd.DataFrame:
    """Expand the original site configuration rows to 1800/2400/3000 sqft.

    If floor_area_sqft already exists and contains valid values, the table is
    treated as already expanded and is returned after normalizing site names.
    Otherwise, each existing row is treated as the 1800-sqft template and is
    cloned for every size in BUILDING_SIZES_SQFT.
    """
    out = site_df.copy()

    if BUILDING_SIZE_COL in out.columns:
        parsed = pd.to_numeric(out[BUILDING_SIZE_COL], errors="coerce")
        if parsed.notna().all():
            out[BUILDING_SIZE_COL] = parsed.astype(int)
            out[SITE_NAME_COL] = [
                add_or_replace_floor_area_in_site_name(name, size)
                for name, size in zip(out[SITE_NAME_COL], out[BUILDING_SIZE_COL])
            ]
            return out

    expanded_rows = []
    for _, row in out.iterrows():
        for floor_area in BUILDING_SIZES_SQFT:
            new_row = row.copy()
            new_row[BUILDING_SIZE_COL] = floor_area
            new_row[SITE_NAME_COL] = add_or_replace_floor_area_in_site_name(
                str(row[SITE_NAME_COL]),
                floor_area,
            )
            expanded_rows.append(new_row)

    return pd.DataFrame(expanded_rows).reset_index(drop=True)


def extract_site_key(value: Any) -> tuple[str, int, int] | None:
    """Return (location_key, vintage_year, floor_area_sqft) from site/file text."""
    vintage = extract_vintage(value)
    location_key = extract_location_key(value)
    floor_area = extract_floor_area_sqft(value)
    if vintage is None or not location_key or floor_area is None:
        return None
    return location_key, vintage, floor_area


def find_matching_design_record(
    site_name: str,
    design_records: dict[tuple[str, int, int], dict[str, Any]],
) -> dict[str, Any] | None:
    """Find design-load record using location + vintage + floor area."""
    site_key = extract_site_key(site_name)
    if site_key is None:
        return None

    if site_key in design_records:
        return design_records[site_key]

    site_loc, site_vintage, site_floor_area = site_key
    candidates = []
    for (design_loc, design_vintage, design_floor_area), record in design_records.items():
        if design_vintage != site_vintage or design_floor_area != site_floor_area:
            continue
        if site_loc in design_loc or design_loc in site_loc:
            candidates.append(record)

    if len(candidates) == 1:
        return candidates[0]
    return None

    if site_key in design_records:
        return design_records[site_key]

    # Fallback tolerant match: same vintage and one normalized location key contains the other.
    site_loc, site_vintage = site_key
    candidates = []
    for (design_loc, design_vintage), record in design_records.items():
        if design_vintage != site_vintage:
            continue
        if site_loc in design_loc or design_loc in site_loc:
            candidates.append(record)

    if len(candidates) == 1:
        return candidates[0]
    return None


# -----------------------------------------------------------------------------
# Column lookup helpers
# -----------------------------------------------------------------------------

def first_existing_column(df: pd.DataFrame, candidates: list[str]) -> str | None:
    """Return the first candidate column that exists in df."""
    for column in candidates:
        if column in df.columns:
            return column
    return None


def value_from_first_existing_column(row: pd.Series, candidates: list[str]) -> float:
    """Read a numeric value from the first existing, non-empty candidate column."""
    for column in candidates:
        if column in row.index:
            value = pd.to_numeric(row[column], errors="coerce")
            if np.isfinite(value):
                return float(value)
    return np.nan


# -----------------------------------------------------------------------------
# Sizing formulas from the workbook
# -----------------------------------------------------------------------------

def ac_cooling_capacity_at_design_mbh(rated_size_mbh: float, cooling_design_oat_f: float) -> float:
    """AC total cooling capacity at cooling design OAT, MBH."""
    return ac_cooling_capacity_factor(cooling_design_oat_f) * rated_size_mbh


def cs_hp_cooling_capacity_at_design_mbh(rated_size_mbh: float, cooling_design_oat_f: float) -> float:
    """CS HP total cooling capacity at cooling design OAT, MBH."""
    return cs_hp_cooling_capacity_factor(cooling_design_oat_f) * rated_size_mbh


def ccashp_cooling_capacity_at_design_mbh(
    nominal_cooling_size_mbh: float,
    cooling_design_oat_f: float,
) -> float:
    """ccASHP total cooling capacity at cooling design OAT, MBH."""
    return ccashp_cooling_capacity_factor(cooling_design_oat_f) * nominal_cooling_size_mbh


def ccashp_heating_capacity_at_design_mbh(
    nominal_cooling_size_mbh: float,
    heating_design_oat_f: float,
) -> float:
    """ccASHP heating capacity at heating design OAT, MBH."""
    return ccashp_heating_capacity_factor(heating_design_oat_f) * nominal_cooling_size_mbh


def solve_nominal_size_from_capacity_factor(
    design_load_mbh: float,
    capacity_factor: float,
    target_size_factor: float,
) -> tuple[float, float, float]:
    """Solve required nominal size directly from design load and capacity factor.

    The capacity equation has the form:
        capacity_at_design = capacity_factor * nominal_size

    To meet the target size factor:
        capacity_at_design / design_load = target_size_factor

    Therefore:
        nominal_size = design_load * target_size_factor / capacity_factor

    Returns:
        nominal_size_mbh, capacity_at_design_mbh, actual_size_factor
    """
    if (
        not np.isfinite(design_load_mbh)
        or design_load_mbh <= 0
        or not np.isfinite(capacity_factor)
        or capacity_factor <= 0
    ):
        return np.nan, np.nan, np.nan

    nominal_size_mbh = design_load_mbh * target_size_factor / capacity_factor
    capacity_at_design_mbh = capacity_factor * nominal_size_mbh
    actual_size_factor = capacity_at_design_mbh / design_load_mbh
    return float(nominal_size_mbh), float(capacity_at_design_mbh), float(actual_size_factor)


def round_up_to_increment(value: float, increment: float = SIZE_INCREMENT_MBH) -> float:
    """Round up to the smallest positive multiple of increment.

    Examples with increment = 6 MBH:
        24.0 -> 24.0
        24.1 -> 30.0
        27.4 -> 30.0
    """
    if not np.isfinite(value) or value <= 0 or not np.isfinite(increment) or increment <= 0:
        return np.nan
    return float(np.ceil(value / increment) * increment)


def apply_max_size(value: float, max_size: float) -> tuple[float, bool]:
    """Cap value at max_size and return (capped_value, was_capped)."""
    if not np.isfinite(value):
        return np.nan, False
    if np.isfinite(max_size) and value > max_size:
        return float(max_size), True
    return float(value), False


def furnace_total_installed_cost_remdb(
    furnace_size_mbh: float,
    afue_percent: float,
) -> float:
    """Calculate REMDB-based furnace cost from final size and AFUE percent."""
    if not np.isfinite(furnace_size_mbh) or furnace_size_mbh <= 0:
        return np.nan
    if not np.isfinite(afue_percent) or afue_percent <= 0:
        return np.nan

    return float(
        REMDB_FURNACE_COST_PER_MBH * furnace_size_mbh
        + REMDB_FURNACE_COST_PER_AFUE_POINT * afue_percent
        + REMDB_FURNACE_COST_INTERCEPT
    )


def add_furnace_cost_columns(site_df: pd.DataFrame) -> None:
    """Add REMDB-based 80%, 90%, and 95% AFUE furnace cost columns.

    Costs are based on the final Furnace_sz values after all automatic sizing
    and manual overrides have been applied. AFUE is entered as percent.
    """
    furnace_sizes = pd.to_numeric(site_df[FURNACE_SIZE_COL], errors="coerce")
    valid_size = np.isfinite(furnace_sizes) & (furnace_sizes > 0)

    for afue, cost_col in [
        (80.0, FURNACE_80_COST_COL),
        (90.0, FURNACE_90_COST_COL),
        (95.0, FURNACE_95_COST_COL),
    ]:
        site_df[cost_col] = np.where(
            valid_size,
            REMDB_FURNACE_COST_PER_MBH * furnace_sizes
            + REMDB_FURNACE_COST_PER_AFUE_POINT * afue
            + REMDB_FURNACE_COST_INTERCEPT,
            np.nan,
        )


def add_ac_cost_column(site_df: pd.DataFrame) -> None:
    """Add REMDB-based SEER 14 central-AC cost from the final AC_sz.

    AC_sz is stored in MBH and is converted to nominal tons using 12 MBH/ton:
        Cost = 492.415238 * Ton
               + 14.210476 * 14
               + 2025.375721
               + 2309.712963
    """
    ac_sizes_mbh = pd.to_numeric(site_df[AC_SIZE_COL], errors="coerce")
    valid_size = np.isfinite(ac_sizes_mbh) & (ac_sizes_mbh > 0)
    ac_tons = ac_sizes_mbh / MBH_PER_TON

    site_df[AC_SEER14_COST_COL] = np.where(
        valid_size,
        REMDB_AC_COST_PER_TON * ac_tons
        + REMDB_AC_COST_PER_SEER_POINT * REMDB_AC_SEER
        + REMDB_AC_COST_INTERCEPT,
        np.nan,
    )


def add_regular_hp_cost_columns(site_df: pd.DataFrame) -> None:
    """Add REMDB-based costs for CS HP and HS HP from their final sizes.

    Both are modeled as SEER-15 regular ducted heat pumps. Final nominal size
    is stored in MBH and converted to tons using 12 MBH/ton:
        Cost = 817.051429 * Ton + 402.025714 * 15 - 1972.905453
    """
    hp_cost_specs = [
        (CS_HP_SIZE_COL, CS_HP_COST_COL),
        (HS_HP_SIZE_COL, HS_HP_COST_COL),
    ]

    for size_col, cost_col in hp_cost_specs:
        hp_sizes_mbh = pd.to_numeric(site_df[size_col], errors="coerce")
        valid_size = np.isfinite(hp_sizes_mbh) & (hp_sizes_mbh > 0)
        hp_tons = hp_sizes_mbh / MBH_PER_TON

        site_df[cost_col] = np.where(
            valid_size,
            REMDB_REGULAR_HP_COST_PER_TON * hp_tons
            + REMDB_REGULAR_HP_COST_PER_SEER_POINT * REMDB_REGULAR_HP_SEER
            + REMDB_REGULAR_HP_COST_INTERCEPT,
            np.nan,
        )


def ccashp_family_total_cost_usd(
    size_mbh: float,
    equipment_cost_per_mbh_usd: float,
    equipment_cost_fixed_usd: float,
    permit_rate: float,
) -> float:
    """Calculate total installed cost for one ccASHP-family product.

    Total Cost = (Labor + Parts + Equipment + Permit + Other)
                 / (1 - Dealer Mark Up)

    Permit = permit_rate * (Labor + Parts + Equipment).
    """
    if not np.isfinite(size_mbh) or size_mbh <= 0:
        return np.nan

    equipment_cost = (
        equipment_cost_per_mbh_usd * float(size_mbh)
        + equipment_cost_fixed_usd
    )
    labor_parts_equipment = (
        CCASHP_FAMILY_LABOR_COST_USD
        + CCASHP_FAMILY_PARTS_COST_USD
        + equipment_cost
    )
    permit_cost = permit_rate * labor_parts_equipment

    subtotal_before_markup = (
        labor_parts_equipment
        + permit_cost
        + CCASHP_FAMILY_OTHER_COST_USD
    )

    return float(
        subtotal_before_markup
        / (1.0 - CCASHP_FAMILY_DEALER_MARKUP)
    )


def add_ccashp_family_cost_columns(site_df: pd.DataFrame) -> None:
    """Add total installed cost columns for ccASHP, COP King, and Mild Master.

    Costs are calculated from the FINAL equipment sizes after automatic sizing
    and any manual size overrides.
    """
    cost_specs = [
        (
            CCASHP_SIZE_COL,
            CCASHP_TOTAL_COST_COL,
            CCASHP_EQUIPMENT_COST_PER_MBH_USD,
            CCASHP_EQUIPMENT_COST_FIXED_USD,
            CCASHP_PERMIT_RATE,
        ),
        (
            COPKING_SIZE_COL,
            COPKING_TOTAL_COST_COL,
            COPKING_EQUIPMENT_COST_PER_MBH_USD,
            COPKING_EQUIPMENT_COST_FIXED_USD,
            COPKING_PERMIT_RATE,
        ),
        (
            MILDMASTER_SIZE_COL,
            MILDMASTER_TOTAL_COST_COL,
            MILDMASTER_EQUIPMENT_COST_PER_MBH_USD,
            MILDMASTER_EQUIPMENT_COST_FIXED_USD,
            MILDMASTER_PERMIT_RATE,
        ),
    ]

    for (
        size_col,
        total_cost_col,
        equipment_cost_per_mbh,
        equipment_cost_fixed,
        permit_rate,
    ) in cost_specs:
        sizes = pd.to_numeric(site_df[size_col], errors="coerce")
        site_df[total_cost_col] = sizes.apply(
            lambda size: ccashp_family_total_cost_usd(
                size_mbh=size,
                equipment_cost_per_mbh_usd=equipment_cost_per_mbh,
                equipment_cost_fixed_usd=equipment_cost_fixed,
                permit_rate=permit_rate,
            )
        )


def ac_cooling_capacity_factor(cooling_design_oat_f: float) -> float:
    """AC total-cooling capacity factor at cooling design OAT."""
    return (
        -0.000026 * cooling_design_oat_f**2
        + 0.000027 * cooling_design_oat_f
        + 1.157872
    )


def cs_hp_cooling_capacity_factor(cooling_design_oat_f: float) -> float:
    """CS HP total-cooling capacity factor at cooling design OAT."""
    return (
        -0.000026 * cooling_design_oat_f**2
        - 0.00004 * cooling_design_oat_f
        + 1.181909
    )


def ccashp_cooling_capacity_factor(cooling_design_oat_f: float) -> float:
    """ccASHP total-cooling capacity factor at cooling design OAT."""
    return (
        -0.0000246 * cooling_design_oat_f**2
        + 0.000846 * cooling_design_oat_f
        + 1.0
    )


def ccashp_heating_capacity_factor(heating_design_oat_f: float) -> float:
    """ccASHP heating capacity factor at heating design OAT per nominal cooling MBH."""
    return (0.34 * heating_design_oat_f + 28.0) / 48.0


def hs_hp_heating_capacity_factor(heating_design_oat_f: float) -> float:
    """HS HP heating capacity factor at heating design OAT."""
    factor = (
        0.00327 * heating_design_oat_f**2
        + 0.596 * heating_design_oat_f
        + 24.3
    ) / 60.0
    return max(float(factor), 0.0)


def copking_cooling_capacity_factor(cooling_design_oat_f: float) -> float:
    """COP King ccASHP cooling capacity factor at cooling design OAT."""
    return (
        -0.00030096 * cooling_design_oat_f**2
        + 0.045853 * cooling_design_oat_f
        - 0.63028
    )


def copking_heating_capacity_factor(heating_design_oat_f: float) -> float:
    """COP King ccASHP heating capacity factor at heating design OAT."""
    return (
        -0.000021525 * heating_design_oat_f**2
        + 0.013373 * heating_design_oat_f
        + 0.50922
    )


def mildmaster_cooling_capacity_factor(cooling_design_oat_f: float) -> float:
    """Mild Master ccASHP cooling capacity factor at cooling design OAT."""
    return (
        -0.00047633 * cooling_design_oat_f**2
        + 0.079069 * cooling_design_oat_f
        - 2.1828
    )


def mildmaster_heating_capacity_factor(heating_design_oat_f: float) -> float:
    """Mild Master ccASHP heating capacity factor at heating design OAT."""
    return (
        -0.00010239 * heating_design_oat_f**2
        + 0.014795 * heating_design_oat_f
        + 0.44288
    )


def capacity_at_design_mbh(
    nominal_size_mbh: float,
    capacity_factor: float,
) -> float:
    """Return design-condition capacity from nominal size and capacity factor."""
    if not np.isfinite(nominal_size_mbh) or not np.isfinite(capacity_factor):
        return np.nan
    return float(nominal_size_mbh * capacity_factor)


def size_ccashp_family_member(
    q_heat: float,
    q_cool: float,
    heating_oat: float,
    cooling_oat: float,
    heating_capacity_factor: float,
    cooling_capacity_factor: float,
    use_cooling_based_sizing_when_cooling_load_dominates: bool,
) -> dict[str, Any]:
    """Size one ccASHP family member using the same logic as the current ccASHP."""
    heating_required_size, _, _ = solve_nominal_size_from_capacity_factor(
        q_heat,
        heating_capacity_factor,
        CCASHP_HEATING_SIZE_FACTOR_MIN,
    )
    cooling_required_size, _, _ = solve_nominal_size_from_capacity_factor(
        q_cool,
        cooling_capacity_factor,
        CCASHP_COOLING_SIZE_FACTOR,
    )

    heating_load_lower_than_cooling_load = bool(
        np.isfinite(q_heat)
        and np.isfinite(q_cool)
        and q_heat > 0
        and q_cool > 0
        and q_heat < q_cool
    )

    use_cooling_based_sizing = bool(
        use_cooling_based_sizing_when_cooling_load_dominates
        and heating_load_lower_than_cooling_load
    )

    if use_cooling_based_sizing:
        sizing_basis = "cooling_load_ccashp_cooling_size_factor"
        required_size = cooling_required_size
    else:
        sizing_basis = "heating_load_min_factor"
        required_size = heating_required_size

    rounded_size = round_up_to_increment(required_size, SIZE_INCREMENT_MBH)
    final_size, was_capped = apply_max_size(rounded_size, CCASHP_MAX_SIZE_MBH)

    heat_capacity = capacity_at_design_mbh(final_size, heating_capacity_factor)
    cool_capacity = capacity_at_design_mbh(final_size, cooling_capacity_factor)
    heat_factor = heat_capacity / q_heat if np.isfinite(q_heat) and q_heat > 0 else np.nan
    cool_factor = cool_capacity / q_cool if np.isfinite(q_cool) and q_cool > 0 else np.nan

    return {
        "heating_required_size": heating_required_size,
        "cooling_required_size": cooling_required_size,
        "heating_load_lower_than_cooling_load": heating_load_lower_than_cooling_load,
        "use_cooling_based_sizing": use_cooling_based_sizing,
        "sizing_basis": sizing_basis,
        "required_size": required_size,
        "rounded_size": rounded_size,
        "final_size": final_size,
        "was_capped": was_capped,
        "heat_capacity": heat_capacity,
        "cool_capacity": cool_capacity,
        "heat_factor": heat_factor,
        "cool_factor": cool_factor,
    }

def enforce_hs_hp_not_smaller_than_cs_hp(
    site_df: pd.DataFrame,
    idx: int,
    log_row: dict[str, Any],
) -> None:
    """Ensure final HS HP nominal size is at least the final CS HP size.

    The comparison is made row-by-row, so the CS and HS HP sizes always correspond
    to the same location, vintage, and floor area. This check is applied after any
    manual size overrides so the final site-configuration output satisfies:

        HP_HS_sz >= HP_CS_sz

    If the final CS HP size is larger, HP_HS_sz is raised to exactly HP_CS_sz.
    """
    cs_size = pd.to_numeric(site_df.at[idx, CS_HP_SIZE_COL], errors="coerce")
    hs_size_before = pd.to_numeric(site_df.at[idx, HS_HP_SIZE_COL], errors="coerce")

    log_row["HP_HS_size_before_CS_floor_mbh"] = hs_size_before
    log_row["HP_CS_final_size_used_as_HS_floor_mbh"] = cs_size

    should_raise = bool(
        np.isfinite(cs_size)
        and cs_size > 0
        and np.isfinite(hs_size_before)
        and hs_size_before > 0
        and hs_size_before < cs_size
    )

    if should_raise:
        site_df.at[idx, HS_HP_SIZE_COL] = float(cs_size)

    hs_size_after = pd.to_numeric(site_df.at[idx, HS_HP_SIZE_COL], errors="coerce")
    log_row["HP_HS_was_raised_to_CS_HP_size"] = should_raise
    log_row["HP_HS_size_after_CS_floor_mbh"] = hs_size_after


def apply_manual_final_size_overrides(
    site_df: pd.DataFrame,
    idx: int,
    site_key: tuple[str, int, int] | None,
    log_row: dict[str, Any],
) -> None:
    """Apply optional final equipment-size overrides for one site row."""
    log_row["manual_final_size_override_applied"] = False
    log_row["manual_final_size_override_columns"] = ""

    if site_key is None:
        return

    overrides = MANUAL_FINAL_SIZE_OVERRIDES_MBH_BY_SITE_KEY.get(site_key)
    if not overrides:
        return

    applied_columns: list[str] = []

    for size_col, manual_size in overrides.items():
        if size_col not in MANUAL_FINAL_SIZE_OVERRIDE_COLUMNS:
            raise ValueError(
                f"Unsupported manual final-size override column {size_col!r} for site key {site_key}. "
                f"Use one of: {sorted(MANUAL_FINAL_SIZE_OVERRIDE_COLUMNS)}"
            )

        manual_size = float(manual_size)
        if not np.isfinite(manual_size) or manual_size <= 0:
            raise ValueError(
                f"Manual final-size override for {size_col} and site key {site_key} "
                f"must be a positive finite number. Got: {manual_size!r}"
            )

        label = MANUAL_FINAL_SIZE_OVERRIDE_LOG_LABELS[size_col]
        automatic_size = site_df.at[idx, size_col]
        site_df.at[idx, size_col] = manual_size
        applied_columns.append(size_col)

        log_row[f"{label}_automatic_size_before_manual_override_mbh"] = automatic_size
        log_row[f"{label}_manual_final_size_override_mbh"] = manual_size

    log_row["manual_final_size_override_applied"] = True
    log_row["manual_final_size_override_columns"] = ", ".join(applied_columns)


# -----------------------------------------------------------------------------
# Design-load reader
# -----------------------------------------------------------------------------

def read_design_load_records(
    design_selection_csv: Path,
) -> dict[tuple[str, int, int], dict[str, Any]]:
    """Read design-load records keyed by location + vintage + floor area."""
    design_df = pd.read_csv(design_selection_csv)

    required_cols = {"File", "Selection Type", "Building Size (sqft)"}
    missing = required_cols - set(design_df.columns)
    if missing:
        raise ValueError(
            f"Design selection CSV is missing required columns: {missing}. "
            "Use the combined Script 3 output from Load_Fit_Results_All_Sizes."
        )

    records: dict[tuple[str, int, int], dict[str, Any]] = {}

    for _, row in design_df.iterrows():
        location_key = extract_location_key(row["File"])
        vintage = extract_vintage(row["File"])
        floor_area = pd.to_numeric(row["Building Size (sqft)"], errors="coerce")

        if not location_key or vintage is None or not np.isfinite(floor_area):
            continue

        key = (location_key, int(vintage), int(floor_area))

        record = records.setdefault(
            key,
            {
                "design_file": row["File"],
                "location_key": location_key,
                "vintage": int(vintage),
                "floor_area_sqft": int(floor_area),
            },
        )

        selection_type = str(row["Selection Type"]).lower()

        if "heating" in selection_type:
            record["heating_design_oat_f"] = value_from_first_existing_column(
                row,
                ["Heating Design OAT (F)"],
            )
            record["design_total_heating_load_mbh"] = value_from_first_existing_column(
                row,
                [
                    "Design Total Heating Load (kBtu)",
                    "Design Total Heating Load from Upper Envelope Linear Fit (kBtu)",
                    "Design Total Heating Load from Net Load (kBtu)",
                    "Actual Total Heating Load at Selected Datapoint (kBtu)",
                ],
            )

        elif "cooling" in selection_type:
            record["cooling_design_oat_f"] = value_from_first_existing_column(
                row,
                ["Cooling Design OAT (F)"],
            )
            record["design_total_cooling_load_mbh"] = value_from_first_existing_column(
                row,
                [
                    "Design Total Cooling Load (kBtu)",
                    "Design Total Cooling Load from Upper Envelope Linear Fit (kBtu)",
                    "Design Total Cooling Load from Net Load (kBtu)",
                    "Actual Total Cooling Load at Selected Datapoint (kBtu)",
                ],
            )
            record["design_sensible_cooling_load_mbh"] = value_from_first_existing_column(
                row,
                [
                    "Design Sensible Cooling Load at Closest Actual Hour (kBtu)",
                    "Design Sensible Cooling Load at Same Hour (kBtu)",
                ],
            )
            record["design_latent_cooling_load_mbh"] = value_from_first_existing_column(
                row,
                [
                    "Design Latent Cooling Load at Closest Actual Hour (kBtu)",
                    "Design Latent Cooling Load at Same Hour (kBtu)",
                ],
            )

    return records

# -----------------------------------------------------------------------------
# Plotting helpers
# -----------------------------------------------------------------------------

def default_sizing_summary_plot_path(output_csv: Path) -> Path:
    """Create a default sizing-summary plot filename based on the output CSV."""
    return output_csv.with_name(f"{output_csv.stem}_sizing_summary.png")


def format_site_label_for_plot(site_name: Any) -> str:
    """Create a readable x-axis label: location + vintage + floor area."""
    text = Path(str(site_name)).stem
    vintage = extract_vintage(text)
    floor_area = extract_floor_area_sqft(text)

    if "_2022_" in text:
        location_text = text.split("_2022_", 1)[0]
    else:
        location_text = re.split(r"(?<!\d)(1980|2006)(?!\d)", text)[0]

    location_text = re.sub(r"[_,-]+", " ", location_text).strip()
    location_text = re.sub(r"\s+", " ", location_text)

    parts = [location_text]
    if vintage is not None:
        parts.append(str(vintage))
    if floor_area is not None:
        parts.append(f"{floor_area} sqft")
    return "\n".join(parts)


def plot_sizing_summary(log_df: pd.DataFrame, output_png: Path) -> None:
    """Plot final equipment sizes and design loads in three floor-area subplots.

    Subplot order:
        1. 1800 sqft
        2. 2400 sqft
        3. 3000 sqft

    Bars show selected nominal equipment sizes. Lines show design total cooling
    and heating loads. All three subplots use the same y-axis range so equipment
    sizes and loads can be compared directly across building sizes.
    """
    output_png.parent.mkdir(parents=True, exist_ok=True)

    required_columns = [
        "site_name",
        "status",
        "floor_area_sqft",
        "new_Furnace_sz",
        "new_AC_sz",
        "new_HP_CS_sz",
        "new_HP_HS_sz",
        "new_ccASHP_sz",
        "new_COPKing_sz",
        "new_MildMaster_sz",
        "design_total_cooling_load_mbh",
        "design_total_heating_load_mbh",
    ]
    missing = [column for column in required_columns if column not in log_df.columns]
    if missing:
        raise ValueError(
            "Cannot create sizing summary plot because the sizing log is missing columns: "
            f"{missing}"
        )

    plot_df = log_df.loc[log_df["status"] == "OK", required_columns].copy()

    if plot_df.empty:
        fig, ax = plt.subplots(figsize=(12, 5))
        ax.text(
            0.5,
            0.5,
            "No successfully matched sizing records found.",
            ha="center",
            va="center",
            transform=ax.transAxes,
            fontsize=13,
            fontweight="bold",
        )
        ax.set_axis_off()
        fig.tight_layout()
        fig.savefig(output_png, dpi=SIZING_SUMMARY_PLOT_DPI)
        plt.close(fig)
        return

    plot_df["floor_area_sqft"] = pd.to_numeric(
        plot_df["floor_area_sqft"], errors="coerce"
    )
    plot_df["location_key"] = plot_df["site_name"].apply(extract_location_key)
    plot_df["vintage_year"] = plot_df["site_name"].apply(extract_vintage)

    # In each floor-area subplot, the floor area is already shown in the subplot
    # title, so the x-axis label only needs location + vintage.
    plot_df["plot_label"] = plot_df.apply(
        lambda row: (
            f"{re.sub(r'[_,-]+', ' ', str(row['location_key'])).strip()}\n"
            f"{int(row['vintage_year']) if pd.notna(row['vintage_year']) else ''}"
        ),
        axis=1,
    )

    # Keep one row for each location/vintage/floor-area combination in case both
    # baseline-system versions (HYB95 / HYB80) are present.
    plot_df = (
        plot_df.sort_values(
            ["floor_area_sqft", "location_key", "vintage_year", "site_name"]
        )
        .drop_duplicates(
            subset=["location_key", "vintage_year", "floor_area_sqft"],
            keep="first",
        )
        .reset_index(drop=True)
    )

    numeric_columns = [
        "new_Furnace_sz",
        "new_AC_sz",
        "new_HP_CS_sz",
        "new_HP_HS_sz",
        "new_ccASHP_sz",
        "new_COPKing_sz",
        "new_MildMaster_sz",
        "design_total_cooling_load_mbh",
        "design_total_heating_load_mbh",
    ]
    for column in numeric_columns:
        plot_df[column] = pd.to_numeric(plot_df[column], errors="coerce")

    equipment_columns = [
        ("Furnace", "new_Furnace_sz"),
        ("AC", "new_AC_sz"),
        ("CS HP", "new_HP_CS_sz"),
        ("HS HP", "new_HP_HS_sz"),
        ("ccASHP", "new_ccASHP_sz"),
        ("COP King", "new_COPKing_sz"),
        ("Mild Master", "new_MildMaster_sz"),
    ]

    floor_areas = [1800, 2400, 3000]

    # Use a common y-axis range for all three plots for direct comparison.
    max_value = (
        plot_df[numeric_columns]
        .replace([np.inf, -np.inf], np.nan)
        .max()
        .max()
    )
    if pd.isna(max_value) or max_value <= 0:
        max_value = 1.0
    common_y_max = float(max_value) * 1.25

    # Determine width from the largest number of location/vintage groups in any
    # one floor-area subplot, not from all three floor areas combined.
    max_cases_per_subplot = max(
        int((plot_df["floor_area_sqft"] == floor_area).sum())
        for floor_area in floor_areas
    )
    fig_width = max(16, min(48, max_cases_per_subplot * 0.85))
    fig, axes = plt.subplots(
        3,
        1,
        figsize=(fig_width, 22),
        sharey=True,
    )

    bar_width = 0.11
    offsets = (
        np.arange(len(equipment_columns))
        - (len(equipment_columns) - 1) / 2
    ) * bar_width

    legend_handles = None
    legend_labels = None

    for ax, floor_area in zip(axes, floor_areas):
        area_df = plot_df.loc[
            plot_df["floor_area_sqft"] == floor_area
        ].copy()
        area_df = area_df.sort_values(
            ["location_key", "vintage_year", "site_name"]
        ).reset_index(drop=True)

        if area_df.empty:
            ax.text(
                0.5,
                0.5,
                f"No {floor_area} sqft sizing records found.",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=13,
                fontweight="bold",
            )
            ax.set_title(
                f"{floor_area} sqft",
                fontsize=15,
                fontweight="bold",
                pad=10,
            )
            ax.set_ylim(0, common_y_max)
            ax.grid(axis="y", alpha=0.3)
            continue

        x = np.arange(len(area_df))

        for offset, (label, column) in zip(offsets, equipment_columns):
            ax.bar(
                x + offset,
                area_df[column],
                width=bar_width,
                label=label,
            )

        ax.plot(
            x,
            area_df["design_total_cooling_load_mbh"],
            marker="o",
            linewidth=2.0,
            label="Design cooling load",
        )
        ax.plot(
            x,
            area_df["design_total_heating_load_mbh"],
            marker="s",
            linestyle="--",
            linewidth=2.0,
            label="Design heating load",
        )

        ax.set_title(
            f"{floor_area} sqft",
            fontsize=15,
            fontweight="bold",
            pad=10,
        )
        ax.set_ylabel("Capacity or Load (MBH)", fontsize=12, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(
            area_df["plot_label"],
            rotation=45,
            ha="right",
            fontsize=8,
        )
        ax.set_ylim(0, common_y_max)
        ax.grid(axis="y", alpha=0.3)

        if legend_handles is None:
            legend_handles, legend_labels = ax.get_legend_handles_labels()

    axes[-1].set_xlabel("Location and Vintage", fontsize=13, fontweight="bold")

    fig.suptitle(
        "Equipment Size and Design Loads by Building Floor Area",
        fontsize=18,
        fontweight="bold",
        y=0.995,
    )

    if legend_handles is not None and legend_labels is not None:
        fig.legend(
            legend_handles,
            legend_labels,
            loc="lower center",
            bbox_to_anchor=(0.5, 0.01),
            ncol=5,
            frameon=False,
        )

    fig.tight_layout(rect=[0, 0.05, 1, 0.985])
    fig.subplots_adjust(hspace=0.42, bottom=0.10)
    fig.savefig(output_png, dpi=SIZING_SUMMARY_PLOT_DPI, bbox_inches="tight")
    plt.close(fig)


# -----------------------------------------------------------------------------
# Main update function
# -----------------------------------------------------------------------------

def refresh_final_sizing_metrics(
    site_df: pd.DataFrame,
    idx: int,
    log_row: dict[str, Any],
    q_heat: float,
    q_cool: float,
    heating_oat: float,
    cooling_oat: float,
) -> None:
    """Refresh final capacities/size factors after automatic sizing and manual overrides."""

    # Furnace
    furnace_size = pd.to_numeric(site_df.at[idx, FURNACE_SIZE_COL], errors="coerce")
    log_row["new_Furnace_sz"] = furnace_size
    log_row["Furnace_heating_capacity_at_design_mbh"] = furnace_size
    furnace_factor = furnace_size / q_heat if np.isfinite(q_heat) and q_heat > 0 else np.nan
    log_row["Furnace_heating_size_factor"] = furnace_factor
    log_row["Furnace_passes_heating_threshold_after_cap"] = bool(
        np.isfinite(furnace_factor) and furnace_factor >= FURNACE_SIZE_FACTOR_MIN
    )

    # AC
    ac_size = pd.to_numeric(site_df.at[idx, AC_SIZE_COL], errors="coerce")
    log_row["new_AC_sz"] = ac_size
    ac_cap_factor = ac_cooling_capacity_factor(cooling_oat)
    ac_capacity = capacity_at_design_mbh(ac_size, ac_cap_factor)
    ac_factor = ac_capacity / q_cool if np.isfinite(q_cool) and q_cool > 0 else np.nan
    log_row["AC_capacity_at_cooling_design_mbh"] = ac_capacity
    log_row["AC_cooling_size_factor"] = ac_factor
    log_row["AC_passes_cooling_threshold"] = bool(
        np.isfinite(ac_factor) and ac_factor >= COOLING_SIZE_FACTOR_MIN
    )

    # CS HP
    cs_size = pd.to_numeric(site_df.at[idx, CS_HP_SIZE_COL], errors="coerce")
    log_row["new_HP_CS_sz"] = cs_size
    cs_cap_factor = cs_hp_cooling_capacity_factor(cooling_oat)
    cs_capacity = capacity_at_design_mbh(cs_size, cs_cap_factor)
    cs_factor = cs_capacity / q_cool if np.isfinite(q_cool) and q_cool > 0 else np.nan
    log_row["HP_CS_capacity_at_cooling_design_mbh"] = cs_capacity
    log_row["HP_CS_cooling_size_factor"] = cs_factor
    log_row["HP_CS_passes_cooling_threshold"] = bool(
        np.isfinite(cs_factor) and cs_factor >= COOLING_SIZE_FACTOR_MIN
    )

    # HS HP
    hs_size = pd.to_numeric(site_df.at[idx, HS_HP_SIZE_COL], errors="coerce")
    log_row["new_HP_HS_sz"] = hs_size
    hs_cap_factor = hs_hp_heating_capacity_factor(heating_oat)
    hs_capacity = capacity_at_design_mbh(hs_size, hs_cap_factor)
    hs_factor = hs_capacity / q_heat if np.isfinite(q_heat) and q_heat > 0 else np.nan
    log_row["HP_HS_heating_capacity_at_design_mbh"] = hs_capacity
    log_row["HP_HS_heating_size_factor"] = hs_factor
    log_row["HP_HS_passes_heating_threshold_after_cap"] = bool(
        np.isfinite(hs_factor) and hs_factor >= HS_HP_HEATING_SIZE_FACTOR_MIN
    )

    # ccASHP family final metrics
    family_defs = [
        (
            "ccASHP",
            CCASHP_SIZE_COL,
            ccashp_heating_capacity_factor(heating_oat),
            ccashp_cooling_capacity_factor(cooling_oat),
        ),
        (
            "COPKing",
            COPKING_SIZE_COL,
            copking_heating_capacity_factor(heating_oat),
            copking_cooling_capacity_factor(cooling_oat),
        ),
        (
            "MildMaster",
            MILDMASTER_SIZE_COL,
            mildmaster_heating_capacity_factor(heating_oat),
            mildmaster_cooling_capacity_factor(cooling_oat),
        ),
    ]

    for label, size_col, heat_cap_factor, cool_cap_factor in family_defs:
        final_size = pd.to_numeric(site_df.at[idx, size_col], errors="coerce")
        heat_capacity = capacity_at_design_mbh(final_size, heat_cap_factor)
        cool_capacity = capacity_at_design_mbh(final_size, cool_cap_factor)
        heat_factor = (
            heat_capacity / q_heat
            if np.isfinite(q_heat) and q_heat > 0
            else np.nan
        )
        cool_factor = (
            cool_capacity / q_cool
            if np.isfinite(q_cool) and q_cool > 0
            else np.nan
        )

        log_row[f"new_{label}_sz"] = final_size
        log_row[f"{label}_heating_capacity_at_design_mbh"] = heat_capacity
        log_row[f"{label}_cooling_capacity_at_design_mbh"] = cool_capacity
        log_row[f"{label}_heating_size_factor"] = heat_factor
        log_row[f"{label}_cooling_size_factor"] = cool_factor
        log_row[f"{label}_passes_heating_threshold_after_cap"] = bool(
            np.isfinite(heat_factor)
            and heat_factor >= CCASHP_HEATING_SIZE_FACTOR_MIN
        )
        log_row[f"{label}_passes_cooling_threshold_after_cap"] = bool(
            np.isfinite(cool_factor)
            and cool_factor >= CCASHP_COOLING_SIZE_FACTOR
        )


def update_site_configurations(
    site_config_csv: Path,
    design_selection_csv: Path,
    output_csv: Path,
    log_csv: Path,
    sizing_summary_plot_png: Path | None = None,
    use_ccashp_cooling_based_sizing_when_cooling_load_dominates: bool = (
        CCASHP_USE_COOLING_BASED_SIZING_WHEN_COOLING_LOAD_DOMINATES
    ),
) -> None:
    """Create multi-size site configurations and update all equipment sizes."""
    site_df = pd.read_csv(site_config_csv)

    required_template_cols = {
        SITE_NAME_COL,
        FURNACE_SIZE_COL,
        AC_SIZE_COL,
        CS_HP_SIZE_COL,
        HS_HP_SIZE_COL,
        CCASHP_SIZE_COL,
    }
    missing_template_cols = required_template_cols - set(site_df.columns)
    if missing_template_cols:
        raise ValueError(
            f"Site configuration CSV is missing required columns: {missing_template_cols}"
        )

    # The current site configuration is the 1800-sqft template. Clone it to
    # 1800 / 2400 / 3000 sqft unless it has already been expanded.
    site_df = expand_site_configurations_for_building_sizes(site_df)

    # Baseline furnace choice does not affect equipment sizing or equipment-level
    # installed costs in Script 5. Collapse legacy AFUE-95% / AFUE-80% duplicate
    # rows so the output has one row per location + vintage + floor area.
    # baseline_system remains as a user-editable field for Script 6.
    site_df = collapse_baseline_site_variants(site_df)

    # Add size columns for the two new ccASHP products if they are not already present.
    for column in [COPKING_SIZE_COL, MILDMASTER_SIZE_COL]:
        if column not in site_df.columns:
            site_df[column] = np.nan

    # If the template has a site_id column, regenerate it so expanded rows remain unique.
    if "site_id" in site_df.columns:
        site_df["site_id"] = np.arange(1, len(site_df) + 1)

    design_records = read_design_load_records(design_selection_csv)
    log_rows: list[dict[str, Any]] = []

    for idx, site_row in site_df.iterrows():
        site_name = str(site_row[SITE_NAME_COL])
        site_key = extract_site_key(site_name)
        record = find_matching_design_record(site_name, design_records)

        log_row: dict[str, Any] = {
            "site_row_index": idx,
            "site_name": site_name,
            "site_key": site_key,
            "floor_area_sqft": (
                int(site_row[BUILDING_SIZE_COL])
                if pd.notna(site_row[BUILDING_SIZE_COL])
                else np.nan
            ),
            "matched_design_file": record.get("design_file") if record else None,
            "status": "OK" if record else "No matching design-load record",
        }

        if record is None:
            log_rows.append(log_row)
            continue

        cooling_oat = record.get("cooling_design_oat_f", np.nan)
        heating_oat = record.get("heating_design_oat_f", np.nan)
        q_cool = record.get("design_total_cooling_load_mbh", np.nan)
        q_heat = record.get("design_total_heating_load_mbh", np.nan)

        log_row.update(
            {
                "cooling_design_oat_f": cooling_oat,
                "heating_design_oat_f": heating_oat,
                "design_total_cooling_load_mbh": q_cool,
                "design_total_heating_load_mbh": q_heat,
                "design_sensible_cooling_load_mbh": record.get(
                    "design_sensible_cooling_load_mbh", np.nan
                ),
                "design_latent_cooling_load_mbh": record.get(
                    "design_latent_cooling_load_mbh", np.nan
                ),
            }
        )

        # ------------------------------------------------------------------
        # Furnace sizing
        # Q_furnace_size / Q_heat_design >= 1.40
        # Round up to 5-MBH increments, enforce a 40-MBH minimum,
        # and cap the final size at 120 MBH.
        # ------------------------------------------------------------------
        old_furnace = site_row[FURNACE_SIZE_COL]
        furnace_required_size = (
            q_heat * FURNACE_SIZE_FACTOR_MIN
            if np.isfinite(q_heat) and q_heat > 0
            else np.nan
        )
        furnace_rounded_size = round_up_to_increment(
            furnace_required_size,
            FURNACE_SIZE_INCREMENT_MBH,
        )

        furnace_was_raised_to_min = bool(
            np.isfinite(furnace_rounded_size)
            and furnace_rounded_size < FURNACE_MIN_SIZE_MBH
        )
        furnace_size_after_min = (
            max(furnace_rounded_size, FURNACE_MIN_SIZE_MBH)
            if np.isfinite(furnace_rounded_size)
            else np.nan
        )

        furnace_size, furnace_was_capped = apply_max_size(
            furnace_size_after_min,
            FURNACE_MAX_SIZE_MBH,
        )
        if np.isfinite(furnace_size):
            site_df.at[idx, FURNACE_SIZE_COL] = furnace_size

        log_row.update(
            {
                "old_Furnace_sz": old_furnace,
                "Furnace_required_size_before_rounding_mbh": furnace_required_size,
                "Furnace_rounded_size_before_minimum_mbh": furnace_rounded_size,
                "Furnace_min_size_mbh": FURNACE_MIN_SIZE_MBH,
                "Furnace_was_raised_to_min_size": furnace_was_raised_to_min,
                "Furnace_size_after_min_before_cap_mbh": furnace_size_after_min,
                "Furnace_rounded_size_before_cap_mbh": furnace_size_after_min,
                "Furnace_size_increment_mbh": FURNACE_SIZE_INCREMENT_MBH,
                "Furnace_max_size_mbh": FURNACE_MAX_SIZE_MBH,
                "Furnace_was_capped_at_max_size": furnace_was_capped,
                "Furnace_heating_size_factor_min": FURNACE_SIZE_FACTOR_MIN,
            }
        )

        # ------------------------------------------------------------------
        # AC sizing
        # ------------------------------------------------------------------
        old_ac = site_row[AC_SIZE_COL]
        ac_capacity_factor_value = ac_cooling_capacity_factor(cooling_oat)
        ac_required_size, _, _ = solve_nominal_size_from_capacity_factor(
            q_cool,
            ac_capacity_factor_value,
            COOLING_SIZE_FACTOR_MIN,
        )
        ac_size = round_up_to_increment(ac_required_size, SIZE_INCREMENT_MBH)
        if np.isfinite(ac_size):
            site_df.at[idx, AC_SIZE_COL] = ac_size

        log_row.update(
            {
                "old_AC_sz": old_ac,
                "AC_required_size_before_rounding_mbh": ac_required_size,
                "AC_size_increment_mbh": SIZE_INCREMENT_MBH,
                "AC_capacity_factor_at_cooling_design": ac_capacity_factor_value,
                "AC_cooling_size_factor_min": COOLING_SIZE_FACTOR_MIN,
            }
        )

        # ------------------------------------------------------------------
        # CS HP sizing
        # ------------------------------------------------------------------
        old_cs_hp = site_row[CS_HP_SIZE_COL]
        cs_capacity_factor_value = cs_hp_cooling_capacity_factor(cooling_oat)
        cs_required_size, _, _ = solve_nominal_size_from_capacity_factor(
            q_cool,
            cs_capacity_factor_value,
            COOLING_SIZE_FACTOR_MIN,
        )
        cs_size = round_up_to_increment(cs_required_size, SIZE_INCREMENT_MBH)
        if np.isfinite(cs_size):
            site_df.at[idx, CS_HP_SIZE_COL] = cs_size

        log_row.update(
            {
                "old_HP_CS_sz": old_cs_hp,
                "HP_CS_required_size_before_rounding_mbh": cs_required_size,
                "HP_CS_size_increment_mbh": SIZE_INCREMENT_MBH,
                "HP_CS_capacity_factor_at_cooling_design": cs_capacity_factor_value,
                "HP_CS_cooling_size_factor_min": COOLING_SIZE_FACTOR_MIN,
            }
        )

        # ------------------------------------------------------------------
        # HS HP sizing
        # Q_hs_hp_design =
        #   (0.00327*T_heat^2 + 0.596*T_heat + 24.3) * HS_HP_size / 60
        # Require Q_hs_hp_design / Q_heat_design >= 1.15.
        # Round up to 6-MBH increments; cap the heating-based result at 60 MBH.
        # A final row-level check later enforces HP_HS_sz >= HP_CS_sz.
        # ------------------------------------------------------------------
        old_hs_hp = site_row[HS_HP_SIZE_COL]
        hs_capacity_factor_value = hs_hp_heating_capacity_factor(heating_oat)
        hs_required_size, _, _ = solve_nominal_size_from_capacity_factor(
            q_heat,
            hs_capacity_factor_value,
            HS_HP_HEATING_SIZE_FACTOR_MIN,
        )
        hs_rounded_size = round_up_to_increment(
            hs_required_size,
            HS_HP_SIZE_INCREMENT_MBH,
        )
        hs_size, hs_was_capped = apply_max_size(
            hs_rounded_size,
            HS_HP_MAX_SIZE_MBH,
        )
        if np.isfinite(hs_size):
            site_df.at[idx, HS_HP_SIZE_COL] = hs_size

        log_row.update(
            {
                "old_HP_HS_sz": old_hs_hp,
                "HP_HS_required_size_before_rounding_mbh": hs_required_size,
                "HP_HS_rounded_size_before_cap_mbh": hs_rounded_size,
                "HP_HS_size_increment_mbh": HS_HP_SIZE_INCREMENT_MBH,
                "HP_HS_max_size_mbh": HS_HP_MAX_SIZE_MBH,
                "HP_HS_was_capped_at_max_size": hs_was_capped,
                "HP_HS_heating_capacity_factor_at_heating_design": hs_capacity_factor_value,
                "HP_HS_heating_size_factor_min": HS_HP_HEATING_SIZE_FACTOR_MIN,
                "HP_HS_action": "automatic heating-based sizing",
            }
        )

        # ------------------------------------------------------------------
        # Current ccASHP + COP King + Mild Master
        # Same sizing logic:
        #   - heating-based by default, target factor >= 1.00
        #   - if q_heat < q_cool and option is enabled, cooling-based target >= 1.15
        #   - round up to 6 MBH
        #   - cap at 60 MBH
        # ------------------------------------------------------------------
        family_definitions = [
            (
                "ccASHP",
                CCASHP_SIZE_COL,
                ccashp_heating_capacity_factor(heating_oat),
                ccashp_cooling_capacity_factor(cooling_oat),
            ),
            (
                "COPKing",
                COPKING_SIZE_COL,
                copking_heating_capacity_factor(heating_oat),
                copking_cooling_capacity_factor(cooling_oat),
            ),
            (
                "MildMaster",
                MILDMASTER_SIZE_COL,
                mildmaster_heating_capacity_factor(heating_oat),
                mildmaster_cooling_capacity_factor(cooling_oat),
            ),
        ]

        for label, size_col, heat_cap_factor, cool_cap_factor in family_definitions:
            old_size = site_row[size_col] if size_col in site_row.index else np.nan
            result = size_ccashp_family_member(
                q_heat=q_heat,
                q_cool=q_cool,
                heating_oat=heating_oat,
                cooling_oat=cooling_oat,
                heating_capacity_factor=heat_cap_factor,
                cooling_capacity_factor=cool_cap_factor,
                use_cooling_based_sizing_when_cooling_load_dominates=(
                    use_ccashp_cooling_based_sizing_when_cooling_load_dominates
                ),
            )

            if np.isfinite(result["final_size"]):
                site_df.at[idx, size_col] = result["final_size"]

            log_row.update(
                {
                    f"old_{label}_sz": old_size,
                    f"{label}_use_cooling_based_sizing_when_cooling_load_dominates": (
                        use_ccashp_cooling_based_sizing_when_cooling_load_dominates
                    ),
                    f"{label}_heating_load_lower_than_cooling_load": result[
                        "heating_load_lower_than_cooling_load"
                    ],
                    f"{label}_sizing_basis": result["sizing_basis"],
                    f"{label}_heating_required_size_before_rounding_mbh": result[
                        "heating_required_size"
                    ],
                    f"{label}_cooling_required_size_before_rounding_mbh": result[
                        "cooling_required_size"
                    ],
                    f"{label}_required_size_before_rounding_mbh": result[
                        "required_size"
                    ],
                    f"{label}_rounded_size_before_cap_mbh": result["rounded_size"],
                    f"{label}_size_increment_mbh": SIZE_INCREMENT_MBH,
                    f"{label}_max_size_mbh": CCASHP_MAX_SIZE_MBH,
                    f"{label}_was_capped_at_max_size": result["was_capped"],
                    f"{label}_heating_capacity_factor_at_heating_design": heat_cap_factor,
                    f"{label}_cooling_capacity_factor_at_cooling_design": cool_cap_factor,
                    f"{label}_heating_size_factor_min": CCASHP_HEATING_SIZE_FACTOR_MIN,
                    f"{label}_cooling_size_factor_target": CCASHP_COOLING_SIZE_FACTOR,
                }
            )

        # Manual final-size override, if specified for this exact
        # location + vintage + floor area combination.
        apply_manual_final_size_overrides(
            site_df=site_df,
            idx=idx,
            site_key=site_key,
            log_row=log_row,
        )

        # Final HS HP floor: for the same site row (same location, vintage, and
        # floor area), HS HP may not be smaller than CS HP. Apply this after
        # manual overrides so the final output always satisfies HP_HS_sz >= HP_CS_sz.
        enforce_hs_hp_not_smaller_than_cs_hp(
            site_df=site_df,
            idx=idx,
            log_row=log_row,
        )

        # Refresh final metrics after any manual override and HS-vs-CS adjustment.
        refresh_final_sizing_metrics(
            site_df=site_df,
            idx=idx,
            log_row=log_row,
            q_heat=q_heat,
            q_cool=q_cool,
            heating_oat=heating_oat,
            cooling_oat=cooling_oat,
        )

        log_rows.append(log_row)

    # Calculate total installed costs from the FINAL equipment sizes.
    # Doing this after the sizing loop ensures manual size overrides are reflected
    # automatically in all cost columns.
    add_furnace_cost_columns(site_df)
    add_ac_cost_column(site_df)
    add_regular_hp_cost_columns(site_df)
    add_ccashp_family_cost_columns(site_df)

    # Remove obsolete strategy-level cost columns inherited from the old template.
    # Script 6 now builds every strategy installed cost from the equipment-level
    # total installed-cost columns calculated above.
    site_df = site_df.drop(
        columns=LEGACY_STRATEGY_COST_COLUMNS,
        errors="ignore",
    )

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    log_csv.parent.mkdir(parents=True, exist_ok=True)
    site_df.to_csv(output_csv, index=False)

    log_df = pd.DataFrame(log_rows)
    log_df.to_csv(log_csv, index=False)

    print(f"Updated multi-size site configuration saved to: {output_csv}")
    print(f"Sizing log saved to: {log_csv}")

    if SAVE_SIZING_SUMMARY_PLOT:
        if sizing_summary_plot_png is None:
            sizing_summary_plot_png = default_sizing_summary_plot_path(output_csv)
        plot_sizing_summary(log_df, sizing_summary_plot_png)
        print(f"Sizing summary plot saved to: {sizing_summary_plot_png}")


# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------

def default_log_path(output_csv: Path) -> Path:
    """Create a default log filename based on the output CSV filename."""
    return output_csv.with_name(f"{output_csv.stem}_sizing_log.csv")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Update site configuration equipment sizes directly from design-load results."
    )
    parser.add_argument(
        "--site-config",
        "--input",
        dest="site_config",
        type=Path,
        default=DEFAULT_SITE_CONFIG_CSV,
        help=(
            "Input site configuration CSV path. "
            f"Default: {DEFAULT_SITE_CONFIG_CSV}"
        ),
    )
    parser.add_argument(
        "--design-selection",
        type=Path,
        default=DEFAULT_DESIGN_SELECTION_CSV,
        help=(
            "Path to all_files_design_condition_selection.csv from the load-fitting script. "
            f"Default: {DEFAULT_DESIGN_SELECTION_CSV}"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_CSV,
        help=(
            "Output site configuration CSV path. "
            f"Default: {DEFAULT_OUTPUT_CSV}"
        ),
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=DEFAULT_LOG_CSV,
        help=(
            "Sizing log CSV path. Default: derived from the output filename, "
            "for example site_configurations_ph2_sizing_log.csv"
        ),
    )
    parser.add_argument(
        "--sizing-summary-plot",
        type=Path,
        default=DEFAULT_SIZING_SUMMARY_PLOT_PNG,
        help=(
            "Sizing summary plot PNG path. Default: derived from the output filename, "
            "for example site_configurations_ph2_sizing_summary.png"
        ),
    )

    parser.add_argument(
        "--ccashp-cooling-based-sizing-when-cooling-load-dominates",
        action=argparse.BooleanOptionalAction,
        default=CCASHP_USE_COOLING_BASED_SIZING_WHEN_COOLING_LOAD_DOMINATES,
        help=(
            "When enabled, if design heating load is lower than design cooling load, "
            "size ccASHP from cooling so design cooling capacity is at least "
            "CCASHP_COOLING_SIZE_FACTOR times the design cooling load. "
            "Use --no-ccashp-cooling-based-sizing-when-cooling-load-dominates "
            "to keep the legacy heating-based approach."
        ),
    )

    args = parser.parse_args()

    if args.log is None:
        args.log = default_log_path(args.output)
    
    if args.sizing_summary_plot is None:
        args.sizing_summary_plot = default_sizing_summary_plot_path(args.output)
    
    return args

def main() -> None:
    args = parse_args()
    update_site_configurations(
        site_config_csv=args.site_config,
        design_selection_csv=args.design_selection,
        output_csv=args.output,
        log_csv=args.log,
        sizing_summary_plot_png=args.sizing_summary_plot,
        use_ccashp_cooling_based_sizing_when_cooling_load_dominates=(
            args.ccashp_cooling_based_sizing_when_cooling_load_dominates
        ),
    )


if __name__ == "__main__":
    main()
