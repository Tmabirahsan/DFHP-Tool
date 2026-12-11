"""Read-only peek at the headers and Chicago rows of Stage B files (scripts 3-5)."""
import sys
from pathlib import Path

import pandas as pd

# Never write __pycache__ anywhere
sys.dont_write_bytecode = True

R = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")


def show_header_and_rows(path, filter_col, filter_text, max_rows=5):
    """Print the columns of a CSV and the rows whose filter_col contains filter_text."""
    print("=" * 100)
    print(path.name, "|", path.parent.name)
    table = pd.read_csv(path, encoding="latin1")
    print("shape:", table.shape)
    print("columns:", list(table.columns))
    if filter_col is not None:
        mask = table[filter_col].astype(str).str.contains(filter_text, case=False, regex=False)
        subset = table[mask]
        with pd.option_context("display.max_columns", None, "display.width", 250):
            print(subset.head(max_rows).T.to_string())


# Site configuration files
show_header_and_rows(R / "site_configurations_ph2_original.csv", "site_name", "Chicago")
show_header_and_rows(R / "site_configurations_ph2.csv", "site_name", "Chicago_IL_2022_1980_1800")
show_header_and_rows(R / "site_configurations_ph2_sizing_log.csv", "site_name", "Chicago_IL_2022_1980_1800")

# Script 4 QA summary
show_header_and_rows(R / "Updated_Input_Files" / "1800sqft" / "update_input_files_summary.csv", "Input File", "Chicago_IL_2022_1980")

# Site_Input template and updated hourly file headers
for p in [R / "Site_Input" / "Chicago_IL_2022_1980.csv",
          R / "Updated_Input_Files" / "Chicago_IL_2022_1980.csv",
          R / "Updated_Input_Files" / "1800sqft" / "Chicago_IL_2022_1980_1800sqft.csv"]:
    print("=" * 100)
    print(p)
    t = pd.read_csv(p)
    print(t.shape)
    print(t.head(3).to_string())

# Weather file columns for Chicago
w = pd.read_csv(R / "Weather_Cleaned" / "all_locations_DB_DP_RH_WB.csv", nrows=3)
chicago_cols = []
for c in w.columns:
    if "Chicago" in c or c.lower() in ("time", "datetime", "hour", "date"):
        chicago_cols.append(c)
print("weather first cols:", list(w.columns)[:6])
print("weather chicago cols:", chicago_cols)
