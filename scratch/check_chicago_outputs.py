"""Compare existing Chicago Script-6 outputs with the scratch re-run and run sanity checks."""
from pathlib import Path

import numpy as np
import pandas as pd

# Paths to the original outputs (read only) and the scratch re-run
SOURCE_DIR = Path(
    r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents"
    r"\General\Application Development\Phase 2\23433"
)
SCRATCH_DIR = Path(
    r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\Desktop\Ongoing\23433_Hybrid_Heating_Tool\scratch"
)
SITE_NAME = "Chicago_IL_2022_1980_1800sqft"
ORIG_DIR = SOURCE_DIR / "Batch_Results_Phase 2" / SITE_NAME
RERUN_DIR = SCRATCH_DIR / "rerun_outputs" / SITE_NAME


def compare_csv(file_name):
    """Print the largest numeric difference between the original and re-run copy of one CSV."""
    original = pd.read_csv(ORIG_DIR / file_name)
    rerun = pd.read_csv(RERUN_DIR / file_name)

    # Check shapes and column names first
    if original.shape != rerun.shape:
        print(f"{file_name}: SHAPE DIFFERS {original.shape} vs {rerun.shape}")
    missing_in_rerun = []
    for column in original.columns:
        if column not in rerun.columns:
            missing_in_rerun.append(column)
    extra_in_rerun = []
    for column in rerun.columns:
        if column not in original.columns:
            extra_in_rerun.append(column)
    if missing_in_rerun or extra_in_rerun:
        print(f"{file_name}: columns only in original={missing_in_rerun}, only in rerun={extra_in_rerun}")

    # Compare every shared numeric column
    worst_column = None
    worst_diff = 0.0
    for column in original.columns:
        if column not in rerun.columns:
            continue
        if not pd.api.types.is_numeric_dtype(original[column]):
            continue
        rows = min(len(original), len(rerun))
        diff = (original[column].iloc[:rows] - rerun[column].iloc[:rows]).abs().max()
        if pd.notna(diff) and diff > worst_diff:
            worst_diff = diff
            worst_column = column
    print(f"{file_name}: max abs diff = {worst_diff:.3g} (column {worst_column})")


def main():
    """Run all comparisons and checks."""
    # 1. Compare every summary CSV
    summary_files = [
        "Data_Summary.csv",
        "Annual_HVAC_Energy_by_Fuel_and_End_Use_kBtu.csv",
        "Annual_Electricity_Consumption_by_End_Use.csv",
        "Annual_HVAC_Operating_Cost_by_Equipment_and_End_Use.csv",
        "Annual_Marginal_Operating_Emissions_by_Equipment.csv",
        "Annual_Difference_and_LCC_vs_AFUE-95pct.csv",
        "Peak_Hourly_Total_Electricity_Demand_by_Strategy.csv",
        "Peak_Hourly_Heating_Electricity_Demand_by_Strategy.csv",
        "Peak_Hourly_Cooling_Electricity_Demand_by_Strategy.csv",
        "Peak_Hourly_Total_Gas_Demand_by_Strategy.csv",
    ]
    print("=== Summary CSV comparison (original vs re-run) ===")
    for file_name in summary_files:
        compare_csv(file_name)

    # 2. Compare the hourly file
    print("\n=== Hourly file comparison ===")
    compare_csv(f"{SITE_NAME}_Hourly_Results.csv")


if __name__ == "__main__":
    main()
