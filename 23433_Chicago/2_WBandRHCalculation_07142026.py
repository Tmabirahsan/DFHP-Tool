# Created by Meng Kong to calculate RH and wet-bulb temperature for all locations from cleaned 
# ISD-Lite weather data, 06/09/2026
# Updated to set dewpoint equal to dry-bulb temperature when dewpoint > dry-bulb.

import pandas as pd
import numpy as np
from pathlib import Path
from psychrolib import (
    SetUnitSystem,
    SI,
    GetRelHumFromTDewPoint,
    GetTWetBulbFromTDewPoint,
)


# -----------------------------
# 1. Set PsychroLib unit system
# -----------------------------
SetUnitSystem(SI)


# -----------------------------
# 2. File paths
# -----------------------------
folder = Path("Weather_Cleaned")

input_file = folder / "all_locations_drybulb_dewpoint.csv"
output_file = folder / "all_locations_DB_DP_RH_WB.csv"


# -----------------------------
# 3. Read combined weather data
# -----------------------------
df = pd.read_csv(input_file)

# Make sure datetime is treated as datetime
df["datetime"] = pd.to_datetime(df["datetime"])


# -----------------------------
# 4. Atmospheric pressure
# -----------------------------
# PsychroLib SI pressure unit is Pa.
# This uses standard atmospheric pressure.
# If you later want more accuracy, you can use location-specific station pressure.
pressure_pa = 101325


# -----------------------------
# 5. Helper functions
# -----------------------------
def calc_rh(drybulb_c, dewpoint_c):
    """Calculate relative humidity in percent from dry-bulb and dewpoint temperature."""
    if pd.isna(drybulb_c) or pd.isna(dewpoint_c):
        return np.nan

    return GetRelHumFromTDewPoint(
        drybulb_c,
        dewpoint_c
    ) * 100


def calc_wetbulb(drybulb_c, dewpoint_c):
    """Calculate wet-bulb temperature in Celsius from dry-bulb and dewpoint temperature."""
    if pd.isna(drybulb_c) or pd.isna(dewpoint_c):
        return np.nan

    return GetTWetBulbFromTDewPoint(
        drybulb_c,
        dewpoint_c,
        pressure_pa
    )


def c_to_f(temp_c):
    """Convert Celsius to Fahrenheit."""
    if pd.isna(temp_c):
        return np.nan

    return temp_c * 9 / 5 + 32


def adjust_dewpoint_if_needed(df, drybulb_col, dewpoint_col, location):
    """
    If dewpoint is above dry-bulb temperature, set dewpoint equal to dry-bulb.

    This avoids PsychroLib errors because physically dewpoint should not be
    greater than dry-bulb temperature. The correction is applied only where
    both values are present and dewpoint > drybulb.
    """
    invalid_mask = (
        df[drybulb_col].notna()
        & df[dewpoint_col].notna()
        & (df[dewpoint_col] > df[drybulb_col])
    )

    adjustment_count = int(invalid_mask.sum())

    if adjustment_count > 0:
        max_difference = (
            df.loc[invalid_mask, dewpoint_col] - df.loc[invalid_mask, drybulb_col]
        ).max()

        print(
            f"Adjusted {adjustment_count} dewpoint values for {location} "
            f"where dewpoint was above dry-bulb. "
            f"Max adjustment: {max_difference:.3f} °C"
        )

        df.loc[invalid_mask, dewpoint_col] = df.loc[invalid_mask, drybulb_col]

    return adjustment_count


# -----------------------------
# 6. Find all locations automatically
# -----------------------------
# This assumes columns are named like:
# Bend_drybulb_c
# Bend_dewpoint_c
# Chicago_drybulb_c
# Chicago_dewpoint_c

drybulb_cols = [col for col in df.columns if col.endswith("_drybulb_c")]

locations = [
    col.replace("_drybulb_c", "")
    for col in drybulb_cols
]

print(f"Found {len(locations)} locations:")
for loc in locations:
    print(f"  - {loc}")


# -----------------------------
# 7. Calculate RH and wet-bulb for each location
# -----------------------------
dewpoint_adjustment_summary = []

for loc in locations:
    drybulb_col = f"{loc}_drybulb_c"
    dewpoint_col = f"{loc}_dewpoint_c"

    rh_col = f"{loc}_RH_percent"
    wetbulb_c_col = f"{loc}_wetbulb_c"
    wetbulb_f_col = f"{loc}_wetbulb_f"
    drybulb_f_col = f"{loc}_drybulb_f"
    dewpoint_f_col = f"{loc}_dewpoint_f"

    # Check that matching dewpoint column exists
    if dewpoint_col not in df.columns:
        print(f"Warning: Cannot find dewpoint column for {loc}. Skipping this location.")
        continue

    # Fix physically inconsistent values before calling PsychroLib.
    # If dewpoint > dry-bulb, set dewpoint equal to dry-bulb.
    adjustment_count = adjust_dewpoint_if_needed(
        df=df,
        drybulb_col=drybulb_col,
        dewpoint_col=dewpoint_col,
        location=loc,
    )
    dewpoint_adjustment_summary.append(
        {
            "location": loc,
            "dewpoint_above_drybulb_adjusted_count": adjustment_count,
        }
    )

    # Calculate RH
    df[rh_col] = df.apply(
        lambda row: calc_rh(
            row[drybulb_col],
            row[dewpoint_col]
        ),
        axis=1
    )

    # Calculate wet-bulb temperature in Celsius
    df[wetbulb_c_col] = df.apply(
        lambda row: calc_wetbulb(
            row[drybulb_col],
            row[dewpoint_col]
        ),
        axis=1
    )

    # Convert dry-bulb, dewpoint, and wet-bulb to Fahrenheit
    df[drybulb_f_col] = df[drybulb_col].apply(c_to_f)
    df[dewpoint_f_col] = df[dewpoint_col].apply(c_to_f)
    df[wetbulb_f_col] = df[wetbulb_c_col].apply(c_to_f)


# -----------------------------
# 8. Reorder columns
# -----------------------------
ordered_cols = ["datetime"]

for loc in locations:
    drybulb_c_col = f"{loc}_drybulb_c"
    drybulb_f_col = f"{loc}_drybulb_f"
    dewpoint_c_col = f"{loc}_dewpoint_c"
    dewpoint_f_col = f"{loc}_dewpoint_f"
    rh_col = f"{loc}_RH_percent"
    wetbulb_c_col = f"{loc}_wetbulb_c"
    wetbulb_f_col = f"{loc}_wetbulb_f"

    location_cols = [
        drybulb_c_col,
        drybulb_f_col,
        dewpoint_c_col,
        dewpoint_f_col,
        rh_col,
        wetbulb_c_col,
        wetbulb_f_col,
    ]

    # Only add columns that actually exist
    ordered_cols.extend([col for col in location_cols if col in df.columns])

df_out = df[ordered_cols]


# -----------------------------
# 9. Save output
# -----------------------------
df_out.to_csv(output_file, index=False)

# Save a small summary of dewpoint corrections.
adjustment_summary_file = folder / "dewpoint_adjustment_summary.csv"
pd.DataFrame(dewpoint_adjustment_summary).to_csv(adjustment_summary_file, index=False)

print("")
print(df_out.head())
print(f"Saved output file to: {output_file}")
print(f"Saved dewpoint adjustment summary to: {adjustment_summary_file}")