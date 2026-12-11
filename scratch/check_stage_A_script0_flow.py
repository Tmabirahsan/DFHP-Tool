# Read-only check: does script 0's output actually reach the RD.xlsx that script 3 reads?
# Compares Chicago 1980 (2400 and 3000 sqft) raw CSV vs "Updated Simulation Data" vs top-level RD.xlsx.
# Also compares the BEopt outdoor dry-bulb between building sizes.

from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

# Root of the handed-over project (read-only)
R = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
ES = R / "Energy Simulation"
HEAT_XL = "My Design - Delivered Energy: Heating Delivered (main) (Btu)"
OAT_XL = "My Design - Weather: Outdoor Drybulb (F)"
HEAT_RAW = "My Design - Delivered Energy|Heating Delivered (main)"
OAT_RAW = "My Design - Weather|Outdoor Drybulb"


def read_plot_column(path, header):
    """Read one column (cached values) from the 'Plot Data' sheet, header in row 1."""
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb["Plot Data"]
    values = []
    col_index = None
    row_number = 0
    for row in ws.iter_rows(values_only=True):
        row_number = row_number + 1
        if row_number == 1:
            col_index = list(row).index(header)
            continue
        if row_number > 8761:
            break
        values.append(row[col_index])
    wb.close()
    return np.array(pd.to_numeric(pd.Series(values), errors="coerce"), dtype=float)


def read_raw_column(path, header):
    """Read one column from a BEopt raw CSV (row 1 names, row 2 units)."""
    df = pd.read_csv(path, header=0, skiprows=[1], usecols=[header])
    return df[header].to_numpy(dtype=float)


def compare(label, a, b):
    """Print max abs difference and annual sums for two hourly arrays."""
    diff = np.nanmax(np.abs(a - b))
    print(f"  {label:45s} max|diff|={diff:12.4f}  sumA={np.nansum(a):.6g} sumB={np.nansum(b):.6g}")


# Step 1: loop over the sizes that script 0 supports
for size in ["2400sqft", "3000sqft"]:
    print("")
    print("== Chicago 1980 " + size + " ==")
    raw_path = ES / size / "Raw Data" / f"Chicago,IL-{size}_1980.csv"
    upd_path = ES / size / "Updated Simulation Data" / f"Chicago,IL-{size}_1980 RD.xlsx"
    top_path = ES / size / f"Chicago,IL-{size}_1980 RD.xlsx"
    raw_heat = read_raw_column(raw_path, HEAT_RAW)
    raw_oat = read_raw_column(raw_path, OAT_RAW)
    top_heat = read_plot_column(top_path, HEAT_XL)
    top_oat = read_plot_column(top_path, OAT_XL)
    compare("raw CSV heat vs top-level RD.xlsx heat", raw_heat, top_heat)
    compare("raw CSV OAT vs top-level RD.xlsx OAT", raw_oat, top_oat)
    if upd_path.exists():
        upd_heat = read_plot_column(upd_path, HEAT_XL)
        compare("raw CSV heat vs Updated RD.xlsx heat", raw_heat, upd_heat)
    else:
        print("  no Updated Simulation Data workbook")

# Step 2: compare BEopt OAT across sizes (same weather file expected)
print("")
print("== BEopt OAT, 1800 vs 2400 raw ==")
oat_1800 = read_plot_column(ES / "1800sqft" / "Chicago,IL-1800sqft_1980 RD.xlsx", OAT_XL)
oat_2400 = read_raw_column(ES / "2400sqft" / "Raw Data" / "Chicago,IL-2400sqft_1980.csv", OAT_RAW)
compare("1800 RD.xlsx OAT vs 2400 raw OAT", oat_1800, oat_2400)
print("  1800 OAT first 6 h:", oat_1800[:6])
