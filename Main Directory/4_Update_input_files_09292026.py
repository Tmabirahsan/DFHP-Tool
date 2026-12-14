# Created by Meng Kong on 06/17/2026 to update location input CSV files using cleaned weather data
# and the combined-load polynomial fit.
# Updated to match both location and building vintage/year when selecting polynomial coefficients.
# 1. Replaces "OAT, F" with the matching dry-bulb column from all_locations_DB_DP_RH_WB.csv.
# 2. Adds/updates "OATwb, F" and "RH" from the same weather file.
# 3. Recalculates "Load, MBH" using the combined-load vs OAT 3rd-order polynomial function.
# 4. Updates "SH, MBH" so SH = Load when OAT < 60 F, otherwise 0.
# 5. Renames "SC, MBH" to "Sensible SC, MBH" and updates it so Sensible SC = Load when OAT > 60 F,
#    otherwise 0.
# 6. Removes duplicated columns such as "SH, MBH.1" and "SC, MBH.1".
# 7. Saves updated copies to Updated_Input_Files without overwriting the original Site_Input files.
#
# Modified by Meng Kong on 6/24/2026 to recalculate the "Load, MBH" using the piecewise fallback 
# method when the r2 of the original single 3-order polynomial regression < 0.7.
#
# These files have to be created before running this script:
# - Weather_Cleaned/all_locations_DB_DP_RH_WB.csv
# - Energy Simulation/Load_Fit_Results/all_files_fit_summary.csv
# 
# Modified by Meng Kong on 7/16/2026 to generate SH using the current method and generate SC instead 
# of the Sensible SC by: OAT>60F, SC, MBH = Load, MBH, otherwise = 0.

# Modified by Meng Kong on 9/21/2026 to support multiple building sizes.
# 1. Site_Input contains only the original 1800-sqft location input files; these are used as templates.
# 2. Create updated input files for 1800, 2400, and 3000 sqft.
# 3. Read the combined multi-size fitting summary from Script 3.
# 4. Match the selected load fit using location + vintage + building size.
# 5. Save each building size to its own subfolder under Updated_Input_Files.
# 6. Add Building Size (sqft) to each generated hourly input file and QA summary.
#
# Modified by Meng Kong on 9/29/2026 to match the updated Script 3 two-piece load fitting method.


from __future__ import annotations
import re
from pathlib import Path
import numpy as np
import pandas as pd

# -----------------------------
# User settings
# -----------------------------
INPUT_FOLDER = Path("Site_Input")
OUTPUT_ROOT = Path("Updated_Input_Files")

# Site_Input contains only the original 1800-sqft input files.
# Those files are used as templates to create updated input files for all building sizes.
BUILDING_SIZES_SQFT = [1800, 2400, 3000]

WEATHER_FILE = Path("Weather_Cleaned") / "all_locations_DB_DP_RH_WB.csv"
FIT_SUMMARY_FILE = (
    Path("Energy Simulation")
    / "Load_Fit_Results_All_Sizes"
    / "all_files_fit_summary.csv"
)

INPUT_FILE_PATTERNS = ["*.csv"]

OAT_COL = "OAT, F"
OATWB_COL = "OATwb, F"
RH_COL = "RH"
LOAD_COL = "Load, MBH"
SH_COL = "SH, MBH"
SC_COL = "SC, MBH"
SENSIBLE_SC_COL = "Sensible SC, MBH"  # Kept only to remove older output columns if present.

BALANCE_TEMP_F = 60.0  # <60, heating; >60, cooling

# Building vintage tokens used in the input files and fit-summary filenames.
BUILDING_VINTAGE_TOKENS = ["1980", "2006"]


# -----------------------------
# Helper functions
# -----------------------------
def normalize_match_key(text) -> str:
    """Normalize names so Bend_OR, Bend OR, and Bend, OR are easier to match."""
    text = str(text).strip().lower()
    text = re.sub(r"[^0-9a-z]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_building_vintage(text) -> str | None:
    """
    Extract the building vintage/year from a filename or fit-summary File value.

    Recognizes:
    - 1980
    - 2006
    - IECC2006 as equivalent to 2006
    """
    key = normalize_match_key(text)

    matches = []

    if re.search(r"\b1980\b", key):
        matches.append("1980")

    if re.search(r"\b2006\b", key) or re.search(r"\biecc2006\b", key):
        matches.append("2006")

    matches = list(dict.fromkeys(matches))  # remove duplicates while preserving order

    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(f"Multiple building vintage/year tokens found in '{text}': {matches}")
    return None


def find_input_files(input_folder: Path) -> list[Path]:
    """Find location input CSV files to update.

    Only files containing a recognized building vintage/year token, such as 1980 or 2006,
    are treated as location input files. This skips supporting files such as
    Energy_factor_Bend_OR_2022.csv.
    """
    files: list[Path] = []
    for pattern in INPUT_FILE_PATTERNS:
        files.extend(input_folder.glob(pattern))

    input_files: list[Path] = []
    for f in sorted(files):
        if not f.is_file():
            continue
        if f.name.startswith("~$"):
            continue
        if f.name.lower() == "update_input_files_summary.csv":
            continue
        if extract_building_vintage(f.stem) is None:
            continue

        input_files.append(f)

    return input_files


def get_weather_prefixes(weather_df: pd.DataFrame) -> list[str]:
    """Find location prefixes from columns like Bend_drybulb_f."""
    suffix = "_drybulb_f"
    prefixes = [c[: -len(suffix)] for c in weather_df.columns if str(c).endswith(suffix)]
    if not prefixes:
        raise ValueError("No *_drybulb_f columns found in the weather file.")
    return sorted(prefixes)


def match_weather_prefix(file_path: Path, weather_prefixes: list[str]) -> str:
    """Match an input filename to a weather column prefix."""
    file_key = normalize_match_key(file_path.stem)

    candidates = []
    for prefix in weather_prefixes:
        prefix_key = normalize_match_key(prefix.replace("_", " "))
        if prefix_key and prefix_key in file_key:
            candidates.append((len(prefix_key), prefix))

    if not candidates:
        raise ValueError(
            f"Could not match file '{file_path.name}' to any weather prefix. "
            f"Available prefixes include: {weather_prefixes[:10]}"
        )

    # Prefer the longest match, e.g., Long_Branch before Branch.
    return sorted(candidates, reverse=True)[0][1]

# Remove duplicated column "SC, MBH" and "SH, MBH"
def remove_duplicate_load_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Remove pandas-mangled duplicate columns such as SH, MBH.1 and SC, MBH.1."""
    # pandas will add ".1" ".2" to the duplicate column name, this function is to identify and remove them
    duplicate_pattern = re.compile(r"^(SH, MBH|SC, MBH|Sensible SC, MBH)\.\d+$")
    keep_cols = [c for c in df.columns if not duplicate_pattern.match(str(c))]
    return df.loc[:, keep_cols].copy()


def drop_empty_and_unnamed_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Remove completely empty columns and unnamed columns carried over from spreadsheets."""
    df = df.dropna(axis=1, how="all")
    keep_cols = [c for c in df.columns if not str(c).startswith("Unnamed")]
    return df.loc[:, keep_cols].copy()


def read_fit_summary() -> pd.DataFrame:
    """Read the all_files_fit_summary.csv file."""
    if not FIT_SUMMARY_FILE.exists():
        raise FileNotFoundError(
            f"Fit summary file not found: {FIT_SUMMARY_FILE.resolve()}"
        )
    summary_df = pd.read_csv(FIT_SUMMARY_FILE)
    if "Building Size (sqft)" not in summary_df.columns:
        raise ValueError(
            f"Fit summary must include 'Building Size (sqft)': {FIT_SUMMARY_FILE}"
        )
    summary_df["__source_fit_summary_file"] = str(FIT_SUMMARY_FILE)
    return summary_df

# find the row in fit summary file that match the input file
def row_matches_file(row: pd.Series, input_file: Path, weather_prefix: str, building_size_sqft: int) -> bool:
    """
    Check whether a fit-summary row belongs to this input file/location.
    The match requires all three:
    1. Location match using the weather prefix,
    2. Building vintage/year match, and
    3. Building size match using the Script 3 "Building Size (sqft)" column.
    """
    row_file_value = row.get("File", "")
    row_key = normalize_match_key(row_file_value)
    prefix_key = normalize_match_key(weather_prefix.replace("_", " "))

    if not row_key or not prefix_key:
        return False

    input_vintage = extract_building_vintage(input_file.stem)
    row_vintage = extract_building_vintage(row_file_value)

    if input_vintage is None:
        raise ValueError(
            f"Could not identify building vintage/year in input file '{input_file.name}'. "
            f"Expected one of: {BUILDING_VINTAGE_TOKENS}"
        )
    if row_vintage is None:
        return False

    location_matches = prefix_key in row_key
    vintage_matches = input_vintage == row_vintage

    if "Building Size (sqft)" not in row.index:
        raise ValueError(
            f"Fit summary is missing 'Building Size (sqft)'. Expected the combined multi-size "
            f"fit summary from Script 3: {FIT_SUMMARY_FILE}"
        )

    row_building_size = pd.to_numeric(row.get("Building Size (sqft)"), errors="coerce")
    size_matches = np.isfinite(row_building_size) and int(row_building_size) == int(building_size_sqft)

    return location_matches and vintage_matches and size_matches

# Read the column "Selected for Combined Load Update" and convert it to boolean value
def summary_value_is_true(value) -> bool:
    """Interpret TRUE/FALSE values from CSV."""
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    return text in {"true", "1", "yes", "y"}

# Pull the regression function coefficient from the fitting summary
def extract_polynomial_coefficients_from_row(
    row: pd.Series,
    prefix: str = "Coefficient_power_",
) -> np.ndarray | None:
    """
    Extract polynomial coefficients from one fit-summary row.
    For single polynomial:
        prefix = "Coefficient_power_"
    For piecewise fallback:
        prefix = "Heating_Branch_Coefficient_power_"
        prefix = "Sensible_Cooling_Branch_Coefficient_power_"
    """
    # created a list to store coefficient
    power_coeffs = []

    # row.index = column name
    for col in row.index:
        col_text = str(col)
        # check whether this column is the right column
        if not col_text.startswith(prefix):
            continue

        # pull the order number of the fitting
        match = re.search(rf"^{re.escape(prefix)}(-?\d+)$", col_text)
        if not match:
            continue
        power = int(match.group(1))
        value = pd.to_numeric(row[col], errors="coerce")

        if np.isfinite(value):
            power_coeffs.append((power, float(value)))

    
    if not power_coeffs:
        return None

    # sort the coefficient based on the descending order
    power_coeffs = sorted(power_coeffs, key=lambda x: x[0], reverse=True)

    # check whether the polynomial coefficient list is complete
    powers = [p for p, _ in power_coeffs]
    expected_powers = list(range(max(powers), -1, -1))
    if powers != expected_powers:
        raise ValueError(
            f"Polynomial coefficients are incomplete for prefix '{prefix}'. "
            f"Found powers {powers}, expected {expected_powers}."
        )

    return np.array([c for _, c in power_coeffs], dtype=float)

# find the matched combined-load fitting row for the selected location
def matched_combined_load_rows(
    input_file: Path,
    weather_prefix: str,
    building_size_sqft: int,
    fit_summary_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Find combined-load fit-summary rows matching this input file/location/vintage/building size.
    If the fit summary has 'Selected for Combined Load Update', use only the selected row.
    """
    if fit_summary_df is None or fit_summary_df.empty:
        return pd.DataFrame()
    if "Fit" not in fit_summary_df.columns or "File" not in fit_summary_df.columns:
        return pd.DataFrame()

    # Find the rows that are used for combined load fitting and prediction
    fit_mask = fit_summary_df["Fit"].astype(str).str.contains("combined load", case=False, na=False)
    candidate_rows = fit_summary_df[fit_mask].copy()
    if candidate_rows.empty:
        return pd.DataFrame()

    # keep the rows that match the input file location and vintage year
    match_mask = candidate_rows.apply(
        lambda row: row_matches_file(
            row, input_file, weather_prefix, building_size_sqft
        ),
        axis=1,
    )
    matched = candidate_rows[match_mask].copy()
    if matched.empty:
        return pd.DataFrame()

    # Script 3 explicitly marks the one row that must be used to update the combined load.
    # If the selection column exists, require at least one selected row instead of silently
    # falling back to diagnostic rows. This prevents stale single-polynomial fits from being used.
    selected_col = "Selected for Combined Load Update"
    if selected_col in matched.columns:
        selected = matched[matched[selected_col].apply(summary_value_is_true)].copy()
        if selected.empty:
            return pd.DataFrame()
        matched = selected

    return matched

# find the selected combined-load fitting row and determine how to calculate the load for input file.
def combined_load_fit_from_summary(
    input_file: Path,
    weather_prefix: str,
    building_size_sqft: int,
    fit_summary_df: pd.DataFrame,
) -> tuple[dict, str]:
    """
    Get the selected two-piece combined-load fit from Script 3.

    The updated Script 3 applies the same structure to every case:
        OAT < 60 F -> 3rd-order heating branch
        OAT > 60 F -> 2nd-order total-cooling branch
        OAT = 60 F -> 0 load by constraint

    The original all-season 3rd-order polynomial remains in the Script 3
    summary only as a diagnostic and must never be used by Script 4.
    """
    matched = matched_combined_load_rows(
        input_file, weather_prefix, building_size_sqft, fit_summary_df
    )

    if matched.empty:
        input_vintage = extract_building_vintage(input_file.stem)
        raise ValueError(
            f"Could not find the selected two-piece combined-load fit for {input_file.name} "
            f"in {FIT_SUMMARY_FILE}. The script tried to match location '{weather_prefix}', "
            f"building vintage/year '{input_vintage}', and building size "
            f"'{building_size_sqft} sqft'. Re-run the updated Script 3 before Script 4."
        )

    if len(matched) > 1:
        matched_files = matched["File"].astype(str).tolist()
        matched_fits = matched["Fit"].astype(str).tolist()
        raise ValueError(
            f"Multiple selected combined-load rows matched {input_file.name}. "
            f"Matched files: {matched_files}. Matched fits: {matched_fits}."
        )

    row = matched.iloc[0]

    heating_coeffs = extract_polynomial_coefficients_from_row(
        row,
        prefix="Heating_Branch_Coefficient_power_",
    )
    cooling_coeffs = extract_polynomial_coefficients_from_row(
        row,
        prefix="Total_Cooling_Branch_Coefficient_power_",
    )

    # The updated Script 3 must provide both branches for every selected case.
    if heating_coeffs is None or cooling_coeffs is None:
        raise ValueError(
            f"Selected combined-load row for {input_file.name} is not the updated two-piece "
            "Script 3 result. Heating and/or total-cooling branch coefficients are missing. "
            "Re-run the updated Script 3 before Script 4."
        )

    # When available, verify the new Script 3 metadata says the two-piece method
    # was applied to all cases.
    all_cases_col = "Two-Piece Fit Applied to All Cases"
    if all_cases_col in row.index and pd.notna(row.get(all_cases_col)):
        if not summary_value_is_true(row.get(all_cases_col)):
            raise ValueError(
                f"Selected combined-load row for {input_file.name} does not indicate that "
                "the two-piece fit was applied to all cases. Re-run the updated Script 3."
            )

    # Independent QA: the coefficients themselves must reproduce the Script 3
    # zero-load constraint at the 60 F balance temperature.
    heating_load_at_balance = float(np.polyval(heating_coeffs, BALANCE_TEMP_F))
    cooling_load_at_balance = float(np.polyval(cooling_coeffs, BALANCE_TEMP_F))

    for branch_name, load_at_balance in (
        ("Heating", heating_load_at_balance),
        ("Cooling", cooling_load_at_balance),
    ):
        if not np.isclose(load_at_balance, 0.0, rtol=0.0, atol=1e-8):
            raise ValueError(
                f"{branch_name} branch for {input_file.name} does not pass through "
                f"({BALANCE_TEMP_F:g} F, 0). Calculated load = "
                f"{load_at_balance:.12g} MBH. Re-run the updated Script 3."
            )

    return {
        "fit_type": "two_piece_all_cases",
        "fit_method": row.get(
            "Fit Method", "Two-piece combined-load fit - applied to all cases"
        ),
        "fit_name": row.get("Fit", ""),
        "r2": row.get("Original Combined R2", row.get("R2", np.nan)),
        "heating_branch_r2": row.get("Heating Branch R2", np.nan),
        "cooling_branch_r2": row.get("Total Cooling Branch R2", np.nan),
        "two_piece_all_cases": True,
        "heating_load_at_balance": heating_load_at_balance,
        "cooling_load_at_balance": cooling_load_at_balance,
        "heating_coefficients": heating_coeffs,
        "cooling_coefficients": cooling_coeffs,
    }, str(FIT_SUMMARY_FILE)


# calculate the hourly load using the updated Script 3 two-piece fitting curve
def calculate_combined_load_from_fit(oat, combined_fit: dict) -> np.ndarray:
    """
    Calculate hourly load from the selected two-piece combined-load fit.

    OAT < 60 F -> heating branch
    OAT > 60 F -> total-cooling branch
    OAT = 60 F -> exactly 0
    """
    if combined_fit.get("fit_type") != "two_piece_all_cases":
        raise ValueError(
            "Script 4 requires the updated Script 3 two-piece fit for all cases. "
            f"Received fit_type={combined_fit.get('fit_type')!r}."
        )

    oat_array = np.asarray(oat, dtype=float)
    load = np.full_like(oat_array, np.nan, dtype=float)

    heating_mask = oat_array < BALANCE_TEMP_F
    cooling_mask = oat_array > BALANCE_TEMP_F
    balance_mask = np.isclose(
        oat_array, BALANCE_TEMP_F, rtol=0.0, atol=1e-12
    )

    load[heating_mask] = np.polyval(
        combined_fit["heating_coefficients"],
        oat_array[heating_mask],
    )
    load[cooling_mask] = np.polyval(
        combined_fit["cooling_coefficients"],
        oat_array[cooling_mask],
    )
    load[balance_mask] = 0.0

    return load


def coefficient_for_power(coeffs: np.ndarray | None, power: int):
    """Return coefficient for a specific polynomial power, or NaN if unavailable."""
    if coeffs is None:
        return np.nan

    order = len(coeffs) - 1
    index = order - power

    if 0 <= index < len(coeffs):
        return coeffs[index]

    return np.nan


def insert_or_move_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Reorder important columns into a clean order while preserving other columns."""
    preferred = [
        "Hour",
        "Time",
        "Building Size (sqft)",
        OAT_COL,
        OATWB_COL,
        RH_COL,
        LOAD_COL,
        SH_COL,
        SC_COL,
    ]
    ordered = [c for c in preferred if c in df.columns]
    remaining = [c for c in df.columns if c not in ordered]
    return df[ordered + remaining]


def update_one_input_file(
    input_file: Path,
    output_folder: Path,
    building_size_sqft: int,
    weather_df: pd.DataFrame,
    weather_prefixes: list[str],
    fit_summary_df: pd.DataFrame,
) -> dict:
    """Update one location input CSV file and save an updated copy without overwriting the original."""
    # extract the location name
    weather_prefix = match_weather_prefix(input_file, weather_prefixes)
    # extract the vintage year
    building_vintage = extract_building_vintage(input_file.stem)
    if building_vintage is None:
        raise ValueError(
            f"Could not identify building vintage/year in input file '{input_file.name}'. "
            f"Expected one of: {BUILDING_VINTAGE_TOKENS}"
        )

    # extract the drybulb, wetbulb, and RH data from the weather file.
    drybulb_col = f"{weather_prefix}_drybulb_f"
    wetbulb_col = f"{weather_prefix}_wetbulb_f"
    rh_col = f"{weather_prefix}_RH_percent"
    missing_weather_cols = [c for c in [drybulb_col, wetbulb_col, rh_col] if c not in weather_df.columns]
    if missing_weather_cols:
        raise ValueError(f"Missing weather columns for {input_file.name}: {missing_weather_cols}")

    # read the input file
    df = pd.read_csv(input_file)
    df = drop_empty_and_unnamed_columns(df)
    df = remove_duplicate_load_columns(df)

    if len(df) != len(weather_df):
        raise ValueError(
            f"Row count mismatch for {input_file.name}: input has {len(df)} rows, "
            f"weather file has {len(weather_df)} rows. Expected the same hourly length."
        )

    # Get the selected two-piece combined-load fit from the updated Script 3 summary.
    # Script 3 now applies this method to every case and keeps the old all-season
    # 3rd-order polynomial only as a diagnostic row.
    combined_fit, coeff_source = combined_load_fit_from_summary(
        input_file,
        weather_prefix,
        building_size_sqft,
        fit_summary_df,
    )

    # Update weather columns.
    df[OAT_COL] = pd.to_numeric(weather_df[drybulb_col], errors="coerce").to_numpy(dtype=float)
    df[OATWB_COL] = pd.to_numeric(weather_df[wetbulb_col], errors="coerce").to_numpy(dtype=float)
    df[RH_COL] = pd.to_numeric(weather_df[rh_col], errors="coerce").to_numpy(dtype=float)

    # Recalculate load using the updated Script 3 two-piece fit:
    #   OAT < 60 F: Load, MBH = 3rd-order heating branch
    #   OAT > 60 F: Load, MBH = 2nd-order TOTAL-cooling branch
    #   OAT = 60 F: Load, MBH = 0
    oat = df[OAT_COL].to_numpy(dtype=float)
    df[LOAD_COL] = calculate_combined_load_from_fit(oat, combined_fit)

    # A finite OAT should always produce a finite fitted load.
    finite_oat = np.isfinite(oat)
    invalid_load = finite_oat & ~np.isfinite(df[LOAD_COL].to_numpy(dtype=float))
    if np.any(invalid_load):
        bad_count = int(np.count_nonzero(invalid_load))
        raise ValueError(
            f"Two-piece load calculation produced {bad_count} non-finite load value(s) "
            f"for finite OAT in {input_file.name}."
        )

    # Update SH and SC. At exactly 60 F both are zero.
    df[SH_COL] = np.where(df[OAT_COL] < BALANCE_TEMP_F, df[LOAD_COL], 0.0)

    # Generate SC, MBH directly instead of Sensible SC, MBH.
    # If an older Sensible SC, MBH column exists, remove it to avoid confusion.
    if SENSIBLE_SC_COL in df.columns:
        df = df.drop(columns=[SENSIBLE_SC_COL])

    df[SC_COL] = np.where(df[OAT_COL] > BALANCE_TEMP_F, df[LOAD_COL], 0.0)

    # Add building-size metadata for traceability. The 1800-sqft Site_Input file
    # is only a template; the load itself comes from the selected fit for this size.
    df["Building Size (sqft)"] = int(building_size_sqft)

    # Remove duplicates again in case renaming created anything odd.
    df = remove_duplicate_load_columns(df)
    df = insert_or_move_columns(df)

    # Save the updated file to a separate output folder.
    output_folder.mkdir(parents=True, exist_ok=True)
    # Add floor area to the generated input filename so each building-size case
    # is explicit in both the folder name and the file name.
    # Example: Chicago_IL_2022_1980.csv -> Chicago_IL_2022_1980_2400sqft.csv
    base_stem = re.sub(r"_(?:1800|2400|3000)sqft$", "", input_file.stem, flags=re.IGNORECASE)
    output_file = output_folder / f"{base_stem}_{int(building_size_sqft)}sqft.csv"
    df.to_csv(output_file, index=False)

    return {
        "Input File": input_file.name,
        "Output File": str(output_file),
        "Weather Prefix": weather_prefix,
        "Building Vintage/Year": building_vintage,
        "Building Size (sqft)": building_size_sqft,
        "Drybulb Source Column": drybulb_col,
        "Wetbulb Source Column": wetbulb_col,
        "RH Source Column": rh_col,
        "Polynomial Coefficient Source": coeff_source,
        "Selected Combined Load Fit Type": combined_fit.get("fit_type", ""),
        "Selected Combined Load Fit Method": combined_fit.get("fit_method", ""),
        "Selected Combined Load Fit Name": combined_fit.get("fit_name", ""),
        "Selected Combined Load Fit R2": combined_fit.get("r2", np.nan),
        "Two-Piece Fit Applied to All Cases": combined_fit.get("two_piece_all_cases", False),
        "Heating Branch R2": combined_fit.get("heating_branch_r2", np.nan),
        "Total Cooling Branch R2": combined_fit.get("cooling_branch_r2", np.nan),
        "Heating Branch Load at 60F (MBH)": combined_fit.get("heating_load_at_balance", np.nan),
        "Cooling Branch Load at 60F (MBH)": combined_fit.get("cooling_load_at_balance", np.nan),

        # Two-piece heating branch coefficients.
        "Heating Branch Coefficient Power 3": coefficient_for_power(combined_fit.get("heating_coefficients"), 3),
        "Heating Branch Coefficient Power 2": coefficient_for_power(combined_fit.get("heating_coefficients"), 2),
        "Heating Branch Coefficient Power 1": coefficient_for_power(combined_fit.get("heating_coefficients"), 1),
        "Heating Branch Coefficient Power 0": coefficient_for_power(combined_fit.get("heating_coefficients"), 0),

        # Two-piece total-cooling branch coefficients.
        "Cooling Branch Coefficient Power 2": coefficient_for_power(combined_fit.get("cooling_coefficients"), 2),
        "Cooling Branch Coefficient Power 1": coefficient_for_power(combined_fit.get("cooling_coefficients"), 1),
        "Cooling Branch Coefficient Power 0": coefficient_for_power(combined_fit.get("cooling_coefficients"), 0),

        "Rows Updated": len(df),
        "Status": "OK",
        "Error": "",
    }


# -----------------------------
# Main function
# -----------------------------
def main() -> None:
    weather_file = WEATHER_FILE
    if not weather_file.exists():
        raise FileNotFoundError(
            f"Weather file not found: {weather_file.resolve()}"
        )

    weather_df = pd.read_csv(weather_file)
    weather_prefixes = get_weather_prefixes(weather_df)
    fit_summary_df = read_fit_summary()

    # Site_Input contains only the original 1800-sqft files. They are used as
    # structural templates (Hour, Time, etc.) for all three building sizes.
    template_files = find_input_files(INPUT_FOLDER)
    if not template_files:
        raise FileNotFoundError(
            f"No 1800-sqft template input CSV files found in: {INPUT_FOLDER.resolve()}"
        )

    print(f"Weather file: {weather_file}")
    print(f"Fit summary file: {FIT_SUMMARY_FILE}")
    print(f"Input template folder (1800 sqft): {INPUT_FOLDER}")
    print(f"Output root: {OUTPUT_ROOT}")
    print(f"Building sizes to create: {BUILDING_SIZES_SQFT}")
    print(f"Found {len(weather_prefixes)} weather location prefixes.")
    print(f"Found {len(template_files)} 1800-sqft template input files.")

    all_summary_rows = []

    for building_size_sqft in BUILDING_SIZES_SQFT:
        output_folder = OUTPUT_ROOT / f"{building_size_sqft}sqft"
        print("\n" + "=" * 80)
        print(f"CREATING UPDATED INPUT FILES FOR {building_size_sqft} sqft")
        print(f"Output folder: {output_folder}")
        print("=" * 80)

        size_summary_rows = []

        for input_file in template_files:
            print(f"Processing {input_file.name} -> {building_size_sqft} sqft ...")

            try:
                row = update_one_input_file(
                    input_file=input_file,
                    output_folder=output_folder,
                    building_size_sqft=building_size_sqft,
                    weather_df=weather_df,
                    weather_prefixes=weather_prefixes,
                    fit_summary_df=fit_summary_df,
                )
                print(f"  OK -> {row['Output File']}")

            except Exception as exc:
                row = {
                    "Input File": input_file.name,
                    "Output File": "",
                    "Weather Prefix": "",
                    "Building Vintage/Year": extract_building_vintage(input_file.stem),
                    "Building Size (sqft)": building_size_sqft,
                    "Drybulb Source Column": "",
                    "Wetbulb Source Column": "",
                    "RH Source Column": "",
                    "Polynomial Coefficient Source": "",
                    "Selected Combined Load Fit Type": "",
                    "Selected Combined Load Fit Method": "",
                    "Selected Combined Load Fit Name": "",
                    "Selected Combined Load Fit R2": np.nan,
                    "Two-Piece Fit Applied to All Cases": "",
                    "Heating Branch R2": np.nan,
                    "Total Cooling Branch R2": np.nan,
                    "Heating Branch Load at 60F (MBH)": np.nan,
                    "Cooling Branch Load at 60F (MBH)": np.nan,
                    "Heating Branch Coefficient Power 3": np.nan,
                    "Heating Branch Coefficient Power 2": np.nan,
                    "Heating Branch Coefficient Power 1": np.nan,
                    "Heating Branch Coefficient Power 0": np.nan,
                    "Cooling Branch Coefficient Power 2": np.nan,
                    "Cooling Branch Coefficient Power 1": np.nan,
                    "Cooling Branch Coefficient Power 0": np.nan,
                    "Rows Updated": "",
                    "Status": "FAILED",
                    "Error": str(exc),
                }
                print(f"  FAILED: {exc}")

            size_summary_rows.append(row)
            all_summary_rows.append(row)

        # Save a QA summary for this building size.
        output_folder.mkdir(parents=True, exist_ok=True)
        size_summary_path = output_folder / "update_input_files_summary.csv"
        pd.DataFrame(size_summary_rows).to_csv(size_summary_path, index=False)
        print(f"{building_size_sqft} sqft summary saved to: {size_summary_path}")

    # Save one combined QA summary across all sizes.
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    all_summary_path = OUTPUT_ROOT / "update_input_files_summary_all_sizes.csv"
    pd.DataFrame(all_summary_rows).to_csv(all_summary_path, index=False)
    print(f"\nCombined summary saved to: {all_summary_path}")


if __name__ == "__main__":
    main()
