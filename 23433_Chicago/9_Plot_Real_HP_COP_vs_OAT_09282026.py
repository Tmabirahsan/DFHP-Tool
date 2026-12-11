# Created by Meng Kong on Sept 28 2026 to examine the COP v.s. outdoor temperature for all the HP cases for QAQC

from __future__ import annotations

from pathlib import Path
import re

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# =============================================================================
# User controls
# =============================================================================

SITE_CONFIG_FILE = Path("site_configurations_ph2.csv")
SCRIPT6_OUTPUT_ROOT = Path("Batch_Results_Phase 2")
OUTPUT_ROOT = Path("Script9_HP_Heating_Cooling_Derated_COP_vs_OAT")

RUN_ONLY_ACTIVE_SITES = True

# Plot hourly DERATED HP COP calculated by Script 6 for BOTH heating and cooling.
#
# Heating:
#   - Uses Script 6 derated heating COP directly.
#   - Defrost electricity is NOT included.
#   - Backup-heater-only operation is excluded.
#
# Cooling:
#   - Uses Script 6 derated cooling COP directly when available.
#   - CS HP and HS HP store adjusted cooling EER, which is converted to COP
#     using COP = EER / 3.413.
#
# No OAT binning, averaging, interpolation, or smoothing is applied here.
MIN_HP_ELECTRICITY_KWH = 1e-8

# Save the actual hourly COP points used in the plots.
SAVE_VALID_HOURLY_COP = True
PLOT_BY_LOCATION = True
PLOT_BY_VINTAGE_AND_SIZE = True

# New: one plot per location x vintage x floor area, with all HPs overlaid.
PLOT_ALL_HPS_BY_SITE_CASE = True

PLOT_DPI = 300
FIGSIZE = (10.5, 6.2)

KWH_TO_KBTU = 3.413


# =============================================================================
# Script 6 equipment-level columns
# =============================================================================

HP_SPECS = {
    "CS HP": {
        "heating_cop_col": "HP_CS_COP_Adj",
        "heating_elec_col": "HP_CS_HP_Heating_Elec_kWh",
        "cooling_performance_col": "HP_CS_Cooling_EER_Adj",
        "cooling_performance_type": "EER",
        "cooling_elec_col": "HP_CS_Cooling_Elec_kWh",
    },
    "HS HP": {
        "heating_cop_col": "HP_HS_COP_Adj",
        "heating_elec_col": "HP_HS_HP_Heating_Elec_kWh",
        "cooling_performance_col": "HP_HS_Cooling_EER_Adj",
        "cooling_performance_type": "EER",
        "cooling_elec_col": "HP_HS_Cooling_Elec_kWh",
    },
    "ccASHP": {
        "heating_cop_col": "ccASHP_COP",
        "heating_elec_col": "ccASHP_HP_Heating_Elec_kWh",
        "cooling_performance_col": "ccASHP_Cooling_COP",
        "cooling_performance_type": "COP",
        "cooling_elec_col": "ccASHP_Cooling_Elec_kWh",
    },
    "COP King": {
        "heating_cop_col": "COPKing_Heating_COP",
        "heating_elec_col": "COPKing_HP_Heating_Elec_kWh",
        "cooling_performance_col": "COPKing_Cooling_COP",
        "cooling_performance_type": "COP",
        "cooling_elec_col": "COPKing_Cooling_Elec_kWh",
    },
    "Mild Master": {
        "heating_cop_col": "MildMaster_Heating_COP",
        "heating_elec_col": "MildMaster_HP_Heating_Elec_kWh",
        "cooling_performance_col": "MildMaster_Cooling_COP",
        "cooling_performance_type": "COP",
        "cooling_elec_col": "MildMaster_Cooling_Elec_kWh",
    },
}



def parse_active(value) -> bool:
    if pd.isna(value):
        return False
    if isinstance(value, (int, float, np.integer, np.floating)):
        return value != 0
    return str(value).strip().lower() in {
        "1", "true", "t", "yes", "y", "active", "run"
    }


def canonical_site_name(value) -> str:
    return re.sub(
        r"_HYB(?:80|90|95)$",
        "",
        Path(str(value).strip()).stem,
        flags=re.IGNORECASE,
    )


def safe_name(value) -> str:
    text = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value).strip())
    return text.strip("_") or "case"


def site_metadata(site_name: str, floor_area=None) -> dict:
    text = canonical_site_name(site_name)
    m = re.match(
        r"^(?P<location>.+?)_(?P<weather>\d{4})_"
        r"(?P<vintage>\d{4})_(?P<area>\d+)sqft$",
        text,
        flags=re.IGNORECASE,
    )

    if m:
        location = m.group("location")
        vintage = int(m.group("vintage"))
        area = int(m.group("area"))
    else:
        vintage_match = re.search(r"(?<!\d)(1980|2006)(?!\d)", text)
        area_match = re.search(r"_(\d+)sqft(?:_|$)", text, re.IGNORECASE)

        vintage = int(vintage_match.group(1)) if vintage_match else np.nan
        area = int(area_match.group(1)) if area_match else np.nan

        if "_2022_" in text:
            location = text.split("_2022_", 1)[0]
        elif vintage_match:
            location = text[:vintage_match.start()].rstrip("_-")
        else:
            location = text

    if floor_area is not None and pd.notna(floor_area):
        area = int(float(floor_area))

    location = re.sub(r"[_,-]+", " ", location).strip()
    location = re.sub(r"\s+", " ", location)

    return {
        "Location": location,
        "Vintage_Year": vintage,
        "Floor_Area_sqft": area,
    }


def load_sites() -> pd.DataFrame:
    df = pd.read_csv(SITE_CONFIG_FILE, encoding="utf-8-sig")
    df.columns = df.columns.str.strip()

    if "site_name" not in df.columns:
        raise ValueError("site_configurations_ph2.csv is missing 'site_name'.")

    if RUN_ONLY_ACTIVE_SITES:
        if "active" not in df.columns:
            raise ValueError("site_configurations_ph2.csv is missing 'active'.")
        df = df[df["active"].apply(parse_active)].copy()

    df["_canonical"] = df["site_name"].astype(str).map(canonical_site_name)
    return df.drop_duplicates("_canonical").reset_index(drop=True)


def hourly_result_path(site_name: str) -> Path:
    site = canonical_site_name(site_name)

    candidates = [
        SCRIPT6_OUTPUT_ROOT / site / f"{site}_Hourly_Results.csv",
        SCRIPT6_OUTPUT_ROOT / f"{site}_Hourly_Results.csv",
        Path(f"{site}_Hourly_Results.csv"),
    ]

    for suffix in ("HYB80", "HYB90", "HYB95"):
        legacy = f"{site}_{suffix}"
        candidates.extend(
            [
                SCRIPT6_OUTPUT_ROOT / legacy / f"{legacy}_Hourly_Results.csv",
                SCRIPT6_OUTPUT_ROOT / f"{legacy}_Hourly_Results.csv",
                Path(f"{legacy}_Hourly_Results.csv"),
            ]
        )

    for path in candidates:
        if path.exists():
            return path

    raise FileNotFoundError(
        f"Script 6 hourly result not found for {site_name}."
    )


def required_columns() -> set[str]:
    """Columns required from Script 6 hourly results."""
    cols = {"OAT_F", "SH_MBH", "SC_MBH"}

    for spec in HP_SPECS.values():
        cols.add(spec["heating_cop_col"])
        cols.add(spec["heating_elec_col"])
        cols.add(spec["cooling_performance_col"])
        cols.add(spec["cooling_elec_col"])

    return cols


def load_hourly(site_name: str) -> pd.DataFrame:
    df = pd.read_csv(hourly_result_path(site_name))
    df.columns = df.columns.str.strip()

    missing = sorted(required_columns() - set(df.columns))
    if missing:
        raise ValueError(
            f"{site_name} is missing Script 6 hourly columns:\n"
            + "\n".join(f"  - {x}" for x in missing)
        )

    cols = list(required_columns())
    df[cols] = df[cols].apply(pd.to_numeric, errors="coerce")
    return df


def hourly_heating_derated_cop(
    df: pd.DataFrame,
    site_name: str,
    meta: dict,
    hp_type: str,
    spec: dict,
) -> pd.DataFrame:
    """Extract hourly derated HEATING COP directly from Script 6.

    Defrost is not included in COP. Hours with no HP-compressor heating are
    excluded, which also removes backup-heater-only operation.
    """
    oat = df["OAT_F"].to_numpy(float)
    load = df["SH_MBH"].fillna(0).to_numpy(float)
    cop = df[spec["heating_cop_col"]].fillna(0).to_numpy(float)
    hp_elec = df[spec["heating_elec_col"]].fillna(0).to_numpy(float)

    valid = (
        np.isfinite(oat)
        & np.isfinite(cop)
        & np.isfinite(hp_elec)
        & (load > 0)
        & (cop > 0)
        & (hp_elec > MIN_HP_ELECTRICITY_KWH)
    )

    out = pd.DataFrame(
        {
            "Site_Name": site_name,
            **meta,
            "HP_Type": hp_type,
            "Mode": "Heating",
            "OAT_F": oat,
            "Load_MBH": load,
            "Derated_HP_COP": cop,
            "HP_Electricity_kWh": hp_elec,
        }
    )
    return out.loc[valid].reset_index(drop=True)


def hourly_cooling_derated_cop(
    df: pd.DataFrame,
    site_name: str,
    meta: dict,
    hp_type: str,
    spec: dict,
) -> pd.DataFrame:
    """Extract hourly derated COOLING COP from Script 6.

    For CS HP and HS HP, Script 6 stores adjusted EER. Since MBH/kW has the
    same numerical value as kBtu/kWh (Btu/Wh), convert EER to COP using:

        COP = EER / 3.413

    ccASHP, COP King, and Mild Master already store cooling COP directly.
    """
    oat = df["OAT_F"].to_numpy(float)
    load = df["SC_MBH"].fillna(0).to_numpy(float)
    performance = (
        df[spec["cooling_performance_col"]]
        .fillna(0)
        .to_numpy(float)
    )
    hp_elec = df[spec["cooling_elec_col"]].fillna(0).to_numpy(float)

    if spec["cooling_performance_type"] == "EER":
        cop = performance / KWH_TO_KBTU
    elif spec["cooling_performance_type"] == "COP":
        cop = performance
    else:
        raise ValueError(
            f"Unknown cooling performance type for {hp_type}: "
            f"{spec['cooling_performance_type']}"
        )

    valid = (
        np.isfinite(oat)
        & np.isfinite(cop)
        & np.isfinite(hp_elec)
        & (load > 0)
        & (cop > 0)
        & (hp_elec > MIN_HP_ELECTRICITY_KWH)
    )

    out = pd.DataFrame(
        {
            "Site_Name": site_name,
            **meta,
            "HP_Type": hp_type,
            "Mode": "Cooling",
            "OAT_F": oat,
            "Load_MBH": load,
            "Derated_HP_COP": cop,
            "HP_Electricity_kWh": hp_elec,
        }
    )
    return out.loc[valid].reset_index(drop=True)


def build_hourly_plot_data(hourly: pd.DataFrame) -> pd.DataFrame:
    """
    Return actual hourly heating/cooling derated COP data for plotting.

    No OAT binning, averaging, or smoothing is applied.
    Every valid HP-operating hour remains one plotted point.
    """
    return (
        hourly
        .sort_values(
            [
                "Location",
                "Vintage_Year",
                "Floor_Area_sqft",
                "HP_Type",
                "Mode",
                "OAT_F",
            ]
        )
        .reset_index(drop=True)
    )


def build_site_summary(hourly: pd.DataFrame) -> pd.DataFrame:
    """Summarize derated COP separately for heating and cooling."""
    keys = [
        "Site_Name",
        "Location",
        "Vintage_Year",
        "Floor_Area_sqft",
        "HP_Type",
        "Mode",
    ]

    return (
        hourly.groupby(keys, as_index=False, dropna=False)
        .agg(
            HP_Operating_Hours=("Derated_HP_COP", "size"),
            Min_Operating_OAT_F=("OAT_F", "min"),
            Max_Operating_OAT_F=("OAT_F", "max"),
            Min_Derated_HP_COP=("Derated_HP_COP", "min"),
            Median_Derated_HP_COP=("Derated_HP_COP", "median"),
            Max_Derated_HP_COP=("Derated_HP_COP", "max"),
        )
    )


def plot_by_location(hourly: pd.DataFrame) -> int:
    """
    One figure per HP type + location.

    Actual hourly heating and cooling derated COP points are shown together.
    No temperature binning is used.
    """
    if not PLOT_BY_LOCATION:
        return 0

    count = 0

    for hp_type in HP_SPECS:
        hp_df = hourly[hourly["HP_Type"] == hp_type]

        for location in sorted(hp_df["Location"].dropna().unique()):
            p = hp_df[hp_df["Location"] == location]

            if p.empty:
                continue

            fig, ax = plt.subplots(figsize=FIGSIZE)

            for (vintage, area, mode), case in p.groupby(
                ["Vintage_Year", "Floor_Area_sqft", "Mode"],
                dropna=False,
            ):
                marker = "o" if mode == "Heating" else "x"
                label = f"{int(vintage)} | {int(area)} sqft | {mode}"

                ax.scatter(
                    case["OAT_F"],
                    case["Derated_HP_COP"],
                    s=12,
                    alpha=0.35,
                    marker=marker,
                    label=label,
                )

            ax.set_xlabel("Outdoor Air Temperature (°F)")
            ax.set_ylabel("Derated Hourly HP COP")
            ax.set_title(
                f"{hp_type}: Derated Heating and Cooling COP vs OAT\n"
                f"{location} | defrost excluded"
            )
            ax.grid(alpha=0.3)
            ax.legend(
                title="Vintage | Building size | Mode",
                fontsize=7,
                ncol=2,
            )

            out_dir = OUTPUT_ROOT / "By_Location" / safe_name(hp_type)
            out_dir.mkdir(parents=True, exist_ok=True)

            fig.tight_layout()
            fig.savefig(
                out_dir / f"{safe_name(location)}.png",
                dpi=PLOT_DPI,
                bbox_inches="tight",
            )
            plt.close(fig)
            count += 1

    return count


def plot_by_vintage_and_size(hourly: pd.DataFrame) -> int:
    """
    One figure per HP type + vintage + floor area.

    Actual hourly heating and cooling derated COP points are shown together.
    Different labels identify location and operating mode.
    """
    if not PLOT_BY_VINTAGE_AND_SIZE:
        return 0

    count = 0

    for hp_type in HP_SPECS:
        hp_df = hourly[hourly["HP_Type"] == hp_type]

        combos = (
            hp_df[["Vintage_Year", "Floor_Area_sqft"]]
            .drop_duplicates()
            .itertuples(index=False, name=None)
        )

        for vintage, area in combos:
            p = hp_df[
                (hp_df["Vintage_Year"] == vintage)
                & (hp_df["Floor_Area_sqft"] == area)
            ]

            if p.empty:
                continue

            fig, ax = plt.subplots(figsize=FIGSIZE)

            for (location, mode), case in p.groupby(
                ["Location", "Mode"],
                dropna=False,
            ):
                marker = "o" if mode == "Heating" else "x"

                ax.scatter(
                    case["OAT_F"],
                    case["Derated_HP_COP"],
                    s=10,
                    alpha=0.30,
                    marker=marker,
                    label=f"{location} | {mode}",
                )

            ax.set_xlabel("Outdoor Air Temperature (°F)")
            ax.set_ylabel("Derated Hourly HP COP")
            ax.set_title(
                f"{hp_type}: Derated Heating and Cooling COP vs OAT\n"
                f"Vintage {int(vintage)} | {int(area)} sqft | defrost excluded"
            )
            ax.grid(alpha=0.3)
            ax.legend(
                title="Location | Mode",
                fontsize=7,
                ncol=2,
            )

            out_dir = (
                OUTPUT_ROOT
                / "By_Vintage_and_Size"
                / safe_name(hp_type)
            )
            out_dir.mkdir(parents=True, exist_ok=True)

            fig.tight_layout()
            fig.savefig(
                out_dir / f"Vintage_{int(vintage)}_{int(area)}sqft.png",
                dpi=PLOT_DPI,
                bbox_inches="tight",
            )
            plt.close(fig)
            count += 1

    return count


def plot_all_hps_by_site_case(hourly: pd.DataFrame) -> int:
    """
    Create one figure for each location x vintage x floor area.

    All HP types are overlaid. Each HP may contribute:
        - Heating derated COP
        - Cooling derated COP

    Actual hourly OAT values are used directly. No binning, averaging,
    interpolation, or smoothing is applied.
    """
    if not PLOT_ALL_HPS_BY_SITE_CASE:
        return 0

    count = 0

    case_cols = [
        "Location",
        "Vintage_Year",
        "Floor_Area_sqft",
    ]

    cases = (
        hourly[case_cols]
        .drop_duplicates()
        .sort_values(case_cols)
        .itertuples(index=False, name=None)
    )

    for location, vintage, area in cases:
        plot_df = hourly[
            (hourly["Location"] == location)
            & (hourly["Vintage_Year"] == vintage)
            & (hourly["Floor_Area_sqft"] == area)
        ].copy()

        if plot_df.empty:
            continue

        fig, ax = plt.subplots(figsize=FIGSIZE)
        plotted_any = False

        for hp_type in HP_SPECS:
            for mode in ("Heating", "Cooling"):
                case = plot_df[
                    (plot_df["HP_Type"] == hp_type)
                    & (plot_df["Mode"] == mode)
                ]

                if case.empty:
                    continue

                marker = "o" if mode == "Heating" else "x"

                ax.scatter(
                    case["OAT_F"],
                    case["Derated_HP_COP"],
                    s=14,
                    alpha=0.35,
                    marker=marker,
                    label=f"{hp_type} — {mode}",
                )

                plotted_any = True

        if not plotted_any:
            plt.close(fig)
            continue

        ax.set_xlabel("Outdoor Air Temperature (°F)")
        ax.set_ylabel("Derated Hourly HP COP")
        ax.set_title(
            "Derated Heating and Cooling COP vs OAT — All Heat Pumps\n"
            f"{location} | Vintage {int(vintage)} | {int(area)} sqft\n"
            "Heating COP excludes defrost; cooling COP uses derated performance"
        )

        ax.grid(alpha=0.3)
        ax.legend(
            title="Heat pump — Mode",
            fontsize=8,
            ncol=2,
        )

        out_dir = OUTPUT_ROOT / "All_HPs_By_Site_Case"
        out_dir.mkdir(parents=True, exist_ok=True)

        out_name = (
            f"{safe_name(location)}_"
            f"Vintage_{int(vintage)}_"
            f"{int(area)}sqft_"
            "All_HP_Heating_Cooling_Derated_COP_vs_OAT.png"
        )

        fig.tight_layout()
        fig.savefig(
            out_dir / out_name,
            dpi=PLOT_DPI,
            bbox_inches="tight",
        )
        plt.close(fig)

        count += 1

    return count


def main() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    sites = load_sites()
    all_hourly = []

    print(f"Loaded {len(sites)} physical site(s).")

    for row in sites.itertuples(index=False):
        site_name = canonical_site_name(row.site_name)
        floor_area = getattr(row, "floor_area_sqft", None)
        meta = site_metadata(site_name, floor_area)

        print(f"\nProcessing {site_name}")
        df = load_hourly(site_name)

        for hp_type, spec in HP_SPECS.items():
            heating_result = hourly_heating_derated_cop(
                df,
                site_name,
                meta,
                hp_type,
                spec,
            )
            cooling_result = hourly_cooling_derated_cop(
                df,
                site_name,
                meta,
                hp_type,
                spec,
            )

            if not heating_result.empty:
                all_hourly.append(heating_result)

            if not cooling_result.empty:
                all_hourly.append(cooling_result)

            print(
                f"  {hp_type}: "
                f"{len(heating_result):,} heating hours, "
                f"{len(cooling_result):,} cooling hours"
            )

    if not all_hourly:
        raise ValueError("No valid HP-only operating data were found.")

    hourly = pd.concat(all_hourly, ignore_index=True)
    hourly = build_hourly_plot_data(hourly)
    summary = build_site_summary(hourly)

    summary_path = OUTPUT_ROOT / "Heating_Cooling_Derated_HP_COP_Site_Summary.csv"
    hourly_path = OUTPUT_ROOT / "Hourly_Heating_Cooling_Derated_HP_COP_All_Sites.csv"

    summary.to_csv(summary_path, index=False)

    if SAVE_VALID_HOURLY_COP:
        hourly.to_csv(
            hourly_path,
            index=False,
        )

    n_location = plot_by_location(hourly)
    n_vintage_size = plot_by_vintage_and_size(hourly)
    n_all_hps = plot_all_hps_by_site_case(hourly)

    print("\nCompleted.")
    if SAVE_VALID_HOURLY_COP:
        print(f"Hourly COP data: {hourly_path}")
    print(f"Site summary: {summary_path}")
    print(f"Plots by location: {n_location}")
    print(f"Plots by vintage/size: {n_vintage_size}")
    print(f"All-HP comparison plots by site case: {n_all_hps}")
    print(
        "Heating COP uses Script 6 derated heating COP and excludes defrost."
    )
    print(
        "Cooling COP uses Script 6 derated cooling performance; "
        "CS/HS adjusted EER is converted to COP by dividing by 3.413."
    )


if __name__ == "__main__":
    main()
