# Run Script 10's lifecycle() for the Chicago 1980 1800 sqft case WITHOUT touching
# the source folder: the script is loaded as a module and all outputs go to scratch.

from pathlib import Path
import importlib.util
import pandas as pd

# Source folder (read-only). The \\?\ prefix lets Windows open paths longer than 260 characters.
R = Path(r"\\?\C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
OUT_DIR = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\Desktop\Ongoing\23433_Hybrid_Heating_Tool\scratch\script10_chicago_out")

pd.set_option("display.width", 250)


def load_script10():
    """Load 10_Final_validation.py as a module (its main() is not called)."""
    script_path = R / "10_Final_validation.py"
    spec = importlib.util.spec_from_file_location("final_validation", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    """Build a Chicago config, run lifecycle(), print key results."""
    module = load_script10()
    # Start from the script's own CONFIG and change only the building/prices/output
    config = dict(module.CONFIG)
    config["table1"] = R / "Script6_Table1_Fixed_Switchover" / "Table1_Fixed_Switchover_Lookup_All_Sites.csv"
    config["table2"] = R / "Script7_Smart_Cost_Analysis" / "Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv"
    config["table3"] = R / "Script8_Smart_Emission_Decarbonization" / "Table3_Smart_Emission_Decarbonization_15Year_Lookup_All_Sites.csv"
    config["output_dir"] = OUT_DIR
    config["location"] = "Chicago IL"
    config["vintage_year"] = 1980
    config["floor_area_sqft"] = 1800
    config["baseline_furnace_afue_pct"] = 95
    # Chicago model prices from Updated_Input_Files/Energy_factor_Chicago_IL_2022.csv
    config["electricity_price_year1_usd_per_kwh"] = 0.13
    config["gas_price_year1_usd_per_therm"] = 0.64
    annual, summary = module.lifecycle(config)
    # Show the baseline and the smart-emission / smart-cost cases
    picks = summary[summary["Strategy"].isin(["Furnace + AC", "Hybrid Smart Emission", "Hybrid Smart Cost", "Heat Pump Only"])]
    columns = ["Case_ID", "Installed_Cost_USD", "Total_15yr_Total_Energy_Cost_USD",
               "Total_15yr_Total_Emissions_lbs", "15yr_Cost_Savings_vs_Baseline_USD",
               "15yr_Emission_Reduction_vs_Baseline_lbs"]
    print(picks[columns].to_string(index=False))
    # Year 1 and 15 for HYB1 AFUE-95 smart emission
    one = annual[annual["Case_ID"] == "HYB1 | AFUE-95 | Smart Emission"]
    print(one[["Year", "Electricity_Price_USD_kWh", "Gas_Price_USD_therm", "Electricity_Gas_Price_Ratio",
               "Grid_MOER_Multiplier", "Annual_Electricity_kWh", "Annual_Gas_kBtu",
               "Annual_Total_Energy_Cost_USD", "Annual_Total_Emissions_lbs", "Lookup_Method"]].to_string(index=False))


main()
