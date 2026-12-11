# Created by Meng Kong on 8/19/2026 to batch update simulation-data workbooks


from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


# =============================================================================
# User settings
# =============================================================================
SCRIPT_FOLDER = Path(__file__).resolve().parent
ENERGY_SIMULATION_FOLDER = SCRIPT_FOLDER / "Energy Simulation"

# Only 2400 sqft:
# BUILDING_SIZES = ["2400sqft"]
#
# Only 3000 sqft:
BUILDING_SIZES = ["3000sqft"]
#
# Both:
# BUILDING_SIZES = ["2400sqft", "3000sqft"]


PLOT_DATA_SHEET = "Plot Data"

# BEopt hourly files are expected to contain 8760 rows.
EXPECTED_HOURS = 8760

# False = preserve originals and save copies in:
#         <building size>/Updated Simulation Data/
# True = overwrite the original RD.xlsx files.
OVERWRITE_ORIGINALS = False

# BEopt raw CSV:
#   Row 1 = variable names
#   Row 2 = units
#   Row 3 onward = hourly data
RAW_CSV_HEADER_ROW = 0
RAW_CSV_UNIT_ROW = 1
RAW_CSV_DATA_START_ROW = 2

# Number of top rows in the Excel workbook to search for Plot Data headers.
HEADER_SEARCH_ROWS = 20


# =============================================================================
# Column mapping
# =============================================================================
#
# key   = exact target header in the Simulation Data Excel "Plot Data" sheet
# value = exact source header in the raw BEopt CSV
# existing Excel formula should remain unchanged.

COLUMN_MAPPING = {
    "My Design - Delivered Energy: Heating Delivered (main) (Btu)":
        "My Design - Delivered Energy|Heating Delivered (main)",

    "My Design - Delivered Energy: Cooling Delivered (sensible) (Btu)":
        "My Design - Delivered Energy|Cooling Delivered (sensible)",

    "My Design - Delivered Energy: Cooling Delivered (latent) (Btu)":
        "My Design - Delivered Energy|Cooling Delivered (latent)",

    "My Design - Site Energy: Heating (G) (Btu)":
        "My Design - Site Energy|Heating (G)",

    "My Design - Site Energy: Cooling (E) (kWh)":
        "My Design - Site Energy|Cooling (E)",

    "My Design - Source Energy: Cooling (E) (Btu)":
        "My Design - Source Energy|Cooling (E)",

    "My Design - Source Energy: Heating (G) (Btu)":
        "My Design - Source Energy|Heating (G)",
}

TOTAL_COOLING_HEADER = (
    "My Design - Delivered Energy: Cooling Delivered (total) (Btu)"
)


# =============================================================================
# Helper functions
# =============================================================================

def normalize_header(value: Any) -> str:
    """
    Normalize a header for reliable comparison.

    Currently this strips leading/trailing whitespace only.
    """
    if value is None:
        return ""
    return str(value).strip()


def parse_csv_value(value: str) -> Any:
    """Convert CSV text to int/float when possible; blank becomes None."""
    value = value.strip()

    if value == "":
        return None

    try:
        number = float(value)
        if number.is_integer():
            return int(number)
        return number
    except ValueError:
        return value


def read_raw_csv(
    csv_path: Path,
) -> tuple[list[str], list[list[Any]]]:
    """
    Read one BEopt raw CSV.

    Returns:
        headers:
            Variable names from Row 1.

        data_rows:
            8760 hourly rows beginning from Row 3.
    """
    with csv_path.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))

    if len(rows) < RAW_CSV_DATA_START_ROW:
        raise ValueError(
            f"{csv_path.name}: raw CSV does not contain the expected "
            f"header/unit rows."
        )

    headers = [normalize_header(x) for x in rows[RAW_CSV_HEADER_ROW]]

    data_rows = rows[RAW_CSV_DATA_START_ROW:]

    # Remove completely blank rows.
    data_rows = [
        row for row in data_rows
        if any(cell.strip() for cell in row)
    ]

    if len(data_rows) != EXPECTED_HOURS:
        raise ValueError(
            f"{csv_path.name}: expected {EXPECTED_HOURS} hourly rows, "
            f"but found {len(data_rows)}."
        )

    parsed_rows = [
        [parse_csv_value(cell) for cell in row]
        for row in data_rows
    ]

    return headers, parsed_rows


def find_raw_header_index(
    raw_headers: list[str],
    raw_header_text: str,
) -> int:
    """
    Find the column index of a required variable in the raw BEopt CSV.

    Returns a zero-based Python index.

    Raises an error if:
        - the header is missing, or
        - the same exact header appears more than once.
    """
    target = normalize_header(raw_header_text)

    matches = [
        i
        for i, header in enumerate(raw_headers)
        if normalize_header(header) == target
    ]

    if not matches:
        raise KeyError(
            f'Could not find raw CSV header "{raw_header_text}".'
        )

    if len(matches) > 1:
        raise ValueError(
            f'Raw CSV header "{raw_header_text}" appears '
            f"{len(matches)} times; expected exactly once."
        )

    return matches[0]


def find_excel_header(
    ws,
    header_text: str,
) -> tuple[int, int]:
    """
    Find a target header in the Excel "Plot Data" sheet.

    Searches only the first HEADER_SEARCH_ROWS rows.

    Returns:
        (row_number, column_number)
    """
    target = normalize_header(header_text)

    for row in ws.iter_rows(
        min_row=1,
        max_row=min(HEADER_SEARCH_ROWS, ws.max_row),
        min_col=1,
        max_col=ws.max_column,
    ):
        for cell in row:
            if (
                isinstance(cell.value, str)
                and normalize_header(cell.value) == target
            ):
                return cell.row, cell.column

    raise KeyError(
        f'Could not find Excel header "{header_text}" '
        f'in sheet "{ws.title}".'
    )


def raw_column_values_by_header(
    raw_headers: list[str],
    raw_rows: list[list[Any]],
    raw_header_text: str,
) -> list[Any]:
    """
    Extract one required raw CSV variable by HEADER NAME,
    not by fixed Excel-style column letter.
    """
    col_idx = find_raw_header_index(
        raw_headers,
        raw_header_text,
    )

    values = []

    for hour, row in enumerate(raw_rows, start=1):
        if col_idx >= len(row):
            raise IndexError(
                f"Raw CSV row {hour} does not contain the column for "
                f'"{raw_header_text}".'
            )

        values.append(row[col_idx])

    return values


def simulation_base_name(simulation_path: Path) -> str:
    """
    Example:

        Bend, OR -2400sqft_IECC2006 RD.xlsx

    becomes:

        Bend, OR -2400sqft_IECC2006
    """
    stem = simulation_path.stem.strip()

    if stem.lower().endswith(" rd"):
        stem = stem[:-3].rstrip()

    return stem


def find_matching_raw_file(
    simulation_path: Path,
    raw_data_folder: Path,
) -> Path:
    """
    Match one Simulation Data workbook to its raw BEopt CSV
    using the filename.
    """
    base = simulation_base_name(simulation_path)

    candidates = [
        raw_data_folder / f"{base}.csv",
        raw_data_folder / f"{base}.CSV",
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    raise FileNotFoundError(
        f"No matching raw CSV found for:\n"
        f"  {simulation_path.name}\n"
        f"Expected:\n"
        f"  {raw_data_folder / (base + '.csv')}"
    )


def verify_building_size_in_filename(
    path: Path,
    building_size: str,
) -> None:
    """
    Prevent accidental cross-matching between 2400sqft and 3000sqft.
    """
    if building_size.lower() not in path.stem.lower():
        raise ValueError(
            f"{path.name}: filename does not contain expected "
            f'building size "{building_size}".'
        )


def verify_required_raw_headers(
    raw_headers: list[str],
) -> None:
    """
    Verify that all seven required BEopt raw variables exist
    before modifying the Excel workbook.
    """
    for raw_header in COLUMN_MAPPING.values():
        find_raw_header_index(raw_headers, raw_header)


def verify_total_cooling_formulas(ws) -> None:
    """
    Verify that Total Cooling still contains formulas.

    The script does NOT overwrite this column.
    """
    header_row, col = find_excel_header(
        ws,
        TOTAL_COOLING_HEADER,
    )

    first_data_row = header_row + 1
    formula_count = 0

    for row in range(
        first_data_row,
        first_data_row + EXPECTED_HOURS,
    ):
        value = ws.cell(row=row, column=col).value

        if isinstance(value, str) and value.startswith("="):
            formula_count += 1

    if formula_count != EXPECTED_HOURS:
        print(
            f"  WARNING: Total Cooling contains formulas in "
            f"{formula_count}/{EXPECTED_HOURS} hourly rows."
        )


# =============================================================================
# Update the workbook
# =============================================================================

def update_simulation_file(
    simulation_path: Path,
    raw_csv_path: Path,
    output_folder: Path,
) -> Path:

    print(f"\nProcessing: {simulation_path.name}")
    print(f"  Raw data: {raw_csv_path.name}")

    # Read raw CSV.
    raw_headers, raw_rows = read_raw_csv(raw_csv_path)

    # Confirm all seven required variables exist BEFORE changing Excel.
    verify_required_raw_headers(raw_headers)

    # data_only=False preserves Excel formulas.
    wb = load_workbook(
        simulation_path,
        data_only=False,
    )

    if PLOT_DATA_SHEET not in wb.sheetnames:
        raise KeyError(
            f'{simulation_path.name}: sheet '
            f'"{PLOT_DATA_SHEET}" not found.'
        )

    ws = wb[PLOT_DATA_SHEET]

    # Find target Excel columns by header name.
    target_locations: dict[str, tuple[int, int]] = {}

    for target_header in COLUMN_MAPPING:
        target_locations[target_header] = find_excel_header(
            ws,
            target_header,
        )

    # All mapped target headers should be on the same Excel header row.
    header_rows = {
        row
        for row, _ in target_locations.values()
    }

    if len(header_rows) != 1:
        raise ValueError(
            f"{simulation_path.name}: mapped Plot Data headers are "
            f"not on the same row: {sorted(header_rows)}"
        )

    header_row = header_rows.pop()
    first_data_row = header_row + 1

    # Update each requested variable.
    for target_header, raw_header in COLUMN_MAPPING.items():

        _, target_col = target_locations[target_header]

        values = raw_column_values_by_header(
            raw_headers=raw_headers,
            raw_rows=raw_rows,
            raw_header_text=raw_header,
        )

        for offset, value in enumerate(values):
            ws.cell(
                row=first_data_row + offset,
                column=target_col,
                value=value,
            )

        raw_index = find_raw_header_index(
            raw_headers,
            raw_header,
        )

        # Convert zero-based Python index to human-readable 1-based column.
        raw_column_number = raw_index + 1

        print(
            f'  Updated "{target_header}"\n'
            f'      <- raw header "{raw_header}" '
            f'(raw CSV column #{raw_column_number})'
        )

    # Keep Total Cooling formulas untouched.
    verify_total_cooling_formulas(ws)

    # Request full Excel recalculation when opened.
    try:
        wb.calculation.calcMode = "auto"
        wb.calculation.fullCalcOnLoad = True
        wb.calculation.forceFullCalc = True
    except AttributeError:
        pass

    # Save.
    if OVERWRITE_ORIGINALS:
        output_path = simulation_path
    else:
        output_folder.mkdir(
            parents=True,
            exist_ok=True,
        )
        output_path = output_folder / simulation_path.name

    wb.save(output_path)

    print(f"  Saved: {output_path}")

    return output_path


# =============================================================================
# Process one building size
# =============================================================================

def process_building_size(
    building_size: str,
) -> tuple[int, list[tuple[str, str]]]:

    base_folder = ENERGY_SIMULATION_FOLDER / building_size
    raw_data_folder = base_folder / "Raw Data"
    simulation_data_folder = base_folder
    output_folder = (
        base_folder / "Updated Simulation Data"
    )

    print("\n" + "=" * 78)
    print(f"BUILDING SIZE: {building_size}")
    print("=" * 78)
    print(f"Base folder:       {base_folder}")
    print(f"Raw data folder:   {raw_data_folder}")
    print(f"Simulation folder: {simulation_data_folder}")
    print(f"Output folder:     {output_folder}")

    if not base_folder.exists():
        raise FileNotFoundError(
            f"Building-size folder does not exist: "
            f"{base_folder}"
        )

    if not raw_data_folder.exists():
        raise FileNotFoundError(
            f"Raw Data folder does not exist: "
            f"{raw_data_folder}"
        )

    # Only process RD.xlsx files directly in the building-size folder.
    simulation_files = sorted(
        p
        for p in simulation_data_folder.glob("*.xlsx")
        if p.stem.lower().endswith(" rd")
    )

    if not simulation_files:
        raise FileNotFoundError(
            f'No "* RD.xlsx" files found in '
            f"{simulation_data_folder}"
        )

    print(
        f"Found {len(simulation_files)} "
        f"Simulation Data files."
    )

    success_count = 0
    failures: list[tuple[str, str]] = []

    for simulation_path in simulation_files:

        try:
            verify_building_size_in_filename(
                simulation_path,
                building_size,
            )

            raw_csv_path = find_matching_raw_file(
                simulation_path,
                raw_data_folder,
            )

            verify_building_size_in_filename(
                raw_csv_path,
                building_size,
            )

            update_simulation_file(
                simulation_path=simulation_path,
                raw_csv_path=raw_csv_path,
                output_folder=output_folder,
            )

            success_count += 1

        except Exception as exc:
            failures.append(
                (simulation_path.name, str(exc))
            )

            print(f"  ERROR: {exc}")

    print(
        f"\n{building_size}: "
        f"{success_count} successful, "
        f"{len(failures)} failed."
    )

    return success_count, failures


# =============================================================================
# Main
# =============================================================================

def main() -> None:

    valid_sizes = {
        "2400sqft",
        "3000sqft",
    }

    invalid_sizes = [
        size
        for size in BUILDING_SIZES
        if size not in valid_sizes
    ]

    if invalid_sizes:
        raise ValueError(
            f"Unsupported BUILDING_SIZES: "
            f"{invalid_sizes}. "
            f"Use only: {sorted(valid_sizes)}"
        )

    print(f"Script folder: {SCRIPT_FOLDER}")
    print(
        f"Energy Simulation folder: "
        f"{ENERGY_SIMULATION_FOLDER}"
    )

    total_success = 0
    all_failures: list[
        tuple[str, str, str]
    ] = []

    for building_size in BUILDING_SIZES:

        try:
            success_count, failures = (
                process_building_size(
                    building_size
                )
            )

            total_success += success_count

            for filename, error in failures:
                all_failures.append(
                    (
                        building_size,
                        filename,
                        error,
                    )
                )

        except Exception as exc:
            all_failures.append(
                (
                    building_size,
                    "[folder-level error]",
                    str(exc),
                )
            )

            print(
                f"\nERROR for {building_size}: "
                f"{exc}"
            )

    print("\n" + "=" * 78)
    print(
        "ALL REQUESTED BUILDING SIZES COMPLETE"
    )
    print("=" * 78)
    print(
        f"Successful workbooks: "
        f"{total_success}"
    )
    print(
        f"Failures:             "
        f"{len(all_failures)}"
    )

    if all_failures:
        print("\nFailures:")

        for (
            building_size,
            filename,
            error,
        ) in all_failures:

            print(
                f"  - {building_size} | "
                f"{filename}: {error}"
            )


if __name__ == "__main__":
    main()
