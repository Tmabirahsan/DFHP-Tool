# Read-only checks of Script 8 (Table 3) output for Chicago_IL_2022_1980_1800sqft.
# Nothing is written to the source folder; results are printed to the screen.

from pathlib import Path
import pandas as pd

# Source folder (read-only). The \\?\ prefix lets Windows open paths longer than 260 characters.
R = Path(r"\\?\C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
SITE = "Chicago_IL_2022_1980_1800sqft"

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)


def load_site_table3():
    """Read the per-site Table 3 lookup CSV for the Chicago case."""
    path = R / "Script8_Smart_Emission_Decarbonization" / SITE / "Table3_Smart_Emission_Decarbonization_15Year_Lookup.csv"
    table = pd.read_csv(path)
    return table


def show_year1_vs_year15(table):
    """Print AFUE-95 rows for years 1 and 15 at 1%, 5%, 10% decarbonization."""
    # Keep only the AFUE-95 furnace rows
    afue95 = table[table["Furnace_AFUE_pct"] == 95]
    # Keep years 1 and 15
    years_mask = afue95["Year"].isin([1, 15])
    rates_mask = afue95["Annual_Electricity_Decarbonization_Rate_pct"].isin([1.0, 5.0, 10.0])
    subset = afue95[years_mask & rates_mask]
    columns = [
        "Hybrid_Type", "HP_Type", "Annual_Electricity_Decarbonization_Rate_pct", "Year",
        "Grid_MOER_Multiplier", "Annual_Total_Electricity_kWh", "Annual_Gas_kBtu",
        "Annual_Electric_Emissions_lbs_CO2", "Annual_Gas_Emissions_lbs_CO2",
        "Annual_Total_Emissions_lbs_CO2", "HP_Heating_Hours", "Furnace_Heating_Hours",
        "Total_Installed_Cost_USD",
    ]
    print(subset[columns].sort_values(["Hybrid_Type", "Annual_Electricity_Decarbonization_Rate_pct", "Year"]).to_string(index=False))


def check_monotonic(table):
    """Check emissions fall with year (fixed rate) and with rate (fixed year)."""
    problems_year = 0
    problems_rate = 0
    group_cols = ["Furnace_AFUE_pct", "Hybrid_Type", "Annual_Electricity_Decarbonization_Rate_pct"]
    # Loop over each furnace/hybrid/rate series and compare consecutive years
    for key, group in table.groupby(group_cols):
        ordered = group.sort_values("Year")
        values = ordered["Annual_Total_Emissions_lbs_CO2"].tolist()
        for i in range(1, len(values)):
            if values[i] > values[i - 1] + 1e-6:
                problems_year = problems_year + 1
    # Loop over each furnace/hybrid/year series and compare consecutive rates
    group_cols2 = ["Furnace_AFUE_pct", "Hybrid_Type", "Year"]
    for key, group in table.groupby(group_cols2):
        ordered = group.sort_values("Annual_Electricity_Decarbonization_Rate_pct")
        values = ordered["Annual_Total_Emissions_lbs_CO2"].tolist()
        for i in range(1, len(values)):
            if values[i] > values[i - 1] + 1e-6:
                problems_rate = problems_rate + 1
    print("Non-monotonic steps vs year:", problems_year)
    print("Non-monotonic steps vs rate:", problems_rate)


def compare_year1_with_script6(table):
    """Compare Table 3 year-1 totals with Script 6 Smart Control-Emission totals (AFUE-95)."""
    script6_path = R / "Batch_Results_Phase 2" / SITE / "Annual_Marginal_Operating_Emissions_by_Equipment.csv"
    script6 = pd.read_csv(script6_path, encoding="utf-8")
    # Year 1 at any rate has multiplier 1; use the 1% rows
    year1 = table[(table["Year"] == 1) & (table["Annual_Electricity_Decarbonization_Rate_pct"] == 1.0)]
    print("Hybrid AFUE | Table3_Y1_total | Script6_SmartEmission_total | diff")
    for hybrid in ["HYB1", "HYB2", "HYB3", "HYB4", "HYB5"]:
        strategy_name = hybrid + " Smart Control-Emission"
        s6_row = script6[script6["Strategy"] == strategy_name]
        s6_total = float(s6_row["Total_Annual_Emissions_lbs_CO2"].iloc[0])
        for afue in [80, 90, 95]:
            t3_row = year1[(year1["Hybrid_Type"] == hybrid) & (year1["Furnace_AFUE_pct"] == afue)]
            t3_total = float(t3_row["Annual_Total_Emissions_lbs_CO2"].iloc[0])
            diff = t3_total - s6_total
            print(f"{hybrid} {afue} | {t3_total:10.2f} | {s6_total:10.2f} | {diff:9.3f}")


def compare_with_all_sites_file(table):
    """Check the per-site file equals the Chicago rows in the combined All_Sites file."""
    path = R / "Script8_Smart_Emission_Decarbonization" / "Table3_Smart_Emission_Decarbonization_15Year_Lookup_All_Sites.csv"
    pieces = []
    # Read the large combined file in chunks and keep only this site
    for chunk in pd.read_csv(path, chunksize=200000):
        part = chunk[chunk["Site_Name"] == SITE]
        pieces.append(part)
    combined = pd.concat(pieces, ignore_index=True)
    print("Rows in site file:", len(table), " rows in All_Sites for site:", len(combined))
    # Compare the total emissions column after aligning order
    keys = ["Furnace_AFUE_pct", "Hybrid_Type", "Annual_Electricity_Decarbonization_Rate_pct", "Year"]
    a = table.sort_values(keys).reset_index(drop=True)
    b = combined.sort_values(keys).reset_index(drop=True)
    max_diff = (a["Annual_Total_Emissions_lbs_CO2"] - b["Annual_Total_Emissions_lbs_CO2"]).abs().max()
    print("Max abs diff total emissions site vs All_Sites:", max_diff)
    print("Locations in All_Sites (sample chunk scan):", sorted(combined["Location"].unique()))


def check_gas_factor():
    """Print the gas emission factor and MOER stats used by Script 6 hourly output."""
    path = R / "Batch_Results_Phase 2" / SITE / (SITE + "_Hourly_Results.csv")
    hourly = pd.read_csv(path, usecols=["Hour", "Hourly_MOER_lbs_per_MWh", "Hourly_Gas_lbs_per_MMBtu"])
    print("Gas factor unique values (lbs/MMBtu):", hourly["Hourly_Gas_lbs_per_MMBtu"].unique()[:10])
    print("MOER stats (lbs/MWh):")
    print(hourly["Hourly_MOER_lbs_per_MWh"].describe().to_string())
    nan_count = hourly["Hourly_MOER_lbs_per_MWh"].isna().sum()
    print("MOER NaN hours:", nan_count)


def main():
    """Run all Chicago Table 3 checks."""
    table = load_site_table3()
    print("Rows:", len(table))
    print("\n=== Year 1 vs Year 15 (AFUE-95) ===")
    show_year1_vs_year15(table)
    print("\n=== Monotonicity ===")
    check_monotonic(table)
    print("\n=== Year 1 vs Script 6 ===")
    compare_year1_with_script6(table)
    print("\n=== Site file vs All_Sites ===")
    compare_with_all_sites_file(table)
    print("\n=== Gas factor / MOER ===")
    check_gas_factor()


main()
