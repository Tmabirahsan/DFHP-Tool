# Created by Meng Kong on 9/24/2026 to generate Table 1 from Script 6 hourly results
# Table 1 includes both single-unit strategies and dual-fuel fixed-switchover
# strategies.
#
# Updated by Meng Kong on 10/06/2026 to add modeled seasonal heating site-energy 
# efficiency, seasonal cooling COP, and peak electricity/heating-electricity/gas 
# demand.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
import re

import numpy as np
import pandas as pd


# =============================================================================
# User controls
# =============================================================================

SITE_CONFIG_FILE = Path("site_configurations_ph2.csv")

# Script 6 hourly-result root.
SCRIPT6_OUTPUT_ROOT = Path("Batch_Results_Phase 2")

# Standalone Table 1 output folder.
OUTPUT_ROOT = Path("Final_Results") / "Fixed_Switchover"

RUN_ONLY_ACTIVE_SITES = True

FURNACE_AFUE_OPTIONS = (80, 90, 95)

KWH_TO_KBTU = 3.413
BACKUP_HEATER_STEP_KW = 5.0
BACKUP_HEATER_MAX_KW = 20.0

ANALYSIS_PERIOD_YEARS = 15

FURNACE_INSTALLED_COST_COLS = {
    80: "Furnace80_total_cost_USD",
    90: "Furnace90_total_cost_USD",
    95: "Furnace95_total_cost_USD",
}
AC_INSTALLED_COST_COL = "AC_SEER14_total_cost_USD"
HP_INSTALLED_COST_COLS = {
    "HYB1": "HP_CS_total_cost_USD",
    "HYB2": "HP_HS_total_cost_USD",
    "HYB3": "ccASHP_total_cost_USD",
    "HYB4": "COPKing_total_cost_USD",
    "HYB5": "MildMaster_total_cost_USD",
}
ALL_INSTALLED_COST_COLUMNS = [
    *FURNACE_INSTALLED_COST_COLS.values(),
    AC_INSTALLED_COST_COL,
    *HP_INSTALLED_COST_COLS.values(),
]


# =============================================================================
# Fixed-switchover HP definitions
# =============================================================================

HP_SPECS: dict[str, dict[str, object]] = {
    "HYB1": {
        "hp_type": "CS HP",
        "size_col": "HP_CS_sz",
        "heating_elec_col": "HP_CS_Elec_Total_kWh",
        "cooling_elec_col": "HP_CS_Cooling_Elec_kWh",
        "cooling_delivered_col": "HP_CS_Cooling_TotalCoolingProvided_MBH",
        "backup_elec_col": None,
        "availability_col": "HP_CS_CanMeetLoad",
        "availability_value": 1,
        "switchover_temperatures_f": (35, 40, 45),
    },
    "HYB2": {
        "hp_type": "HS HP",
        "size_col": "HP_HS_sz",
        "heating_elec_col": "HP_HS_Elec_Total_kWh",
        "cooling_elec_col": "HP_HS_Cooling_Elec_kWh",
        "cooling_delivered_col": "HP_HS_Cooling_TotalCoolingProvided_MBH",
        "backup_elec_col": "HP_HS_Elec_Backup_kWh",
        "availability_col": "HP_HS_Mode",
        "availability_value": 1,
        "switchover_temperatures_f": (30, 35, 40, 45),
    },
    "HYB3": {
        "hp_type": "ccASHP",
        "size_col": "ccASHP_sz",
        "heating_elec_col": "ccASHP_Elec_Total_kWh",
        "cooling_elec_col": "ccASHP_Cooling_Elec_kWh",
        "cooling_delivered_col": "ccASHP_Cooling_TotalCoolingProvided_MBH",
        "backup_elec_col": "ccASHP_HP_Backup_Elec_kWh",
        "availability_col": "ccASHP_Mode",
        "availability_value": 1,
        "switchover_temperatures_f": (20, 30, 35, 40),
    },
    "HYB4": {
        "hp_type": "COP King",
        "size_col": "COPKing_sz",
        "heating_elec_col": "COPKing_Elec_Total_kWh",
        "cooling_elec_col": "COPKing_Cooling_Elec_kWh",
        "cooling_delivered_col": "COPKing_Cooling_TotalCoolingProvided_MBH",
        "backup_elec_col": "COPKing_Elec_Backup_kWh",
        "availability_col": "COPKing_Mode",
        "availability_value": 1,
        "switchover_temperatures_f": (20, 30, 35, 40),
    },
    "HYB5": {
        "hp_type": "Mild Master",
        "size_col": "MildMaster_sz",
        "heating_elec_col": "MildMaster_Elec_Total_kWh",
        "cooling_elec_col": "MildMaster_Cooling_Elec_kWh",
        "cooling_delivered_col": "MildMaster_Cooling_TotalCoolingProvided_MBH",
        "backup_elec_col": "MildMaster_Elec_Backup_kWh",
        "availability_col": "MildMaster_Mode",
        "availability_value": 1,
        "switchover_temperatures_f": (20, 30, 35, 40),
    },
}

HP_SIZE_COLUMNS = [str(spec["size_col"]) for spec in HP_SPECS.values()]

# CS HP (HYB1) is not a valid standalone heating system because it has no
# backup heater and is not designed to serve heating independently.
STANDALONE_HP_TYPES = ("HYB2", "HYB3", "HYB4", "HYB5")


@dataclass(frozen=True)
class SiteConfig:
    """One physical location/vintage/floor-area case."""

    site_name: str
    furnace_size_mbh: float
    hp_sizes_mbh: Mapping[str, float]
    installed_costs_usd: Mapping[str, float]


# =============================================================================
# Generic helpers
# =============================================================================

def parse_active_flag(value: object) -> bool:
    if pd.isna(value):
        return False
    if isinstance(value, (int, float, np.integer, np.floating)):
        return value != 0
    return str(value).strip().lower() in {
        "1", "true", "t", "yes", "y", "active", "run"
    }


def required_number(value: object, field_name: str, site_name: str) -> float:
    number = pd.to_numeric(value, errors="coerce")
    if not np.isfinite(number):
        raise ValueError(
            f"Missing/invalid numeric value for '{field_name}' "
            f"in site '{site_name}': {value!r}"
        )
    return float(number)


def canonical_site_name(value: object) -> str:
    """
    Remove legacy furnace/baseline suffixes such as:
        _HYB80, _HYB90, _HYB95
    """
    return re.sub(
        r"_HYB(?:80|90|95)$",
        "",
        Path(str(value).strip()).stem,
        flags=re.IGNORECASE,
    )


def extract_site_metadata(site_name: str) -> dict[str, object]:
    """
    Example current site name:
        Chicago_IL_2022_1980_1800sqft

    Returns:
        Location = Chicago IL
        Vintage_Year = 1980
        Floor_Area_sqft = 1800
    """
    text = canonical_site_name(site_name)

    match = re.search(
        r"^(?P<location>.+?)_(?P<weather_year>\d{4})_"
        r"(?P<vintage>\d{4})_(?P<area>\d+)sqft$",
        text,
        flags=re.IGNORECASE,
    )

    if match:
        location = match.group("location")
        vintage = int(match.group("vintage"))
        floor_area = int(match.group("area"))
    else:
        # Fallback for slightly different naming.
        vintage_match = re.search(r"(?<!\d)(1980|2006)(?!\d)", text)
        area_match = re.search(r"_(\d+)sqft(?:_|$)", text, flags=re.IGNORECASE)

        vintage = (
            int(vintage_match.group(1))
            if vintage_match
            else np.nan
        )
        floor_area = (
            int(area_match.group(1))
            if area_match
            else np.nan
        )

        if "_2022_" in text:
            location = text.split("_2022_", 1)[0]
        elif vintage_match:
            location = text[: vintage_match.start()].rstrip("_-")
        else:
            location = text

    location = re.sub(r"[_,-]+", " ", str(location)).strip()
    location = re.sub(r"\s+", " ", location)

    return {
        "Location": location,
        "Vintage_Year": vintage,
        "Floor_Area_sqft": floor_area,
    }


# =============================================================================
# Site configuration loading
# =============================================================================

def load_site_configurations() -> list[SiteConfig]:
    if not SITE_CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"Site configuration file was not found: {SITE_CONFIG_FILE}"
        )

    df = pd.read_csv(SITE_CONFIG_FILE, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()

    required_cols = {
        "active",
        "site_name",
        "Furnace_sz",
        *HP_SIZE_COLUMNS,
        *ALL_INSTALLED_COST_COLUMNS,
    }

    missing = sorted(required_cols - set(df.columns))
    if missing:
        raise ValueError(
            "site_configurations_ph2.csv is missing required columns: "
            + ", ".join(missing)
        )

    if RUN_ONLY_ACTIVE_SITES:
        df = df[df["active"].apply(parse_active_flag)].copy()

    if df.empty:
        raise ValueError("No active physical sites were found.")

    # Collapse old _HYB80/_HYB90/_HYB95 duplicate rows to one physical site.
    df["_canonical_site_name"] = df["site_name"].apply(canonical_site_name)

    sizing_cols = ["Furnace_sz", *HP_SIZE_COLUMNS, *ALL_INSTALLED_COST_COLUMNS]
    sites: list[SiteConfig] = []

    for canonical_name, group in df.groupby(
        "_canonical_site_name",
        sort=False,
        dropna=False,
    ):
        numeric_group = group[sizing_cols].apply(
            pd.to_numeric,
            errors="coerce",
        )

        # If legacy duplicate baseline-tagged rows are present, make sure the
        # equipment sizes are the same before collapsing them.
        for col in sizing_cols:
            values = numeric_group[col].dropna().to_numpy(dtype=float)

            if len(values) == 0:
                raise ValueError(
                    f"No valid value for '{col}' was found "
                    f"for site '{canonical_name}'."
                )

            if not np.allclose(
                values,
                values[0],
                rtol=0.0,
                atol=1e-9,
            ):
                raise ValueError(
                    f"Conflicting '{col}' values were found across "
                    f"legacy rows for site '{canonical_name}': "
                    f"{values.tolist()}"
                )

        row = group.iloc[0]

        furnace_size = required_number(
            row["Furnace_sz"],
            "Furnace_sz",
            canonical_name,
        )

        hp_sizes = {
            hybrid_type: required_number(
                row[str(spec["size_col"])],
                str(spec["size_col"]),
                canonical_name,
            )
            for hybrid_type, spec in HP_SPECS.items()
        }

        installed_costs = {
            col: required_number(
                row[col],
                col,
                canonical_name,
            )
            for col in ALL_INSTALLED_COST_COLUMNS
        }

        sites.append(
            SiteConfig(
                site_name=str(canonical_name),
                furnace_size_mbh=furnace_size,
                hp_sizes_mbh=hp_sizes,
                installed_costs_usd=installed_costs,
            )
        )

    return sites


# =============================================================================
# Script 6 hourly result loading
# =============================================================================

def hourly_result_candidates(site_name: str) -> list[Path]:
    """
    Try current and backward-compatible Script 6 result locations.
    """
    canonical = canonical_site_name(site_name)

    raw_candidates = [
        SCRIPT6_OUTPUT_ROOT
        / canonical
        / f"{canonical}_Hourly_Results.csv",

        SCRIPT6_OUTPUT_ROOT
        / f"{canonical}_Hourly_Results.csv",

        Path(f"{canonical}_Hourly_Results.csv"),
    ]

    # Also try legacy baseline-tagged names if older result folders/files exist.
    for suffix in ("HYB80", "HYB90", "HYB95"):
        legacy = f"{canonical}_{suffix}"
        raw_candidates.extend(
            [
                SCRIPT6_OUTPUT_ROOT
                / legacy
                / f"{legacy}_Hourly_Results.csv",

                SCRIPT6_OUTPUT_ROOT
                / f"{legacy}_Hourly_Results.csv",

                Path(f"{legacy}_Hourly_Results.csv"),
            ]
        )

    # Remove duplicates while preserving order.
    candidates: list[Path] = []
    for path in raw_candidates:
        if path not in candidates:
            candidates.append(path)

    return candidates


def hourly_result_path(site_name: str) -> Path:
    candidates = hourly_result_candidates(site_name)

    for path in candidates:
        if path.exists():
            return path

    tried = "\n  ".join(str(path) for path in candidates)
    raise FileNotFoundError(
        f"Script 6 hourly result was not found for '{site_name}'. "
        f"Tried:\n  {tried}"
    )


def required_hourly_columns() -> set[str]:
    required = {
        "Hour",
        "OAT_F",
        "SH_MBH",
        "SC_MBH",
        "AC_Cooling_Elec_kWh",
        "AC_Cooling_TotalCoolingProvided_MBH",
        "Hourly_MOER_lbs_per_MWh",
        "Hourly_Gas_lbs_per_MMBtu",
    }

    for afue in FURNACE_AFUE_OPTIONS:
        required.add(f"Furnace{afue}_Furnace_Elec_kWh")
        required.add(f"Furnace{afue}_Furnace_Gas_kBtu")

    for spec in HP_SPECS.values():
        required.add(str(spec["heating_elec_col"]))
        required.add(str(spec["cooling_elec_col"]))
        required.add(str(spec["cooling_delivered_col"]))
        required.add(str(spec["availability_col"]))
        if spec["backup_elec_col"] is not None:
            required.add(str(spec["backup_elec_col"]))

    return required


def load_hourly_results(site_name: str) -> pd.DataFrame:
    path = hourly_result_path(site_name)

    print(f"  Reading Script 6 hourly result: {path}")

    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()

    required = required_hourly_columns()
    missing = sorted(required - set(df.columns))

    if missing:
        raise ValueError(
            f"Hourly result for '{site_name}' is missing required columns:\n"
            + "\n".join(f"  - {col}" for col in missing)
        )

    numeric_cols = list(required)
    df[numeric_cols] = df[numeric_cols].apply(
        pd.to_numeric,
        errors="coerce",
    )

    # Emissions-factor handling follows the same intent as Scripts 7 and 8.
    df["Hourly_MOER_lbs_per_MWh"] = (
        df["Hourly_MOER_lbs_per_MWh"]
        .replace([np.inf, -np.inf], np.nan)
        .fillna(0.0)
    )

    df["Hourly_Gas_lbs_per_MMBtu"] = (
        df["Hourly_Gas_lbs_per_MMBtu"]
        .replace([np.inf, -np.inf], np.nan)
        .ffill()
        .bfill()
        .fillna(0.0)
    )

    return df.sort_values("Hour").reset_index(drop=True)


# =============================================================================
# Table 1 calculation
# =============================================================================

def hp_can_meet_full_heating_load(
    df: pd.DataFrame,
    hybrid_type: str,
) -> np.ndarray:
    spec = HP_SPECS[hybrid_type]

    availability = (
        pd.to_numeric(
            df[str(spec["availability_col"])],
            errors="coerce",
        )
        .fillna(0.0)
        .to_numpy()
    )

    return availability == spec["availability_value"]




def _hourly_values(df: pd.DataFrame, column: str) -> np.ndarray:
    """Read a required numeric Script 6 hourly series without silently losing demand."""
    values = pd.to_numeric(df[column], errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"Non-finite values found in required hourly column: {column}")
    return values


def _staged_electric_backup_demand_kw(backup_electricity_kwh: np.ndarray) -> np.ndarray:
    """Match Script 6's 5 kW stage increments and 20 kW maximum reported demand."""
    backup = np.asarray(backup_electricity_kwh, dtype=float)
    demand = np.zeros_like(backup)
    active = backup > 0.0
    demand[active] = np.minimum(
        np.ceil(backup[active] / BACKUP_HEATER_STEP_KW) * BACKUP_HEATER_STEP_KW,
        BACKUP_HEATER_MAX_KW,
    )
    return demand


def _seasonal_efficiencies_and_peaks(
    heating_load_mbh: np.ndarray,
    cooling_delivered_mbh: np.ndarray,
    hp_heating_elec_kwh: np.ndarray,
    furnace_heating_elec_kwh: np.ndarray,
    cooling_elec_kwh: np.ndarray,
    furnace_gas_kbtu: np.ndarray,
    backup_elec_kwh: np.ndarray | None = None,
) -> dict[str, float]:
    """Compute site efficiencies and peak hourly demand for one dispatched strategy.

    Script 6's hourly SH_MBH and cooling-provided MBH are integrated over 1 h;
    their sums are therefore seasonal delivered energy in kBtu. Gas is input
    energy (kBtu), electricity is input energy (kWh). Backup heater electricity
    is already INCLUDED in hp_heating_elec_kwh, and is only separated to apply
    Script 6's staged *demand* rule; do not add its energy a second time.

    Unlike an AHRI-rated DFUE, the heating result reflects actual modeled
    load, equipment performance, and the selected switchover operation.
    """
    heating_load = np.asarray(heating_load_mbh, dtype=float)
    cooling_delivered = np.asarray(cooling_delivered_mbh, dtype=float)
    hp_elec = np.asarray(hp_heating_elec_kwh, dtype=float)
    furnace_elec = np.asarray(furnace_heating_elec_kwh, dtype=float)
    cool_elec = np.asarray(cooling_elec_kwh, dtype=float)
    gas = np.asarray(furnace_gas_kbtu, dtype=float)
    backup = np.zeros_like(hp_elec) if backup_elec_kwh is None else np.asarray(backup_elec_kwh, dtype=float)

    n = len(heating_load)
    if any(len(x) != n for x in (cooling_delivered, hp_elec, furnace_elec, cool_elec, gas, backup)):
        raise ValueError("Seasonal efficiency and demand arrays must have the same length")
    if any(not np.isfinite(x).all() for x in (heating_load, cooling_delivered, hp_elec, furnace_elec, cool_elec, gas, backup)):
        raise ValueError("Seasonal efficiency and peak demand inputs must be finite")
    if np.any(backup < -1e-9) or np.any(backup > hp_elec + 1e-8):
        raise ValueError("HP backup electricity must be part of total HP heating electricity")

    heating_delivered_kbtu = float(np.maximum(heating_load, 0.0).sum())
    heating_input_kbtu = float(gas.sum() + KWH_TO_KBTU * (hp_elec + furnace_elec).sum())
    if heating_delivered_kbtu > 0.0 and heating_input_kbtu <= 0.0:
        raise ValueError("Nonzero seasonal heating load with no modeled energy input")
    seasonal_heating_efficiency = (
        heating_delivered_kbtu / heating_input_kbtu
        if heating_input_kbtu > 0.0 else np.nan
    )

    cooling_delivered_kbtu = float(np.maximum(cooling_delivered, 0.0).sum())
    cooling_input_kbtu = float(KWH_TO_KBTU * cool_elec.sum())
    if cooling_delivered_kbtu > 0.0 and cooling_input_kbtu <= 0.0:
        raise ValueError("Nonzero seasonal cooling delivered with no modeled energy input")
    seasonal_cooling_cop = (
        cooling_delivered_kbtu / cooling_input_kbtu
        if cooling_input_kbtu > 0.0 else np.nan
    )

    # For one-hour timesteps: non-backup kWh = average kW. The electric backup
    # is staged in 5-kW increments capped at 20 kW, as in Script 6.
    hp_nonbackup_kw = np.maximum(hp_elec - backup, 0.0)
    peak_heating_series_kw = (
        hp_nonbackup_kw + furnace_elec + _staged_electric_backup_demand_kw(backup)
    )
    peak_total_series_kw = peak_heating_series_kw + cool_elec

    return {
        "Seasonal_Heating_Site_Efficiency": float(seasonal_heating_efficiency),
        "Seasonal_Cooling_COP": float(seasonal_cooling_cop),
        "Peak_Hourly_Total_Electricity_Demand_kW": float(peak_total_series_kw.max()),
        "Peak_Hourly_Heating_Electricity_Demand_kW": float(peak_heating_series_kw.max()),
        "Peak_Hourly_Total_Gas_Demand_kBtuh": float(gas.max()),
    }

def build_table1_fixed_switchover_lookup(
    df: pd.DataFrame,
    site: SiteConfig,
) -> pd.DataFrame:
    """
    Build Table 1 for one physical site.

    Important:
    This evaluates ALL three furnace AFUE choices even if the Script 6 run used
    only one BASELINE_AFUE for its named hybrid-strategy columns. The hourly
    Script 6 result contains equipment-level furnace and HP data needed to
    reconstruct the fixed-switchover cases.
    """
    metadata = extract_site_metadata(site.site_name)
    heating_load_mbh = _hourly_values(df, "SH_MBH")
    cooling_load_mbh = _hourly_values(df, "SC_MBH")
    ac_cooling_delivered_mbh = np.minimum(
        np.maximum(_hourly_values(df, "AC_Cooling_TotalCoolingProvided_MBH"), 0.0),
        np.maximum(cooling_load_mbh, 0.0),
    )

    heating_needed = (
        pd.to_numeric(df["SH_MBH"], errors="coerce")
        .fillna(0.0)
        .to_numpy(dtype=float)
        > 0
    )

    oat_f = (
        pd.to_numeric(df["OAT_F"], errors="coerce")
        .fillna(0.0)
        .to_numpy(dtype=float)
    )

    moer = (
        pd.to_numeric(
            df["Hourly_MOER_lbs_per_MWh"],
            errors="coerce",
        )
        .fillna(0.0)
        .to_numpy(dtype=float)
    )

    gas_factor = (
        pd.to_numeric(
            df["Hourly_Gas_lbs_per_MMBtu"],
            errors="coerce",
        )
        .fillna(0.0)
        .to_numpy(dtype=float)
    )

    rows: list[dict[str, object]] = []

    # =================================================================
    # A. SINGLE-UNIT STRATEGIES
    # =================================================================
    ac_cooling_elec_all = (
        pd.to_numeric(
            df["AC_Cooling_Elec_kWh"],
            errors="coerce",
        )
        .fillna(0.0)
        .to_numpy(dtype=float)
    )

    # A1. Three furnace + central AC cases.
    for afue in FURNACE_AFUE_OPTIONS:
        furnace_type = f"AFUE-{afue}%"

        furnace_elec_all = (
            pd.to_numeric(
                df[f"Furnace{afue}_Furnace_Elec_kWh"],
                errors="coerce",
            )
            .fillna(0.0)
            .to_numpy(dtype=float)
        )

        furnace_gas_all = (
            pd.to_numeric(
                df[f"Furnace{afue}_Furnace_Gas_kBtu"],
                errors="coerce",
            )
            .fillna(0.0)
            .to_numpy(dtype=float)
        )

        total_elec_hourly = furnace_elec_all + ac_cooling_elec_all

        annual_electric_emissions = float(
            np.sum(total_elec_hourly * moer / 1000.0)
        )
        annual_gas_emissions = float(
            np.sum(furnace_gas_all * gas_factor / 1000.0)
        )

        rows.append(
            {
                "Site_Name": site.site_name,
                **metadata,
                "Furnace_Type": furnace_type,
                "Furnace_AFUE_pct": int(afue),
                "Furnace_Size_MBH": float(site.furnace_size_mbh),
                "Hybrid_Type": "",
                "HP_Type": "",
                "HP_Size_MBH": np.nan,
                "Control_Type": "Single Unit",
                "Switchover_Temperature_F": np.nan,
                "Analysis_Period_Years": ANALYSIS_PERIOD_YEARS,
                "Furnace_Installed_Cost_USD": float(
                    site.installed_costs_usd[FURNACE_INSTALLED_COST_COLS[afue]]
                ),
                "AC_Installed_Cost_USD": float(
                    site.installed_costs_usd[AC_INSTALLED_COST_COL]
                ),
                "HP_Installed_Cost_USD": 0.0,
                "Total_Installed_Cost_USD": float(
                    site.installed_costs_usd[FURNACE_INSTALLED_COST_COLS[afue]]
                    + site.installed_costs_usd[AC_INSTALLED_COST_COL]
                ),
                "Annual_HP_Heating_Electricity_kWh": 0.0,
                "Annual_Furnace_Electricity_kWh": float(furnace_elec_all.sum()),
                "Annual_Cooling_Electricity_kWh": float(ac_cooling_elec_all.sum()),
                "Annual_Total_Electricity_kWh": float(total_elec_hourly.sum()),
                "Annual_Gas_kBtu": float(furnace_gas_all.sum()),
                "Annual_Total_Energy_kBtu": float(
                    total_elec_hourly.sum() * KWH_TO_KBTU
                    + furnace_gas_all.sum()
                ),
                "Annual_Electric_Emissions_lbs_CO2": annual_electric_emissions,
                "Annual_Gas_Emissions_lbs_CO2": annual_gas_emissions,
                "Annual_Total_Emissions_lbs_CO2": (
                    annual_electric_emissions + annual_gas_emissions
                ),
                "HP_Heating_Hours": 0,
                "Furnace_Heating_Hours": int(np.count_nonzero(heating_needed)),
                "HP_Available_Full_Load_Heating_Hours": 0,
                **_seasonal_efficiencies_and_peaks(
                    heating_load_mbh=heating_load_mbh,
                    cooling_delivered_mbh=ac_cooling_delivered_mbh,
                    hp_heating_elec_kwh=np.zeros_like(heating_load_mbh),
                    furnace_heating_elec_kwh=furnace_elec_all,
                    cooling_elec_kwh=ac_cooling_elec_all,
                    furnace_gas_kbtu=furnace_gas_all,
                ),
            }
        )

    # A2. Four standalone HP cases.
    # HYB1 / CS HP is intentionally excluded: it has no backup heater and is
    # not designed to operate as a standalone heating system.
    for hybrid_type in STANDALONE_HP_TYPES:
        spec = HP_SPECS[hybrid_type]
        hp_heating_elec_all = (
            pd.to_numeric(
                df[str(spec["heating_elec_col"])],
                errors="coerce",
            )
            .fillna(0.0)
            .to_numpy(dtype=float)
        )

        cooling_elec_all = (
            pd.to_numeric(
                df[str(spec["cooling_elec_col"])],
                errors="coerce",
            )
            .fillna(0.0)
            .to_numpy(dtype=float)
        )

        hp_available = hp_can_meet_full_heating_load(df, hybrid_type)
        hp_available_heating = heating_needed & hp_available
        cooling_delivered_mbh = np.minimum(
            np.maximum(_hourly_values(df, str(spec["cooling_delivered_col"])), 0.0),
            np.maximum(cooling_load_mbh, 0.0),
        )
        backup_elec_hourly = (
            _hourly_values(df, str(spec["backup_elec_col"]))
            if spec["backup_elec_col"] is not None
            else np.zeros_like(heating_load_mbh)
        )

        # These standalone HP total-heating electricity columns already include
        # their modeled electric backup where applicable.
        standalone_hp_heating_elec = hp_heating_elec_all

        total_elec_hourly = standalone_hp_heating_elec + cooling_elec_all
        annual_electric_emissions = float(
            np.sum(total_elec_hourly * moer / 1000.0)
        )

        rows.append(
            {
                "Site_Name": site.site_name,
                **metadata,
                "Furnace_Type": "",
                "Furnace_AFUE_pct": np.nan,
                "Furnace_Size_MBH": np.nan,
                "Hybrid_Type": "",
                "HP_Type": str(spec["hp_type"]),
                "HP_Size_MBH": float(site.hp_sizes_mbh[hybrid_type]),
                "Control_Type": "Single Unit",
                "Switchover_Temperature_F": np.nan,
                "Analysis_Period_Years": ANALYSIS_PERIOD_YEARS,
                "Furnace_Installed_Cost_USD": 0.0,
                "AC_Installed_Cost_USD": 0.0,
                "HP_Installed_Cost_USD": float(
                    site.installed_costs_usd[HP_INSTALLED_COST_COLS[hybrid_type]]
                ),
                "Total_Installed_Cost_USD": float(
                    site.installed_costs_usd[HP_INSTALLED_COST_COLS[hybrid_type]]
                ),
                "Annual_HP_Heating_Electricity_kWh": float(
                    standalone_hp_heating_elec.sum()
                ),
                "Annual_Furnace_Electricity_kWh": 0.0,
                "Annual_Cooling_Electricity_kWh": float(cooling_elec_all.sum()),
                "Annual_Total_Electricity_kWh": float(total_elec_hourly.sum()),
                "Annual_Gas_kBtu": 0.0,
                "Annual_Total_Energy_kBtu": float(
                    total_elec_hourly.sum() * KWH_TO_KBTU
                ),
                "Annual_Electric_Emissions_lbs_CO2": annual_electric_emissions,
                "Annual_Gas_Emissions_lbs_CO2": 0.0,
                "Annual_Total_Emissions_lbs_CO2": annual_electric_emissions,
                "HP_Heating_Hours": int(np.count_nonzero(heating_needed)),
                "Furnace_Heating_Hours": 0,
                "HP_Available_Full_Load_Heating_Hours": int(
                    np.count_nonzero(hp_available_heating)
                ),
                **_seasonal_efficiencies_and_peaks(
                    heating_load_mbh=heating_load_mbh,
                    cooling_delivered_mbh=cooling_delivered_mbh,
                    hp_heating_elec_kwh=standalone_hp_heating_elec,
                    furnace_heating_elec_kwh=np.zeros_like(heating_load_mbh),
                    cooling_elec_kwh=cooling_elec_all,
                    furnace_gas_kbtu=np.zeros_like(heating_load_mbh),
                    backup_elec_kwh=backup_elec_hourly,
                ),
            }
        )

    # =================================================================
    # B. DUAL-FUEL FIXED-SWITCHOVER STRATEGIES
    # =================================================================
    for afue in FURNACE_AFUE_OPTIONS:
        furnace_type = f"AFUE-{afue}%"

        furnace_elec_all = (
            pd.to_numeric(
                df[f"Furnace{afue}_Furnace_Elec_kWh"],
                errors="coerce",
            )
            .fillna(0.0)
            .to_numpy(dtype=float)
        )

        furnace_gas_all = (
            pd.to_numeric(
                df[f"Furnace{afue}_Furnace_Gas_kBtu"],
                errors="coerce",
            )
            .fillna(0.0)
            .to_numpy(dtype=float)
        )

        for hybrid_type, spec in HP_SPECS.items():
            hp_heating_elec_all = (
                pd.to_numeric(
                    df[str(spec["heating_elec_col"])],
                    errors="coerce",
                )
                .fillna(0.0)
                .to_numpy(dtype=float)
            )

            cooling_elec_all = (
                pd.to_numeric(
                    df[str(spec["cooling_elec_col"])],
                    errors="coerce",
                )
                .fillna(0.0)
                .to_numpy(dtype=float)
            )

            hp_available = hp_can_meet_full_heating_load(
                df,
                hybrid_type,
            )

            hp_available_heating = heating_needed & hp_available
            cooling_delivered_mbh = np.minimum(
                np.maximum(_hourly_values(df, str(spec["cooling_delivered_col"])), 0.0),
                np.maximum(cooling_load_mbh, 0.0),
            )

            for switchover_f in spec["switchover_temperatures_f"]:
                # Match current Script 6 exactly for ALL HYB1-HYB5:
                #   - HP must be able to meet the full hourly heating load.
                #   - When capacity is sufficient, use HP only when OAT is
                #     strictly above the fixed switchover temperature.
                #   - Otherwise use the paired furnace.
                use_hp = (
                    heating_needed
                    & hp_available
                    & (oat_f > float(switchover_f))
                )

                use_furnace = heating_needed & ~use_hp

                # Heating electricity selected by the fixed-switchover control.
                hp_heating_elec_hourly = np.where(
                    use_hp,
                    hp_heating_elec_all,
                    0.0,
                )

                furnace_elec_hourly = np.where(
                    use_furnace,
                    furnace_elec_all,
                    0.0,
                )

                gas_hourly = np.where(
                    use_furnace,
                    furnace_gas_all,
                    0.0,
                )

                # Cooling always uses the HP associated with the selected hybrid.
                total_elec_hourly = (
                    hp_heating_elec_hourly
                    + furnace_elec_hourly
                    + cooling_elec_all
                )

                electric_emissions_hourly = (
                    total_elec_hourly * moer / 1000.0
                )

                gas_emissions_hourly = (
                    gas_hourly * gas_factor / 1000.0
                )

                annual_electric_emissions = float(
                    electric_emissions_hourly.sum()
                )

                annual_gas_emissions = float(
                    gas_emissions_hourly.sum()
                )

                rows.append(
                    {
                        # Common identifiers used by Tables 1, 2, and 3
                        "Site_Name": site.site_name,
                        **metadata,
                        "Furnace_Type": furnace_type,
                        "Furnace_AFUE_pct": int(afue),
                        "Furnace_Size_MBH": float(
                            site.furnace_size_mbh
                        ),
                        "Hybrid_Type": hybrid_type,
                        "HP_Type": str(spec["hp_type"]),
                        "HP_Size_MBH": float(
                            site.hp_sizes_mbh[hybrid_type]
                        ),

                        # Table-1-specific control fields
                        "Control_Type": "Fixed Switchover",
                        "Switchover_Temperature_F": float(
                            switchover_f
                        ),
                        "Analysis_Period_Years": ANALYSIS_PERIOD_YEARS,
                        "Furnace_Installed_Cost_USD": float(
                            site.installed_costs_usd[FURNACE_INSTALLED_COST_COLS[afue]]
                        ),
                        "AC_Installed_Cost_USD": 0.0,
                        "HP_Installed_Cost_USD": float(
                            site.installed_costs_usd[HP_INSTALLED_COST_COLS[hybrid_type]]
                        ),
                        "Total_Installed_Cost_USD": float(
                            site.installed_costs_usd[FURNACE_INSTALLED_COST_COLS[afue]]
                            + site.installed_costs_usd[HP_INSTALLED_COST_COLS[hybrid_type]]
                        ),

                        # Common performance outputs
                        "Annual_HP_Heating_Electricity_kWh": float(
                            hp_heating_elec_hourly.sum()
                        ),
                        "Annual_Furnace_Electricity_kWh": float(
                            furnace_elec_hourly.sum()
                        ),
                        "Annual_Cooling_Electricity_kWh": float(
                            cooling_elec_all.sum()
                        ),
                        "Annual_Total_Electricity_kWh": float(
                            total_elec_hourly.sum()
                        ),
                        "Annual_Gas_kBtu": float(
                            gas_hourly.sum()
                        ),
                        "Annual_Total_Energy_kBtu": float(
                            total_elec_hourly.sum() * KWH_TO_KBTU
                            + gas_hourly.sum()
                        ),
                        "Annual_Electric_Emissions_lbs_CO2": (
                            annual_electric_emissions
                        ),
                        "Annual_Gas_Emissions_lbs_CO2": (
                            annual_gas_emissions
                        ),
                        "Annual_Total_Emissions_lbs_CO2": (
                            annual_electric_emissions
                            + annual_gas_emissions
                        ),
                        "HP_Heating_Hours": int(
                            np.count_nonzero(use_hp)
                        ),
                        "Furnace_Heating_Hours": int(
                            np.count_nonzero(use_furnace)
                        ),
                        "HP_Available_Full_Load_Heating_Hours": int(
                            np.count_nonzero(
                                hp_available_heating
                            )
                        ),
                        **_seasonal_efficiencies_and_peaks(
                            heating_load_mbh=heating_load_mbh,
                            cooling_delivered_mbh=cooling_delivered_mbh,
                            hp_heating_elec_kwh=hp_heating_elec_hourly,
                            furnace_heating_elec_kwh=furnace_elec_hourly,
                            cooling_elec_kwh=cooling_elec_all,
                            furnace_gas_kbtu=gas_hourly,
                        ),
                    }
                )

    table = pd.DataFrame(rows)

    sort_cols = [
        "Location",
        "Vintage_Year",
        "Floor_Area_sqft",
        "Control_Type",
        "Furnace_AFUE_pct",
        "Hybrid_Type",
        "HP_Type",
        "Switchover_Temperature_F",
    ]

    return table.sort_values(sort_cols).reset_index(drop=True)


# =============================================================================
# QA
# =============================================================================

def validate_table1(
    table: pd.DataFrame,
    site: SiteConfig,
) -> None:
    single_unit_rows = len(FURNACE_AFUE_OPTIONS) + len(STANDALONE_HP_TYPES)

    fixed_switchover_rows = (
        len(FURNACE_AFUE_OPTIONS)
        * sum(
            len(spec["switchover_temperatures_f"])
            for spec in HP_SPECS.values()
        )
    )

    expected_rows = single_unit_rows + fixed_switchover_rows

    if len(table) != expected_rows:
        raise ValueError(
            f"Table 1 for '{site.site_name}' has {len(table)} rows; "
            f"expected {expected_rows}."
        )

    key_cols = [
        "Site_Name",
        "Control_Type",
        "Furnace_AFUE_pct",
        "Hybrid_Type",
        "HP_Type",
        "Switchover_Temperature_F",
    ]

    if table.duplicated(key_cols).any():
        duplicates = table.loc[
            table.duplicated(key_cols, keep=False),
            key_cols,
        ]

        raise ValueError(
            "Duplicate Table 1 lookup keys were generated:\n"
            + duplicates.to_string(index=False)
        )

    nonnegative_cols = [
        "Annual_HP_Heating_Electricity_kWh",
        "Annual_Furnace_Electricity_kWh",
        "Annual_Cooling_Electricity_kWh",
        "Annual_Total_Electricity_kWh",
        "Annual_Gas_kBtu",
        "Annual_Total_Energy_kBtu",
        "Furnace_Installed_Cost_USD",
        "AC_Installed_Cost_USD",
        "HP_Installed_Cost_USD",
        "Total_Installed_Cost_USD",
        "Annual_Electric_Emissions_lbs_CO2",
        "Annual_Gas_Emissions_lbs_CO2",
        "Annual_Total_Emissions_lbs_CO2",
        "Peak_Hourly_Total_Electricity_Demand_kW",
        "Peak_Hourly_Heating_Electricity_Demand_kW",
        "Peak_Hourly_Total_Gas_Demand_kBtuh",
    ]

    for col in nonnegative_cols:
        values = pd.to_numeric(
            table[col],
            errors="coerce",
        )

        if values.isna().any():
            raise ValueError(
                f"Column '{col}' contains NaN "
                f"for site '{site.site_name}'."
            )

        if (values < -1e-9).any():
            raise ValueError(
                f"Column '{col}' contains negative values "
                f"for site '{site.site_name}'."
            )

    for col in ("Seasonal_Heating_Site_Efficiency", "Seasonal_Cooling_COP"):
        metric = pd.to_numeric(table[col], errors="coerce")
        if (metric.notna() & (~np.isfinite(metric) | (metric < 0))).any():
            raise ValueError(f"Invalid {col} values for site '{site.site_name}'")

    if (table["Peak_Hourly_Heating_Electricity_Demand_kW"]
            > table["Peak_Hourly_Total_Electricity_Demand_kW"] + 1e-8).any():
        raise ValueError("Heating peak electricity cannot exceed total peak electricity")

    electricity_component_sum = (
        table["Annual_HP_Heating_Electricity_kWh"]
        + table["Annual_Furnace_Electricity_kWh"]
        + table["Annual_Cooling_Electricity_kWh"]
    )

    if not np.allclose(
        electricity_component_sum,
        table["Annual_Total_Electricity_kWh"],
        rtol=1e-10,
        atol=1e-8,
    ):
        raise ValueError(
            f"Electricity components do not sum to annual total "
            f"for site '{site.site_name}'."
        )

    emissions_component_sum = (
        table["Annual_Electric_Emissions_lbs_CO2"]
        + table["Annual_Gas_Emissions_lbs_CO2"]
    )

    if not np.allclose(
        emissions_component_sum,
        table["Annual_Total_Emissions_lbs_CO2"],
        rtol=1e-10,
        atol=1e-8,
    ):
        raise ValueError(
            f"Emission components do not sum to annual total "
            f"for site '{site.site_name}'."
        )

    # Fixed-switchover capacity QA: the HP can never be dispatched for more
    # heating hours than the hours in which it can meet the full heating load.
    fixed_rows = table["Control_Type"].eq("Fixed Switchover")
    invalid_capacity_dispatch = fixed_rows & (
        table["HP_Heating_Hours"]
        > table["HP_Available_Full_Load_Heating_Hours"]
    )
    if invalid_capacity_dispatch.any():
        bad = table.loc[
            invalid_capacity_dispatch,
            [
                "Hybrid_Type",
                "Furnace_AFUE_pct",
                "Switchover_Temperature_F",
                "HP_Heating_Hours",
                "HP_Available_Full_Load_Heating_Hours",
            ],
        ]
        raise ValueError(
            f"Fixed-switchover HP dispatch exceeds full-load availability "
            f"for site '{site.site_name}':\n"
            + bad.to_string(index=False)
        )


# =============================================================================
# Output
# =============================================================================

def save_site_table1(
    site: SiteConfig,
    table1: pd.DataFrame,
) -> Path:
    site_dir = OUTPUT_ROOT / site.site_name
    site_dir.mkdir(parents=True, exist_ok=True)

    output_path = (
        site_dir
        / "Table1_Fixed_Switchover_Lookup.csv"
    )

    table1.to_csv(output_path, index=False)
    return output_path


def run_site(site: SiteConfig) -> pd.DataFrame:
    print(
        f"\n==================== Table 1: "
        f"{site.site_name} ===================="
    )

    hourly = load_hourly_results(site.site_name)

    table1 = build_table1_fixed_switchover_lookup(
        hourly,
        site,
    )

    validate_table1(
        table1,
        site,
    )

    output_path = save_site_table1(
        site,
        table1,
    )

    print(f"  Rows: {len(table1):,}")
    print(f"  Saved to: {output_path}")

    return table1


def main() -> None:
    sites = load_site_configurations()

    OUTPUT_ROOT.mkdir(
        parents=True,
        exist_ok=True,
    )

    print(
        f"Loaded {len(sites)} active physical site(s) "
        f"from {SITE_CONFIG_FILE}."
    )

    print(
        "Generating Table 1 single-unit and fixed-switchover cases "
        "directly from Script 6 hourly results."
    )

    all_tables: list[pd.DataFrame] = []

    for site in sites:
        all_tables.append(
            run_site(site)
        )

    combined = pd.concat(
        all_tables,
        ignore_index=True,
    )

    combined_path = (
        OUTPUT_ROOT
        / "Table1_Fixed_Switchover_Lookup_All_Sites.csv"
    )

    combined.to_csv(
        combined_path,
        index=False,
    )

    print("\nAll Table 1 sites completed successfully.")
    print(
        f"Combined Table 1 saved to: {combined_path}"
    )
    print(
        f"Combined rows: {len(combined):,}"
    )


if __name__ == "__main__":
    main()
