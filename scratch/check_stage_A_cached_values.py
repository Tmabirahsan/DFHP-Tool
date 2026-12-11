# Check whether formula columns keep cached values after script 0 (openpyxl) saves a workbook.
from pathlib import Path
from openpyxl import load_workbook

R = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
paths = [R / "Energy Simulation" / "2400sqft" / "Updated Simulation Data" / "Chicago,IL-2400sqft_1980 RD.xlsx",
         R / "Energy Simulation" / "2400sqft" / "Chicago,IL-2400sqft_1980 RD.xlsx"]


def first_rows(path, data_only):
    """Return header row and rows 2-3 of Plot Data."""
    wb = load_workbook(path, read_only=True, data_only=data_only)
    ws = wb["Plot Data"]
    rows = []
    for row in ws.iter_rows(min_row=1, max_row=3, values_only=True):
        rows.append(row)
    wb.close()
    return rows


for p in paths:
    print(p.parent.name)
    cached = first_rows(p, True)
    formulas = first_rows(p, False)
    print("  headers 9..18:", cached[0][9:18])
    print("  cached   row2:", cached[1][9:18])
    print("  formulas row2:", formulas[1][9:18])
