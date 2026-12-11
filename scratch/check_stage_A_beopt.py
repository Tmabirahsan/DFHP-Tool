# Read-only checks of the Chicago 1980 BEopt workbook / raw CSV (Project 23433, script 0 scope).
# This script only READS files from the SharePoint folder; it writes nothing there.

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

# Root of the handed-over project (read-only)
R = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
ES = R / "Energy Simulation"
RD_1800 = ES / "1800sqft" / "Chicago,IL-1800sqft_1980 RD.xlsx"
RAW_2400 = ES / "2400sqft" / "Raw Data" / "Chicago,IL-2400sqft_1980.csv"
UPD_2400 = ES / "2400sqft" / "Updated Simulation Data" / "Chicago,IL-2400sqft_1980 RD.xlsx"
RD_2400 = ES / "2400sqft" / "Chicago,IL-2400sqft_1980 RD.xlsx"
RHWB_FILE = R / "Weather_Cleaned" / "all_locations_DB_DP_RH_WB.csv"


def read_plot_data(path):
    """Read the 'Plot Data' sheet of an RD.xlsx (cached values) into a list of rows."""
    wb = load_workbook(path, read_only=True, data_only=True)
    print("  sheets:", wb.sheetnames)
    ws = wb["Plot Data"]
    rows = []
    for row in ws.iter_rows(values_only=True):
        rows.append(row)
    wb.close()
    return rows


def find_header_row(rows):
    """Return the index of the first row that contains a 'Heating Delivered' header."""
    for i in range(min(20, len(rows))):
        for cell in rows[i]:
            if isinstance(cell, str) and "Heating Delivered" in cell:
                return i
    return None


def summarize_workbook(path):
    """Print header names, data-row count and min/max of key columns for one RD.xlsx."""
    print("")
    print("== " + path.name + " (" + path.parent.name + ") ==")
    rows = read_plot_data(path)
    header_index = find_header_row(rows)
    print("  header row (1-based):", header_index + 1)
    headers = rows[header_index]
    # Count data rows that have at least one non-empty value
    data_rows = []
    for row in rows[header_index + 1:]:
        has_value = False
        for cell in row:
            if cell is not None and cell != "":
                has_value = True
                break
        if has_value:
            data_rows.append(row)
    print("  data rows:", len(data_rows))
    df = pd.DataFrame(data_rows, columns=[str(h) for h in headers])
    for col in df.columns:
        print("   col:", col)
    return df


# Step 1: 1800 sqft workbook for our case
df1800 = summarize_workbook(RD_1800)

# Step 2: key column stats
section_cols = []
for col in df1800.columns:
    lower = col.lower()
    if "heating" in lower or "oat" in lower or "outdoor" in lower or "drybulb" in lower or "temp" in lower or "hour" in lower or "date" in lower:
        section_cols.append(col)
print("")
print("== 1800 key column stats ==")
for col in section_cols:
    values = pd.to_numeric(df1800[col], errors="coerce")
    print(f"  {col[:70]:70s} n={values.notna().sum():5d} min={values.min()} max={values.max()} sum={values.sum():.4g}")

# Step 3: look for an outdoor temperature column to test time alignment with 2022 ISD-Lite
oat_col = None
for col in df1800.columns:
    lower = col.lower()
    if "outdoor" in lower or "oat" in lower or "drybulb" in lower or "dry bulb" in lower:
        oat_col = col
        break
print("")
print("outdoor temp column in 1800 workbook:", oat_col)
weather = pd.read_csv(RHWB_FILE)
chicago_f = weather["Chicago_drybulb_f"].to_numpy(dtype=float)
if oat_col is not None:
    beopt_oat = pd.to_numeric(df1800[oat_col], errors="coerce").to_numpy(dtype=float)[:8760]
    print("BEopt OAT min/max/mean:", np.nanmin(beopt_oat), np.nanmax(beopt_oat), np.nanmean(beopt_oat))
    print("2022 ISD DB F min/max/mean:", chicago_f.min(), chicago_f.max(), chicago_f.mean())
    # Correlation of BEopt OAT with ISD shifted by lag hours
    for lag in range(-8, 9):
        shifted = np.roll(chicago_f, -lag)
        corr = np.corrcoef(beopt_oat, shifted)[0, 1]
        mae = np.nanmean(np.abs(beopt_oat - shifted))
        print(f"  lag {lag:+d} h: corr={corr:.4f}  MAE={mae:.2f} F")

# Step 4: 2400 sqft raw CSV - row count and whether it has an outdoor column
print("")
print("== 2400 raw CSV ==")
raw = pd.read_csv(RAW_2400, header=0, skiprows=[1], low_memory=False)
print("  data rows:", len(raw), " columns:", raw.shape[1])
units = pd.read_csv(RAW_2400, header=0, nrows=1)
for col in raw.columns:
    lower = col.lower()
    if "outdoor" in lower or "drybulb" in lower or "dry bulb" in lower or "weather" in lower or "site|" in lower:
        print("   outdoor-like col:", col, "| unit:", units[col].iloc[0])
heat_col = "My Design - Delivered Energy|Heating Delivered (main)"
print("   unit of", heat_col, ":", units[heat_col].iloc[0])
print("   unit of Site Energy|Heating (G):", units["My Design - Site Energy|Heating (G)"].iloc[0])
print("   unit of Site Energy|Cooling (E):", units["My Design - Site Energy|Cooling (E)"].iloc[0])
