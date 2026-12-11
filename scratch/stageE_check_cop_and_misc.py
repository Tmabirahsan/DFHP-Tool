# Read-only checks: low-COP hours in the Chicago Script 6 hourly file, and
# the blank rows in the Tool validation annual CSV. Prints results only.

from pathlib import Path
import pandas as pd

# Source folder (read-only). The \\?\ prefix lets Windows open paths longer than 260 characters.
R = Path(r"\\?\C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
SITE = "Chicago_IL_2022_1980_1800sqft"

# Heating COP and HP-compressor heating electricity columns (same as Script 9 HP_SPECS)
HEATING_COLS = {
    "CS HP": ("HP_CS_COP_Adj", "HP_CS_HP_Heating_Elec_kWh"),
    "HS HP": ("HP_HS_COP_Adj", "HP_HS_HP_Heating_Elec_kWh"),
    "ccASHP": ("ccASHP_COP", "ccASHP_HP_Heating_Elec_kWh"),
    "COP King": ("COPKing_Heating_COP", "COPKing_HP_Heating_Elec_kWh"),
    "Mild Master": ("MildMaster_Heating_COP", "MildMaster_HP_Heating_Elec_kWh"),
}


def check_low_cop_hours():
    """Count heating hours where derated HP COP < 1 and their share of HP heating electricity."""
    path = R / "Batch_Results_Phase 2" / SITE / (SITE + "_Hourly_Results.csv")
    wanted = ["OAT_F", "SH_MBH"]
    for hp_type in HEATING_COLS:
        cop_col, elec_col = HEATING_COLS[hp_type]
        wanted.append(cop_col)
        wanted.append(elec_col)
    hourly = pd.read_csv(path, usecols=wanted)
    print("HP | heating hrs | hrs COP<1 | OAT range of COP<1 | kWh in COP<1 hrs | total HP kWh")
    for hp_type in HEATING_COLS:
        cop_col, elec_col = HEATING_COLS[hp_type]
        # Hours where the HP compressor actually ran for heating
        running = (hourly["SH_MBH"] > 0) & (hourly[elec_col] > 1e-8) & (hourly[cop_col] > 0)
        run_rows = hourly[running]
        # Hours among those with COP below 1
        low = run_rows[run_rows[cop_col] < 1.0]
        if len(low) > 0:
            oat_text = f"{low['OAT_F'].min():.0f}-{low['OAT_F'].max():.0f} F"
        else:
            oat_text = "-"
        low_kwh = low[elec_col].sum()
        total_kwh = run_rows[elec_col].sum()
        print(f"{hp_type} | {len(run_rows)} | {len(low)} | {oat_text} | {low_kwh:.0f} | {total_kwh:.0f}")
    # Also show the load at those mild hours to see if it is a part-load effect
    mild = hourly[(hourly["OAT_F"] >= 55) & (hourly["SH_MBH"] > 0)]
    print("Heating load MBH at OAT>=55F: min", mild["SH_MBH"].min(), " max", mild["SH_MBH"].max())


def check_validation_blank_rows():
    """Show rows of annual_results_all_strategies.csv with a blank Case_ID or Location."""
    path = R / "Tool validation" / "annual_results_all_strategies.csv"
    annual = pd.read_csv(path)
    blank = annual[annual["Location"].isna()]
    print("Blank-location rows:", len(blank))
    print(blank.to_string())


def check_venv():
    """Print the .venv config and matplotlib version folder, if any."""
    cfg = R / ".venv" / "pyvenv.cfg"
    print(cfg.read_text())
    site_packages = R / ".venv" / "Lib" / "site-packages"
    for item in site_packages.iterdir():
        name = item.name.lower()
        if name.startswith("matplotlib-") or name.startswith("pandas-") or name.startswith("numpy-"):
            print(item.name)


def main():
    """Run the misc checks."""
    check_low_cop_hours()
    print()
    check_validation_blank_rows()
    print()
    check_venv()


main()
