"""Print every non-empty sheet row of the Data Schema crosswalk workbook (read-only)."""
from pathlib import Path
import openpyxl

# Path to the crosswalk workbook
BOOK = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433\Data Schema\Phase2_Wireframe_Crosswalk_Draft_mk.xlsx")

# Open read-only and print each sheet
wb = openpyxl.load_workbook(BOOK, read_only=True, data_only=True)
for ws in wb.worksheets:
    print("##### SHEET:", ws.title)
    for row in ws.iter_rows(values_only=True):
        cells = []
        for value in row:
            if value is not None:
                cells.append(str(value).replace("\n", " ")[:120])
        if cells:
            print(" | ".join(cells))
