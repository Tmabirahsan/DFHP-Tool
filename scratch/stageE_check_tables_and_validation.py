# Read-only cross-table checks (Table 1/2/3) for Chicago 1980 1800 sqft and
# inspection of the Tool validation outputs. Prints results only.

from pathlib import Path
import pandas as pd
import openpyxl

# Source folder (read-only). The \\?\ prefix lets Windows open paths longer than 260 characters.
R = Path(r"\\?\C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)


def building_rows(table):
    """Keep rows for Chicago IL, 1980 vintage, 1800 sqft."""
    location_ok = table["Location"] == "Chicago IL"
    vintage_ok = table["Vintage_Year"] == 1980
    area_ok = table["Floor_Area_sqft"] == 1800
    rows = table[location_ok & vintage_ok & area_ok]
    return rows


def show_table1():
    """Print the Chicago rows from Table 1 (fixed switchover + single units)."""
    path = R / "Script6_Table1_Fixed_Switchover" / "Table1_Fixed_Switchover_Lookup_All_Sites.csv"
    table = pd.read_csv(path)
    print("Table 1 columns:", list(table.columns))
    rows = building_rows(table)
    columns = ["Control_Type", "Furnace_Type", "Furnace_AFUE_pct", "Hybrid_Type", "HP_Type",
               "Switchover_Temperature_F", "Annual_Total_Electricity_kWh", "Annual_Gas_kBtu",
               "Annual_Electric_Emissions_lbs_CO2", "Annual_Gas_Emissions_lbs_CO2",
               "Total_Installed_Cost_USD"]
    present = []
    for name in columns:
        if name in rows.columns:
            present.append(name)
    print(rows[present].to_string(index=False))
    return rows


def show_table2():
    """Print a few Chicago Table 2 rows and the price-ratio range."""
    path = R / "Script7_Smart_Cost_Analysis" / "Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv"
    table = pd.read_csv(path)
    print("Table 2 columns:", list(table.columns))
    rows = building_rows(table)
    ratio_col = "Electricity_to_Gas_Price_Ratio"
    print("Chicago Table 2 rows:", len(rows), " ratio range:", rows[ratio_col].min(), "-", rows[ratio_col].max())
    # Show HYB1/HYB4 AFUE-95 near a ratio of 3 and the installed costs
    subset = rows[(rows["Furnace_AFUE_pct"] == 95) & (rows["Hybrid_Type"].isin(["HYB1", "HYB4"]))]
    near = subset[(subset[ratio_col] > 2.4) & (subset[ratio_col] < 3.6)]
    columns = ["Hybrid_Type", ratio_col, "Annual_Total_Electricity_kWh", "Annual_Gas_kBtu",
               "Annual_Electric_Emissions_lbs_CO2", "Annual_Gas_Emissions_lbs_CO2", "Total_Installed_Cost_USD"]
    print(near[columns].head(30).to_string(index=False))
    return rows


def compare_installed_costs(t1_rows, t2_rows):
    """Compare installed costs per hybrid/AFUE across Tables 1, 2 and 3."""
    path3 = R / "Script8_Smart_Emission_Decarbonization" / "Chicago_IL_2022_1980_1800sqft" / "Table3_Smart_Emission_Decarbonization_15Year_Lookup.csv"
    t3_rows = pd.read_csv(path3)
    print("Hybrid AFUE | T1 cost | T2 cost | T3 cost")
    for hybrid in ["HYB1", "HYB2", "HYB3", "HYB4", "HYB5"]:
        for afue in [80, 90, 95]:
            c1 = t1_rows[(t1_rows["Hybrid_Type"] == hybrid) & (t1_rows["Furnace_AFUE_pct"] == afue)]["Total_Installed_Cost_USD"]
            c2 = t2_rows[(t2_rows["Hybrid_Type"] == hybrid) & (t2_rows["Furnace_AFUE_pct"] == afue)]["Total_Installed_Cost_USD"]
            c3 = t3_rows[(t3_rows["Hybrid_Type"] == hybrid) & (t3_rows["Furnace_AFUE_pct"] == afue)]["Total_Installed_Cost_USD"]
            v1 = c1.iloc[0] if len(c1) > 0 else None
            v2 = c2.iloc[0] if len(c2) > 0 else None
            v3 = c3.iloc[0] if len(c3) > 0 else None
            print(f"{hybrid} {afue} | {v1} | {v2} | {v3}")


def show_validation_outputs():
    """Print what location/inputs the Tool validation CSVs were built for."""
    folder = R / "Tool validation"
    annual = pd.read_csv(folder / "annual_results_all_strategies.csv")
    life = pd.read_csv(folder / "lifecycle_summary_all_strategies.csv")
    print("annual_results columns:", list(annual.columns))
    print("annual_results buildings:")
    print(annual[["Location", "Vintage_Year", "Floor_Area_sqft"]].drop_duplicates().to_string(index=False))
    print("annual_results year-1 prices:", annual[annual["Year"] == 1][["Electricity_Price_USD_kWh", "Gas_Price_USD_therm", "Electricity_Gas_Price_Ratio"]].drop_duplicates().to_string(index=False))
    print("annual_results year-15 prices / multiplier:", annual[annual["Year"] == 15][["Electricity_Price_USD_kWh", "Gas_Price_USD_therm", "Grid_MOER_Multiplier"]].drop_duplicates().to_string(index=False))
    print("annual rows:", len(annual), " cases:", annual["Case_ID"].nunique())
    print("lifecycle buildings:")
    print(life[["Location", "Vintage_Year", "Floor_Area_sqft"]].drop_duplicates().to_string(index=False))
    print("lifecycle rows:", len(life), " columns:", list(life.columns))
    # Smart emission and baseline rows of the lifecycle summary
    picks = life[life["Strategy"].isin(["Furnace + AC", "Hybrid Smart Emission", "Hybrid Smart Cost"])]
    columns = ["Case_ID", "Installed_Cost_USD", "Total_15yr_Total_Energy_Cost_USD",
               "Total_15yr_Total_Emissions_lbs", "15yr_Cost_Savings_vs_Baseline_USD"]
    print(picks[columns].to_string(index=False))
    # Do annual and lifecycle agree (same run)?
    sums = annual.groupby("Case_ID")["Annual_Total_Energy_Cost_USD"].sum()
    merged = life.set_index("Case_ID")["Total_15yr_Total_Energy_Cost_USD"]
    joined = pd.concat([sums, merged], axis=1, join="outer")
    joined.columns = ["annual_sum", "lifecycle"]
    joined["diff"] = joined["annual_sum"] - joined["lifecycle"]
    print("annual vs lifecycle cost max abs diff:", joined["diff"].abs().max(), " missing:", joined["diff"].isna().sum())
    # Show the lookup methods used
    print(annual["Lookup_Method"].value_counts().to_string())


def dump_workbook(name):
    """Print every non-empty cell of a validation workbook (values, plus formulas if any)."""
    path = R / "Tool validation" / name
    book_values = openpyxl.load_workbook(path, data_only=True)
    book_formulas = openpyxl.load_workbook(path, data_only=False)
    for sheet_name in book_values.sheetnames:
        sheet = book_values[sheet_name]
        sheet_f = book_formulas[sheet_name]
        print(f"--- {name} / {sheet_name} ({sheet.max_row}x{sheet.max_column})")
        for row in sheet.iter_rows():
            parts = []
            for cell in row:
                if cell.value is None:
                    continue
                formula = sheet_f[cell.coordinate].value
                text = f"{cell.coordinate}={cell.value}"
                if isinstance(formula, str) and formula.startswith("="):
                    text = text + f" [{formula}]"
                parts.append(text)
            if len(parts) > 0:
                print(" | ".join(parts))
        # Also list any cell comments
        for row in sheet_f.iter_rows():
            for cell in row:
                if cell.comment is not None:
                    print("COMMENT", cell.coordinate, cell.comment.text)


def main():
    """Run cross-table and validation checks."""
    print("=== Table 1 Chicago ===")
    t1_rows = show_table1()
    print("\n=== Table 2 Chicago ===")
    t2_rows = show_table2()
    print("\n=== Installed costs across tables ===")
    compare_installed_costs(t1_rows, t2_rows)
    print("\n=== Tool validation CSVs ===")
    show_validation_outputs()
    print("\n=== Validation workbooks ===")
    dump_workbook("Validation summary.xlsx")
    dump_workbook("Validation summary_Meng.xlsx")


main()
