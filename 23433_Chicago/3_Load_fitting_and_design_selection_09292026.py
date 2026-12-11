# Created by Meng Kong on 6/10/2026 to (using the energy simulation data files)
# 1. develop a combined load profile (when OAT (Column "My Design - Weather: Outdoor Drybulb (F)")<60, 
# load = Column"My Design - Delivered Energy: Heating Delivered (main) (Btu)"/1000; 
# when OAT>=60, load = Column"My Design - Delivered Energy: Cooling Delivered (sensible) (Btu)"/1000).
# 2. develop a 3-order polynomial fitting curve (with function) of the combined load profile v.s. 
# OAT (Column "My Design - Weather: Outdoor Drybulb (F)")
# 3. develop a linear fitting curve (with function) of total heating load (when Column "My Design 
# - Delivered Energy: Heating Delivered (main) (Btu)">0, =Column "My Design - Delivered Energy: 
# Heating Delivered (main) (Btu)"/1000, otherwise, N/A) v.s. OAT (Column "My Design - Weather: 
# Outdoor Drybulb (F)") 
# 4. develop a linear fitting curve (with function) of total cooling load (when Column "My Design 
# - Delivered Energy: Cooling Delivered (total) (Btu)">0, =Column "My Design - Delivered Energy: 
# Cooling Delivered (total) (Btu)"/1000, otherwise, N/A) v.s. OAT (Column "My Design - Weather: 
# Outdoor Drybulb (F)")
# 5. calculate the design total heating and total cooling conditions based on the fiiting from 
# Step 3 and 4.
# 6. locate the closest datapoint to the [design OAT, regressed total cooling/heating] in the 
# original energy simulation data file and extract the actual sensible cooling load and latent 
# cooling load of the same hour.
#
# Modified by Meng Kong on 6/24/2026 to redo the curve-fitting for combined load profile with OAT 
# when the r2 of the regression is lower than 0.7:
# 1. develop a 3-order fitting curve of total heating load (when Column "My Design # - Delivered 
# Energy: Heating Delivered (main) (Btu)">0 and OAT <60F, =Column "My Design - Delivered 
# Energy: Heating Delivered (main) (Btu)"/1000, otherwise, N/A) v.s. OAT (Column "My Design 
# - Weather: Outdoor Drybulb (F)") 
# 2. develop a 2-order fitting curve of sensible cooling load (when Column "My Design - 
# Delivered Energy: Cooling Delivered (sensible) (Btu)">0 and OAT >60, =Column "My Design - 
# Delivered Energy: Cooling Delivered (sensible) (Btu)"/1000), otherwise, N/A) v.s. OAT 
# (Column "My Design - Weather Outdoor Drybulb (F)")
#
# Modified by Meng Kong on 7/14/2026 to redo the design condition selection
# 1. First create the Net Load =IF(OAT<60,Column "My Design - Delivered Energy: Heating Delivered 
# (main) (Btu)"*1000, Column "My Design - Delivered Energy: Cooling Delivered (total) (Btu)"*1000)/1000 
# 2. The design total heating load should be =MAXIFS(Net Load, OAT,"<50", OAT,">Heating Design OAT - 1") 
# 3. The design total cooling load should be =MAXIFS(Net Load, OAT,"<Cooling Design OAT + 1", OAT,">70"), 
# and the design sensible and latent cooling load should be the corresponding sensible and latent cooling 
# load at the same time as the design total cooling load.
#
# Modified by Meng Kong on 7/16/2026 to redo the curve fitting for combined load
# 1. make the combined load calculated in the same way as net load; 
# 2. when the combined-load fitting R2<0.7, use the piecewise fallback but for the cooling branch, use 
# Cooling Delivered total, not Cooling Delivered sensible.

# Modified by Meng Kong on 7/23/2026 to update design-load determination:
# 1. Use upper-envelope linear fits for total heating and total cooling loads, so all valid hourly
# load points are at or below the fitted line.
# 2. Use the heating/cooling design OATs and these upper-envelope functions to determine design
# total heating and cooling loads.
# 3. Keep closest actual hourly datapoints (to the current select design cooling load) only as diagnostics 
# and to report sensible/latent cooling loads associated with the selected cooling design condition.
#
# Modified by Meng Kong on 8/19/2026 to add 2400sqft and 3000sqft building sizes
# Modified on 9/28/2026 to allow manual selection of cases that must use
# the two-piece combined-load fit, identified by location + vintage year +
# floor area. The existing automatic R2-based fallback remains active.
# 
# Modified by Meng Kong on 9/28/2026 to use the two-piece combined-load fit for ALL cases.
# Modified by Meng Kong on 9/28/2026 to constrain BOTH selected two-piece branches
# to pass exactly through zero load at the 60 F balance temperature:
#     Heating branch: Q_h(60 F) = 0
#     Cooling branch: Q_c(60 F) = 0

from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# -----------------------------
# User settings
# -----------------------------
ENERGY_SIMULATION_FOLDER = Path("Energy Simulation")

# Building-size folders to process.
BUILDING_SIZE_FOLDERS = {
    1800: ENERGY_SIMULATION_FOLDER / "1800sqft",
    2400: ENERGY_SIMULATION_FOLDER / "2400sqft",
    3000: ENERGY_SIMULATION_FOLDER / "3000sqft",
}

ALL_SIZE_OUTPUT_FOLDER = (
    ENERGY_SIMULATION_FOLDER / "Load_Fit_Results_All_Sizes"
)

# extract the data from the Tab "Plot Data"
PREFERRED_SHEET = "Plot Data"

DESIGN_CONDITION_FILE_CANDIDATES = [Path("Design_conditions.csv")]

# Nearest-point method in the 2D space [OAT, load].
# Data point is "normalized" because OAT is in F and load is in kBtu.
NEAREST_POINT_METHOD = "normalized"

# Required source columns from the energy simulation output
OAT_COL = "My Design - Weather: Outdoor Drybulb (F)"
HEATING_DELIVERED_MAIN_BTU_COL = "My Design - Delivered Energy: Heating Delivered (main) (Btu)"
COOLING_DELIVERED_SENSIBLE_BTU_COL = "My Design - Delivered Energy: Cooling Delivered (sensible) (Btu)"
COOLING_DELIVERED_TOTAL_BTU_COL = "My Design - Delivered Energy: Cooling Delivered (total) (Btu)"
COOLING_DELIVERED_LATENT_BTU_COL = "My Design - Delivered Energy: Cooling Delivered (latent) (Btu)"

BALANCE_TEMP_F = 60
BTU_TO_KBTU = 1000
COMBINED_FIT_R2_THRESHOLD = 0.70

# -------------------------------------------------------------------------
# Combined-load fitting method
# -------------------------------------------------------------------------
# Use the two-piece combined-load fit for EVERY case:
#
#   OAT < 60 F  -> 3rd-order heating fit
#   OAT > 60 F  -> 2nd-order total-cooling fit
#
# The original all-season 3rd-order polynomial is still calculated and
# retained only as a diagnostic.
USE_TWO_PIECE_FIT_FOR_ALL_CASES = True

# File types to process
FILE_PATTERNS = ["*.xlsx", "*.xls", "*.csv"]


# -----------------------------
# Helper functions
# -----------------------------
def normalize_match_key(value) -> str:
    """Normalize file/location text for tolerant matching."""
    text = str(value).lower().strip()
    # Remove file extensions because location entries usually do not include them.
    text = re.sub(r"\.(xlsx|xls|csv)$", "", text)
    # Keep only letters/numbers. This makes "Chicago, IL" match "Chicago,IL...".
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def is_design_condition_file(file_path: Path) -> bool:
    """Return True for the design condition lookup file so it is not processed as simulation data."""
    return file_path.name.lower() in {"design_conditions.csv", "design condition.csv", "design_conditions.xlsx"}


def find_input_files(input_folder: Path):
    """Find Excel/CSV simulation files, excluding temporary Excel ("~$") and design-condition files."""
    files = []
    for pattern in FILE_PATTERNS:
        files.extend(input_folder.glob(pattern))
    files = [
        f for f in files
        if not f.name.startswith("~$") and not is_design_condition_file(f)
    ]
    return sorted(files)


def read_energy_file(file_path: Path) -> pd.DataFrame:
    """Read one simulation file and return the sheet/dataframe containing required columns."""
    required_cols = {
        OAT_COL,
        HEATING_DELIVERED_MAIN_BTU_COL,
        COOLING_DELIVERED_SENSIBLE_BTU_COL,
        COOLING_DELIVERED_TOTAL_BTU_COL,
    }

    if file_path.suffix.lower() == ".csv":
        df = pd.read_csv(file_path)
        missing = required_cols - set(df.columns)
        if missing:
            raise ValueError(f"Missing columns in {file_path.name}: {missing}")
        return df

    # Excel file
    xls = pd.ExcelFile(file_path)

    # Try preferred sheet first
    if PREFERRED_SHEET in xls.sheet_names:
        df = pd.read_excel(file_path, sheet_name=PREFERRED_SHEET)
        if required_cols.issubset(df.columns):
            return df

    # Otherwise search all sheets
    for sheet in xls.sheet_names:
        df = pd.read_excel(file_path, sheet_name=sheet)
        if required_cols.issubset(df.columns):
            return df

    raise ValueError(f"Could not find required columns in any sheet of {file_path.name}")


def clean_numeric_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Convert selected columns to numeric values if they exist."""
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def find_design_condition_file() -> Path | None:
    """Find design-condition lookup CSV using common names and locations."""
    for candidate in DESIGN_CONDITION_FILE_CANDIDATES:
        if candidate.exists():
            return candidate

    return None


def find_column_by_keywords(columns, required_keywords, optional_keywords=None):
    """
    Find a column whose normalized name contains all required keywords and at least
    one optional keyword if optional keywords are provided.
    """
    optional_keywords = optional_keywords or []
    for col in columns:
        normalized = normalize_match_key(col)
        if all(k in normalized for k in required_keywords):
            if not optional_keywords or any(k in normalized for k in optional_keywords):
                return col
    return None


def read_design_condition_table() -> pd.DataFrame:
    """
    Read location-specific design OAT table, if available.
    """
    design_condition_file = find_design_condition_file()
    if design_condition_file is None:
        return pd.DataFrame()

    # Try common encodings. Excel-saved CSV files often use cp1252 on Windows.
    for encoding in ["utf-8-sig", "cp1252", "latin1"]:
        try:
            table = pd.read_csv(design_condition_file, encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        table = pd.read_csv(design_condition_file)
    table.columns = [str(c).strip() for c in table.columns]

    location_col = find_column_by_keywords(table.columns, ["location"])
    file_col = find_column_by_keywords(table.columns, ["file"])
    # if Design condition contains file col, use file col. Otherwise, use location col.
    match_col = file_col or location_col
    if match_col is None:
        raise ValueError(
            f"{design_condition_file.name} must include either a Location column or a File column."
        )

    heating_col = find_column_by_keywords(table.columns, ["heating", "design", "oat"])
    cooling_col = find_column_by_keywords(table.columns, ["cooling", "design", "oat"])

    if heating_col is None or cooling_col is None:
        raise ValueError(
            f"Could not identify heating/cooling design OAT columns in {design_condition_file.name}. "
            f"Found columns: {list(table.columns)}"
        )

    out = pd.DataFrame({
        "File": table[match_col].astype(str).str.strip(),
        "Heating Design OAT (F)": pd.to_numeric(table[heating_col], errors="coerce"),
        "Cooling Design OAT (F)": pd.to_numeric(table[cooling_col], errors="coerce"),
    })
    out["Source Design Condition File"] = str(design_condition_file)
    return out


def get_design_conditions_for_file(file_path: Path, design_table: pd.DataFrame):
    """
    Get heating/cooling design OATs for this file.

    Matching priority:
    1. exact normalized filename or filename stem
    2. normalized location keyword contained in normalized filename/stem
    3. DESIGN_CONDITIONS_BY_LOCATION dictionary using the same logic
    """
    file_name = file_path.name
    file_stem = file_path.stem
    file_name_norm = normalize_match_key(file_name)
    file_stem_norm = normalize_match_key(file_stem)

    heating_oat = np.nan
    cooling_oat = np.nan
    matched_by = "No design condition provided"

    # First use CSV table, if available.
    if design_table is not None and not design_table.empty:
        records = design_table.to_dict("records")

        # Keyword match. This lets "Chicago, IL" match "Chicago,IL-1800sqft_1980 RD.xlsx".
        # Prefer longer keys first
        sorted_records = sorted(
            records,
            key=lambda r: len(normalize_match_key(r.get("File", ""))),
            reverse=True,
        )
        for record in sorted_records:
            key = str(record.get("File", "")).strip()
            key_norm = normalize_match_key(key)
            if key_norm and (key_norm in file_name_norm or key_norm in file_stem_norm):
                heating_oat = record.get("Heating Design OAT (F)", np.nan)
                cooling_oat = record.get("Cooling Design OAT (F)", np.nan)
                matched_by = f"design condition keyword match: {key}"
                return heating_oat, cooling_oat, matched_by
    return heating_oat, cooling_oat, matched_by


def is_valid_design_oat(value) -> bool:
    """Return True when the design OAT is a finite number."""
    try:
        return np.isfinite(float(value))
    except Exception:
        return False


def calc_r2(y_true, y_pred):
    """Calculate coefficient of determination R2."""
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    if ss_tot == 0:
        return np.nan
    return 1 - ss_res / ss_tot


def polynomial_function_string(coeffs, y_name="Load", variable="OAT"):
    """Create a readable polynomial function string from numpy polyfit coefficients."""
    order = len(coeffs) - 1
    terms = []
    for i, c in enumerate(coeffs):
        power = order - i
        if power == 0:
            terms.append(f"{c:.8g}")
        elif power == 1:
            terms.append(f"{c:.8g}*{variable}")
        else:
            terms.append(f"{c:.8g}*{variable}^{power}")
    return f"{y_name} = " + " + ".join(terms).replace("+ -", "- ")


def fit_polynomial(x, y, order: int, y_name="Load"):
    """Fit polynomial and return coefficients, prediction, R2, and function string."""
    mask = np.isfinite(x) & np.isfinite(y)
    # filter the [x,y] pair that meet the mask condition
    x_fit = x[mask]
    y_fit = y[mask]

    # examine whether there are enought data points.
    if len(x_fit) < order + 1:
        return None

    coeffs = np.polyfit(x_fit, y_fit, order)  # highest power first
    y_pred = np.polyval(coeffs, x_fit)
    r2 = calc_r2(y_fit, y_pred)
    func = polynomial_function_string(coeffs, y_name=y_name, variable="OAT")
    return {
        "coefficients": coeffs,
        "x_fit": x_fit,
        "y_fit": y_fit,
        "y_pred": y_pred,
        "r2": r2,
        "function": func,
    }


def fit_polynomial_through_zero_at_x(
    x,
    y,
    order: int,
    anchor_x: float,
    y_name="Load",
):
    """Fit an order-N polynomial constrained to equal zero at anchor_x.

    The fit is performed using the centered variable:

        u = x - anchor_x

    with no constant term:

        y = a_N*u^N + ... + a_2*u^2 + a_1*u

    Therefore y(anchor_x) = 0 exactly.

    The returned coefficients are converted back to the ordinary OAT
    polynomial basis, so existing np.polyval(coefficients, OAT) calls continue
    to work without any downstream changes.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    mask = np.isfinite(x) & np.isfinite(y)
    x_fit = x[mask]
    y_fit = y[mask]

    # There are 'order' free coefficients because the anchor constraint removes
    # the ordinary polynomial intercept degree of freedom.
    if len(x_fit) < order:
        return None

    u = x_fit - float(anchor_x)

    # Columns correspond to u^order, ..., u^1. There is deliberately no u^0
    # column, which forces the fitted value at u=0 (x=anchor_x) to be zero.
    design = np.column_stack(
        [u ** power for power in range(order, 0, -1)]
    )

    centered_coeffs, *_ = np.linalg.lstsq(
        design,
        y_fit,
        rcond=None,
    )

    # Centered polynomial:
    #   p(u) = a_N*u^N + ... + a_1*u + 0
    centered_poly = np.poly1d(
        np.concatenate([centered_coeffs, [0.0]])
    )

    # Substitute u = OAT - anchor_x to recover ordinary OAT coefficients.
    oat_minus_anchor = np.poly1d([1.0, -float(anchor_x)])
    oat_poly = centered_poly(oat_minus_anchor)
    coeffs = np.asarray(oat_poly.c, dtype=float)

    # Remove any tiny numerical drift in the constant coefficient so that the
    # ordinary-basis polynomial evaluates to exactly zero at the anchor.
    anchor_value = float(np.polyval(coeffs, anchor_x))
    coeffs[-1] -= anchor_value

    y_pred = np.polyval(coeffs, x_fit)
    r2 = calc_r2(y_fit, y_pred)
    func = polynomial_function_string(
        coeffs,
        y_name=y_name,
        variable="OAT",
    )

    return {
        "coefficients": coeffs,
        "x_fit": x_fit,
        "y_fit": y_fit,
        "y_pred": y_pred,
        "r2": r2,
        "function": func,
        "constraint_x": float(anchor_x),
        "constraint_y": 0.0,
        "constraint_value_check": float(np.polyval(coeffs, anchor_x)),
    }


def fit_linear(x, y, y_name="Load"):
    """Fit linear curve y = a*OAT + b."""
    return fit_polynomial(x, y, order=1, y_name=y_name)

def fit_upper_envelope_linear(x, y, y_name="Load"):
    """Fit a tight upper-envelope line y = m*OAT + b.
    The fitted line is constrained so every valid load point is at or below
    the line. For any slope m, the smallest valid intercept is:
        b = max(y_i - m*x_i)
    The function then searches for the slope that minimizes the mean squared
    vertical gap between the line and the observed load points.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    x_fit = x[mask]
    y_fit = y[mask]

    if len(x_fit) < 2:
        return None

    x_range = np.nanmax(x_fit) - np.nanmin(x_fit)
    y_range = np.nanmax(y_fit) - np.nanmin(y_fit)
    if x_range == 0 or not np.isfinite(x_range):
        return None

    # Use ordinary least-squares only to create a broad slope search range.
    ols_coeffs = np.polyfit(x_fit, y_fit, 1)
    ols_slope = float(ols_coeffs[0])
    slope_scale = max(abs(y_range / x_range), abs(ols_slope), 1.0)
    lower = ols_slope - 20.0 * slope_scale
    upper = ols_slope + 20.0 * slope_scale

    def objective(slope: float) -> float:
        intercept = np.max(y_fit - slope * x_fit)
        y_pred = slope * x_fit + intercept
        residual = y_pred - y_fit
        return float(np.mean(residual ** 2))

    # Golden-section search for the tightest upper-envelope line.
    gr = (np.sqrt(5.0) - 1.0) / 2.0
    a, b = lower, upper
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc = objective(c)
    fd = objective(d)

    for _ in range(160):
        if fc > fd:
            a = c
            c = d
            fc = fd
            d = a + gr * (b - a)
            fd = objective(d)
        else:
            b = d
            d = c
            fd = fc
            c = b - gr * (b - a)
            fc = objective(c)

    slope = (a + b) / 2.0
    intercept = float(np.max(y_fit - slope * x_fit))
    coeffs = np.array([slope, intercept], dtype=float)
    y_pred = np.polyval(coeffs, x_fit)
    r2 = calc_r2(y_fit, y_pred)
    func = polynomial_function_string(coeffs, y_name=y_name, variable="OAT")
    max_exceedance = float(np.max(y_fit - y_pred))
    mean_gap = float(np.mean(y_pred - y_fit))
    max_gap = float(np.max(y_pred - y_fit))

    return {
        "coefficients": coeffs,
        "x_fit": x_fit,
        "y_fit": y_fit,
        "y_pred": y_pred,
        "r2": r2,
        "function": func,
        "max_exceedance_above_line": max_exceedance,
        "mean_gap_below_line": mean_gap,
        "max_gap_below_line": max_gap,
    }

def fit_is_below_r2_threshold(fit_result, threshold: float) -> bool:
    """Return True when a fit is missing, has invalid R2, or has R2 below the threshold."""
    if fit_result is None:
        return True
    r2 = fit_result.get("r2", np.nan)
    return float(r2) < threshold

def add_coefficients_to_summary_row(row: dict, fit_result, prefix: str = "Coefficient_power_") -> dict:
    """Add polynomial coefficients to a summary row with names such as Coefficient_power_3."""
    if fit_result is None:
        return row
    coeffs = fit_result["coefficients"]
    order = len(coeffs) - 1
    for i, c in enumerate(coeffs):
        power = order - i
        row[f"{prefix}{power}"] = c
    return row

def make_fit_summary_row(
    file_path: Path,
    fit_name: str,
    fit_result,
    fit_method: str,
    selected_for_combined_update: bool = False,
    notes: str = "",
) -> dict:
    """Create one standardized row for the fitting summary CSV."""
    if fit_result is None:
        return {
            "File": file_path.name,
            "Fit": fit_name,
            "Fit Method": fit_method,
            "Selected for Combined Load Update": selected_for_combined_update,
            "Function": "Not enough valid data points",
            "R2": np.nan,
            "Notes": notes,
        }

    row = {
        "File": file_path.name,
        "Fit": fit_name,
        "Fit Method": fit_method,
        "Selected for Combined Load Update": selected_for_combined_update,
        "Function": fit_result["function"],
        "R2": fit_result["r2"],
        "Notes": notes,
    }

    if "max_exceedance_above_line" in fit_result:
        row["Upper Envelope Max Exceedance Above Line (kBtu)"] = fit_result["max_exceedance_above_line"]
        row["Upper Envelope Mean Gap Below Line (kBtu)"] = fit_result["mean_gap_below_line"]
        row["Upper Envelope Max Gap Below Line (kBtu)"] = fit_result["max_gap_below_line"]

    return add_coefficients_to_summary_row(row, fit_result)


def piecewise_function_string(heating_branch_fit, cooling_branch_fit) -> str:
    """Create a readable piecewise function string for the fallback combined-load fit."""
    heating_func = (
        heating_branch_fit["function"].replace("Fallback Heating Branch Load = ", "")
        if heating_branch_fit is not None
        else "Not enough valid heating data points"
    )
    cooling_func = (
        cooling_branch_fit["function"].replace("Fallback Total Cooling Branch Load = ", "")
        if cooling_branch_fit is not None
        else "Not enough valid total cooling data points"
    )
    return (
        f"If OAT < {BALANCE_TEMP_F:g} F: Combined Load = {heating_func}; "
        f"If OAT > {BALANCE_TEMP_F:g} F: Combined Load = {cooling_func}; "
        f"If OAT = {BALANCE_TEMP_F:g} F: Combined Load = 0 by constraint."
    )


def predict_piecewise_combined_load(oat, heating_branch_fit, cooling_branch_fit) -> np.ndarray:
    """Predict combined load using heating branch below 60 F and cooling branch above 60 F."""
    oat_array = np.asarray(oat, dtype=float)
    y_pred = np.full_like(oat_array, np.nan, dtype=float)

    if heating_branch_fit is not None:
        heating_mask = oat_array < BALANCE_TEMP_F
        y_pred[heating_mask] = np.polyval(heating_branch_fit["coefficients"], oat_array[heating_mask])

    if cooling_branch_fit is not None:
        cooling_mask = oat_array > BALANCE_TEMP_F
        y_pred[cooling_mask] = np.polyval(
            cooling_branch_fit["coefficients"],
            oat_array[cooling_mask],
        )

    # Both branch regressions are constrained to pass through (60 F, 0).
    # Explicitly return zero for any hourly OAT exactly equal to 60 F.
    balance_mask = np.isclose(
        oat_array,
        BALANCE_TEMP_F,
        rtol=0.0,
        atol=1e-12,
    )
    y_pred[balance_mask] = 0.0

    return y_pred


def combined_piecewise_summary_row(
    file_path: Path,
    original_combined_fit,
    heating_branch_fit,
    cooling_branch_fit,
) -> dict:
    """Create one summary row describing the selected piecewise combined-load fallback fit."""
    row = {
        "File": file_path.name,
        "Fit": (
            "Combined Load from delivered heating/total cooling vs OAT - "
            "piecewise fallback: heating 3rd order + total cooling 2nd order"
        ),
        "Fit Method": "Two-piece combined-load fit - applied to all cases",
        "Selected for Combined Load Update": True,
        "Two-Piece Fit Applied to All Cases": True,
        "Piecewise Selection Reason": "Two-piece combined-load fit is required for all cases",
        "Function": piecewise_function_string(heating_branch_fit, cooling_branch_fit),
        "R2": np.nan,
        "Original Combined R2": original_combined_fit["r2"] if original_combined_fit is not None else np.nan,
        "R2 Threshold": COMBINED_FIT_R2_THRESHOLD,
        "Heating Branch R2": heating_branch_fit["r2"] if heating_branch_fit is not None else np.nan,
        "Total Cooling Branch R2": cooling_branch_fit["r2"] if cooling_branch_fit is not None else np.nan,
        "Heating Branch Load at 60F (kBtu)": (
            float(np.polyval(heating_branch_fit["coefficients"], BALANCE_TEMP_F))
            if heating_branch_fit is not None
            else np.nan
        ),
        "Cooling Branch Load at 60F (kBtu)": (
            float(np.polyval(cooling_branch_fit["coefficients"], BALANCE_TEMP_F))
            if cooling_branch_fit is not None
            else np.nan
        ),
        "Notes": (
            "Two-piece combined-load fitting is applied to every case. "
            "Heating branch uses Heating Delivered main > 0 and OAT < 60 F; "
            "cooling branch uses Cooling Delivered total > 0 and OAT > 60 F. "
            "Both branch regressions are constrained to equal 0 kBtu at 60 F. "
            "The original all-season 3rd-order fit is diagnostic only."
        ),
    }
    add_coefficients_to_summary_row(row, heating_branch_fit, prefix="Heating_Branch_Coefficient_power_")
    add_coefficients_to_summary_row(row, cooling_branch_fit, prefix="Total_Cooling_Branch_Coefficient_power_")
    return row

def add_fitted_line(ax, fit_result, label):
    """Add fitted curve/line to a matplotlib axis."""
    if fit_result is None:
        return
    coeffs = fit_result["coefficients"]
    x_fit = fit_result["x_fit"]
    x_line = np.linspace(np.min(x_fit), np.max(x_fit), 200)
    y_line = np.polyval(coeffs, x_line)
    ax.plot(x_line, y_line, label=label)


def save_plot(x, y, fit_result, xlabel, ylabel, title, data_label, fit_label, output_path):
    """Save one scatter plot with its fitted curve."""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(x, y, s=8, alpha=0.35, label=data_label)
    add_fitted_line(ax, fit_result, fit_label)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    plt.close(fig)


def save_combined_load_plot(
    x,
    y,
    original_combined_fit,
    use_piecewise_fallback: bool,
    heating_branch_fit,
    cooling_branch_fit,
    xlabel,
    ylabel,
    title,
    output_path,
):
    """Save combined-load plot with either the original fit or the piecewise fallback branches."""
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(x, y, s=8, alpha=0.35, label="Hourly combined-load data")

    if use_piecewise_fallback:
        add_fitted_line(
            ax,
            original_combined_fit,
            "Original all-season 3rd-order fit, diagnostic only",
        )

        if heating_branch_fit is not None:
            heating_x = np.linspace(
                np.min(heating_branch_fit["x_fit"]),
                BALANCE_TEMP_F,
                200,
            )
            heating_y = np.polyval(
                heating_branch_fit["coefficients"],
                heating_x,
            )
            ax.plot(
                heating_x,
                heating_y,
                label="Selected two-piece heating branch: 3rd-order fit, Q(60F)=0",
            )

        if cooling_branch_fit is not None:
            cooling_x = np.linspace(
                BALANCE_TEMP_F,
                np.max(cooling_branch_fit["x_fit"]),
                200,
            )
            cooling_y = np.polyval(
                cooling_branch_fit["coefficients"],
                cooling_x,
            )
            ax.plot(
                cooling_x,
                cooling_y,
                label="Selected two-piece total-cooling branch: 2nd-order fit, Q(60F)=0",
            )

        ax.scatter(
            [BALANCE_TEMP_F],
            [0.0],
            s=45,
            zorder=5,
            label="Required balance point: 60 F, 0 kBtu",
        )
    else:
        add_fitted_line(
            ax,
            original_combined_fit,
            "Selected 3rd-order polynomial fit",
        )

    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    plt.close(fig)

# This function is used to identify the closest actual hourly datapoint for diagnostics.
def nearest_point_2d(df, x_col, y_col, target_x, target_y, method="normalized"):
    """
    Locate the closest valid datapoint to [target_x, target_y].
    method="normalized": distance = sqrt(((x-target_x)/range_x)^2 + ((y-target_y)/range_y)^2)
    method="raw":        distance = sqrt((x-target_x)^2 + (y-target_y)^2)
    """
    candidates = df[[x_col, y_col]].copy()
    valid_mask = np.isfinite(candidates[x_col]) & np.isfinite(candidates[y_col])
    if not valid_mask.any():
        return None

    x = candidates.loc[valid_mask, x_col].to_numpy(dtype=float)
    y = candidates.loc[valid_mask, y_col].to_numpy(dtype=float)

    if method.lower() == "normalized":
        x_scale = np.nanmax(x) - np.nanmin(x)
        y_scale = np.nanmax(y) - np.nanmin(y)
        if x_scale == 0 or not np.isfinite(x_scale):
            x_scale = 1.0
        if y_scale == 0 or not np.isfinite(y_scale):
            y_scale = 1.0
        distance = np.sqrt(((x - target_x) / x_scale) ** 2 + ((y - target_y) / y_scale) ** 2)
    elif method.lower() == "raw":
        distance = np.sqrt((x - target_x) ** 2 + (y - target_y) ** 2)
    else:
        raise ValueError('NEAREST_POINT_METHOD must be either "normalized" or "raw".')

    # find the original index of the valid rows
    valid_indices = candidates.index[valid_mask].to_numpy()
    # find the location (index) of the minimum value in distance
    selected_position = int(np.nanargmin(distance))
    # back track the original index of the minimum distance
    selected_index = valid_indices[selected_position]

    return selected_index, float(distance[selected_position])


def design_condition_selection_rows(
    file_path,
    df,
    design_heating_oat_f,
    design_cooling_oat_f,
    design_condition_match,
    heating_design_fit,
    cooling_design_fit,
):
    """Select design heating/cooling loads from upper-envelope linear fits."""
    rows = []

    # Heating design load from upper-envelope linear function.
    if is_valid_design_oat(design_heating_oat_f):
        design_oat = float(design_heating_oat_f)

        if heating_design_fit is None:
            rows.append({
                "File": file_path.name,
                "Selection Type": "Heating design condition",
                "Design Condition Match": design_condition_match,
                "Heating Design OAT (F)": design_oat,
                "Status": "No valid upper-envelope heating fit available",
            })
        else:
            design_load = float(np.polyval(heating_design_fit["coefficients"], design_oat))
            design_load = max(0.0, design_load)

            selected_index_and_distance = nearest_point_2d(
                df,
                OAT_COL,
                "Total Heating Load from Heating Delivered main (kBtu)",
                design_oat,
                design_load,
                method=NEAREST_POINT_METHOD,
            )

            row_data = {
                "File": file_path.name,
                "Selection Type": "Heating design condition",
                "Design Load Method": "Upper-envelope linear fit",
                "Design Condition Match": design_condition_match,
                "Heating Design OAT (F)": design_oat,
                "Heating Upper-Envelope Linear Function": heating_design_fit["function"],
                "Design Total Heating Load from Upper Envelope Linear Fit (kBtu)": design_load,
                "Design Total Heating Load (kBtu)": design_load,
                "Status": "OK",
            }

            if selected_index_and_distance is not None:
                idx, distance = selected_index_and_distance
                row = df.loc[idx]
                row_data.update({
                    "Closest Actual Row Index in Processed CSV": idx,
                    "Closest Actual Datapoint Distance": distance,
                    "Closest Actual Datapoint OAT (F)": row[OAT_COL],
                    "Closest Actual Total Heating Load (kBtu)": row["Total Heating Load from Heating Delivered main (kBtu)"],
                    "Closest Actual Heating Delivered main (Btu)": row[HEATING_DELIVERED_MAIN_BTU_COL],
                })

            rows.append(row_data)

    # Cooling design load from upper-envelope linear function.
    # Sensible/latent cooling loads are still reported from the closest actual hourly datapoint
    # because the upper-envelope function only predicts total cooling load.
    if is_valid_design_oat(design_cooling_oat_f):
        design_oat = float(design_cooling_oat_f)

        if cooling_design_fit is None:
            rows.append({
                "File": file_path.name,
                "Selection Type": "Cooling design condition",
                "Design Condition Match": design_condition_match,
                "Cooling Design OAT (F)": design_oat,
                "Status": "No valid upper-envelope cooling fit available",
            })
        else:
            design_load = float(np.polyval(cooling_design_fit["coefficients"], design_oat))
            design_load = max(0.0, design_load)

            selected_index_and_distance = nearest_point_2d(
                df,
                OAT_COL,
                "Total Cooling Load from Cooling Delivered total (kBtu)",
                design_oat,
                design_load,
                method=NEAREST_POINT_METHOD,
            )

            row_data = {
                "File": file_path.name,
                "Selection Type": "Cooling design condition",
                "Design Load Method": "Upper-envelope linear fit",
                "Design Condition Match": design_condition_match,
                "Cooling Design OAT (F)": design_oat,
                "Cooling Upper-Envelope Linear Function": cooling_design_fit["function"],
                "Design Total Cooling Load from Upper Envelope Linear Fit (kBtu)": design_load,
                "Design Total Cooling Load (kBtu)": design_load,
                "Status": "OK",
            }

            if selected_index_and_distance is not None:
                idx, distance = selected_index_and_distance
                row = df.loc[idx]
                row_data.update({
                    "Closest Actual Row Index in Processed CSV": idx,
                    "Closest Actual Datapoint Distance": distance,
                    "Closest Actual Datapoint OAT (F)": row[OAT_COL],
                    "Closest Actual Total Cooling Load (kBtu)": row["Total Cooling Load from Cooling Delivered total (kBtu)"],
                    "Design Sensible Cooling Load at Closest Actual Hour (kBtu)": row["Sensible Cooling Load from Cooling Delivered sensible (kBtu)"],
                    "Design Latent Cooling Load at Closest Actual Hour (kBtu)": row["Latent Cooling Load from Delivered Energy (kBtu)"],
                    "Closest Actual Cooling Delivered total (Btu)": row[COOLING_DELIVERED_TOTAL_BTU_COL],
                    "Closest Actual Cooling Delivered sensible (Btu)": row[COOLING_DELIVERED_SENSIBLE_BTU_COL],
                    "Closest Actual Cooling Delivered latent (Btu)": row["Cooling Delivered latent calculated/available (Btu)"],
                })

            rows.append(row_data)

    return pd.DataFrame(rows)


# -----------------------------
# Main processing function
# -----------------------------
def process_one_file(
    file_path: Path,
    output_folder: Path,
    design_table: pd.DataFrame,
    building_size_sqft: int,
):
    """Process one energy simulation file and save results."""
    print(f"Processing: {file_path.name}")

    df = read_energy_file(file_path)
    df["Building Size (sqft)"] = building_size_sqft

    numeric_cols = [
        OAT_COL,
        HEATING_DELIVERED_MAIN_BTU_COL,
        COOLING_DELIVERED_SENSIBLE_BTU_COL,
        COOLING_DELIVERED_TOTAL_BTU_COL,
        COOLING_DELIVERED_LATENT_BTU_COL,
    ]
    df = clean_numeric_columns(df, numeric_cols)

    # If latent cooling column exists, use it. Otherwise calculate latent = total - sensible.
    if COOLING_DELIVERED_LATENT_BTU_COL in df.columns:
        df["Cooling Delivered latent calculated/available (Btu)"] = df[COOLING_DELIVERED_LATENT_BTU_COL]
    else:
        df["Cooling Delivered latent calculated/available (Btu)"] = (
            df[COOLING_DELIVERED_TOTAL_BTU_COL] - df[COOLING_DELIVERED_SENSIBLE_BTU_COL]
        )

    # Recalculate total cooling from sensible + latent when total cooling load is missing
    calculated_total_cooling_btu = (
        df[COOLING_DELIVERED_SENSIBLE_BTU_COL]
        + df["Cooling Delivered latent calculated/available (Btu)"]
    )

    missing_total_cooling = (
        df[COOLING_DELIVERED_TOTAL_BTU_COL].isna()
    )

    df.loc[
        missing_total_cooling,
        COOLING_DELIVERED_TOTAL_BTU_COL,
    ] = calculated_total_cooling_btu[missing_total_cooling]

    # Check whether total cooling data is missing
    remaining_missing_total = int(
    df[COOLING_DELIVERED_TOTAL_BTU_COL]
        .isna()
        .sum()
    )
    
    if remaining_missing_total > 0:
        print(
            f"  WARNING: "
            f"{remaining_missing_total} hourly total-cooling values "
            f"are still missing after sensible + latent fallback."
        )

    # Combined load profile, in kBtu
    # When OAT < 60 F: Heating Delivered main / 1000
    # When OAT >= 60 F: Cooling Delivered total / 1000
    # This now uses the same heating/cooling source columns as Net Load.
    df["Combined Load (kBtu)"] = np.where(
        df[OAT_COL] < BALANCE_TEMP_F,
        df[HEATING_DELIVERED_MAIN_BTU_COL] / BTU_TO_KBTU,
        df[COOLING_DELIVERED_TOTAL_BTU_COL] / BTU_TO_KBTU,
    )

    # Net load for design-condition selection, in kBtu.
    # When OAT < 60 F: use Heating Delivered main.
    # When OAT >= 60 F: use Cooling Delivered total.
    df["Net Load (kBtu)"] = np.where(
        df[OAT_COL] < BALANCE_TEMP_F,
        df[HEATING_DELIVERED_MAIN_BTU_COL] / BTU_TO_KBTU,
        df[COOLING_DELIVERED_TOTAL_BTU_COL] / BTU_TO_KBTU,
    )

    # Total heating load, in kBtu
    # Use ONLY Heating Delivered main.
    # If Heating Delivered main <= 0, set to N/A for fitting.
    df["Total Heating Load from Heating Delivered main (kBtu)"] = np.where(
        df[HEATING_DELIVERED_MAIN_BTU_COL] > 0,
        df[HEATING_DELIVERED_MAIN_BTU_COL] / BTU_TO_KBTU,
        np.nan,
    )

    # Total cooling load, in kBtu
    # Use ONLY Cooling Delivered total.
    # If Cooling Delivered total <= 0, set to N/A for fitting.
    df["Total Cooling Load from Cooling Delivered total (kBtu)"] = np.where(
        df[COOLING_DELIVERED_TOTAL_BTU_COL] > 0,
        df[COOLING_DELIVERED_TOTAL_BTU_COL] / BTU_TO_KBTU,
        np.nan,
    )

    # Cooling sensible and latent loads, in kBtu.
    # These are saved and used when extracting the closest cooling datapoint.
    df["Sensible Cooling Load from Cooling Delivered sensible (kBtu)"] = np.where(
        df[COOLING_DELIVERED_SENSIBLE_BTU_COL] > 0,
        df[COOLING_DELIVERED_SENSIBLE_BTU_COL] / BTU_TO_KBTU,
        np.nan,
    )
    df["Latent Cooling Load from Delivered Energy (kBtu)"] = np.where(
        df["Cooling Delivered latent calculated/available (Btu)"] > 0,
        df["Cooling Delivered latent calculated/available (Btu)"] / BTU_TO_KBTU,
        np.nan,
    )

    # Branch loads for the selected two-piece combined-load fit.
    # These are used for every case in this version.
    df["Fallback Heating Branch Load for Combined Fit (kBtu)"] = np.where(
        (df[HEATING_DELIVERED_MAIN_BTU_COL] > 0) & (df[OAT_COL] < BALANCE_TEMP_F),
        df[HEATING_DELIVERED_MAIN_BTU_COL] / BTU_TO_KBTU,
        np.nan,
    )
    df["Fallback Total Cooling Branch Load for Combined Fit (kBtu)"] = np.where(
        (df[COOLING_DELIVERED_TOTAL_BTU_COL] > 0) & (df[OAT_COL] > BALANCE_TEMP_F),
        df[COOLING_DELIVERED_TOTAL_BTU_COL] / BTU_TO_KBTU,
        np.nan,
    )

    # Prepare arrays
    oat = df[OAT_COL].to_numpy(dtype=float)
    combined_load = df["Combined Load (kBtu)"].to_numpy(dtype=float)
    total_heating_load = df["Total Heating Load from Heating Delivered main (kBtu)"].to_numpy(dtype=float)
    total_cooling_load = df["Total Cooling Load from Cooling Delivered total (kBtu)"].to_numpy(dtype=float)
    fallback_heating_branch_load = df["Fallback Heating Branch Load for Combined Fit (kBtu)"].to_numpy(dtype=float)
    fallback_total_cooling_branch_load = df[
        "Fallback Total Cooling Branch Load for Combined Fit (kBtu)"
    ].to_numpy(dtype=float)

    # Fits
    # combined_fit = fit_polynomial(oat, combined_load, order=3, y_name="Combined Load")
    original_combined_fit = fit_polynomial(
        oat,
        combined_load,
        order=3,
        y_name="Combined Load",
    )

    # Use the two-piece combined-load fit for ALL cases.
    # The all-season 3rd-order fit above is retained only as a diagnostic.
    use_piecewise_fallback = USE_TWO_PIECE_FIT_FOR_ALL_CASES

    if not use_piecewise_fallback:
        raise ValueError(
            "USE_TWO_PIECE_FIT_FOR_ALL_CASES must remain True for this version."
        )

    piecewise_selection_reason = (
        "Two-piece combined-load fit is required for all cases"
    )

    print("  Two-piece combined-load fit selected for this case.")

    # Design-condition fits: upper-envelope linear functions.
    # These functions are constrained so all valid hourly heating/cooling load points
    # are at or below the fitted line. Design loads are predicted from these functions.
    heating_fit = fit_upper_envelope_linear(
        oat,
        total_heating_load,
        y_name="Upper Envelope Total Heating Load",
    )

    cooling_fit = fit_upper_envelope_linear(
        oat,
        total_cooling_load,
        y_name="Upper Envelope Total Cooling Load",
    )

    # Two-piece branch fits for combined-load curve fitting.
    heating_branch_fit = None
    cooling_branch_fit = None
    if use_piecewise_fallback:
        heating_branch_fit = fit_polynomial_through_zero_at_x(
            oat,
            fallback_heating_branch_load,
            order=3,
            anchor_x=BALANCE_TEMP_F,
            y_name="Fallback Heating Branch Load",
        )
        cooling_branch_fit = fit_polynomial_through_zero_at_x(
            oat,
            fallback_total_cooling_branch_load,
            order=2,
            anchor_x=BALANCE_TEMP_F,
            y_name="Fallback Total Cooling Branch Load",
        )

        # QA: both selected branch fits must evaluate to essentially zero at 60 F.
        for branch_name, branch_fit in (
            ("Heating", heating_branch_fit),
            ("Cooling", cooling_branch_fit),
        ):
            if branch_fit is None:
                raise ValueError(
                    f"{branch_name} two-piece branch could not be fitted "
                    f"for {file_path.name}."
                )

            load_at_balance = float(
                np.polyval(
                    branch_fit["coefficients"],
                    BALANCE_TEMP_F,
                )
            )

            if not np.isclose(
                load_at_balance,
                0.0,
                rtol=0.0,
                atol=1e-8,
            ):
                raise ValueError(
                    f"{branch_name} two-piece branch does not pass through "
                    f"({BALANCE_TEMP_F:g} F, 0). "
                    f"Calculated load = {load_at_balance:.12g} kBtu."
                )

    # Save selected two-piece combined-load fitted values in the hourly output.
    df["Selected Combined Load Fit Method"] = (
        "Two-piece fit - applied to all cases"
    )
    df["Selected Combined Load Fitted Value (kBtu)"] = (
        predict_piecewise_combined_load(
            oat,
            heating_branch_fit,
            cooling_branch_fit,
        )
    )

    combined_fit = original_combined_fit

    # Create the outout file name and check whether the output folder exist
    base_name = file_path.stem
    output_folder.mkdir(parents=True, exist_ok=True)

    # Save processed hourly data
    hourly_output = output_folder / f"{base_name}_with_load_profiles.csv"
    df.to_csv(hourly_output, index=False)

    # Save fitting summary
    summary_rows = []

    # Keep the original all-season fit as a diagnostic row only.
    summary_rows.append(
        make_fit_summary_row(
            file_path=file_path,
            fit_name="Diagnostic original all-season load vs OAT - 3rd order polynomial",
            fit_result=original_combined_fit,
            fit_method="Single 3rd-order polynomial, diagnostic only",
            selected_for_combined_update=False,
            notes=(
                "Not selected. The two-piece combined-load fit is applied "
                "to all cases in this version."
            ),
        )
    )

    # Selected two-piece combined-load fit.
    summary_rows.append(
        combined_piecewise_summary_row(
            file_path=file_path,
            original_combined_fit=original_combined_fit,
            heating_branch_fit=heating_branch_fit,
            cooling_branch_fit=cooling_branch_fit,
        )
    )

    # Heating branch diagnostic row.
    summary_rows.append(
        make_fit_summary_row(
            file_path=file_path,
            fit_name=(
                "Two-Piece Heating Branch from Heating Delivered main "
                "vs OAT - 3rd order polynomial"
            ),
            fit_result=heating_branch_fit,
            fit_method="Selected two-piece heating branch constrained to Q(60F)=0",
            selected_for_combined_update=False,
            notes="Used in the selected two-piece fit for OAT < 60 F and constrained to 0 kBtu at 60 F.",
        )
    )

    # Total-cooling branch diagnostic row.
    summary_rows.append(
        make_fit_summary_row(
            file_path=file_path,
            fit_name=(
                "Two-Piece Total Cooling Branch from Cooling Delivered total "
                "vs OAT - 2nd order polynomial"
            ),
            fit_result=cooling_branch_fit,
            fit_method="Selected two-piece total-cooling branch constrained to Q(60F)=0",
            selected_for_combined_update=False,
            notes="Used in the selected two-piece fit for OAT > 60 F and constrained to 0 kBtu at 60 F.",
        )
    )

    # Existing design-condition fit summary rows are still saved.
    summary_rows.append(
        make_fit_summary_row(
            file_path=file_path,
            fit_name="Total Heating Load from Heating Delivered main vs OAT - upper-envelope linear",
            fit_result=heating_fit,
            fit_method="Upper-envelope linear fit for design-condition heating load",
            notes="All valid heating load points are constrained to be at or below this line.",
        )
    )

    summary_rows.append(
        make_fit_summary_row(
            file_path=file_path,
            fit_name="Total Cooling Load from Cooling Delivered total vs OAT - upper-envelope linear",
            fit_result=cooling_fit,
            fit_method="Upper-envelope linear fit for design-condition cooling load",
            notes="All valid total cooling load points are constrained to be at or below this line.",
        )
    )

    summary_df = pd.DataFrame(summary_rows)

    summary_df.insert(
        1,
        "Building Size (sqft)",
        building_size_sqft,
    )

    summary_output = (
        output_folder / f"{base_name}_fit_summary.csv"
    )

    summary_df.to_csv(
        summary_output,
        index=False,
    )

    # Save design-condition selection summary for this file
    design_heating_oat_f, design_cooling_oat_f, design_condition_match = get_design_conditions_for_file(
        file_path, design_table
    )
    # Create summary rows for design-condition regressed loads and closest actual datapoints.
    design_selection_df = design_condition_selection_rows(
        file_path=file_path,
        df=df,
        design_heating_oat_f=design_heating_oat_f,
        design_cooling_oat_f=design_cooling_oat_f,
        design_condition_match=design_condition_match,
        heating_design_fit=heating_fit,
        cooling_design_fit=cooling_fit,
    )

    if not design_selection_df.empty:
       design_selection_df.insert(
           1,
           "Building Size (sqft)",
           building_size_sqft,
       )

    if not design_selection_df.empty:
        design_selection_output = output_folder / f"{base_name}_design_condition_selection.csv"
        design_selection_df.to_csv(design_selection_output, index=False)

    # Save plots
    save_combined_load_plot(
        oat,
        combined_load,
        original_combined_fit,
        use_piecewise_fallback,
        heating_branch_fit,
        cooling_branch_fit,
        xlabel="Outdoor Drybulb Temperature (F)",
        ylabel="Combined Load (kBtu)",
        title=f"Combined Load vs OAT: {base_name}",
        output_path=output_folder / f"{base_name}_combined_load_fit.png",
     )

    save_plot(
        oat,
        total_heating_load,
        heating_fit,
        xlabel="Outdoor Drybulb Temperature (F)",
        ylabel="Total Heating Load from Heating Delivered main (kBtu)",
        title=f"Total Heating Load vs OAT with Upper-Envelope Fit: {base_name}",
        data_label="Heating Delivered main > 0 data",
        fit_label="Upper-envelope linear fit",
        output_path=output_folder / f"{base_name}_total_heating_load_fit.png",
    )

    save_plot(
        oat,
        total_cooling_load,
        cooling_fit,
        xlabel="Outdoor Drybulb Temperature (F)",
        ylabel="Total Cooling Load from Cooling Delivered total (kBtu)",
        title=f"Total Cooling Load vs OAT with Upper-Envelope Fit: {base_name}",
        data_label="Cooling Delivered total > 0 data",
        fit_label="Upper-envelope linear fit",
        output_path=output_folder / f"{base_name}_total_cooling_load_fit.png",
    )

    return summary_df, design_selection_df


# -----------------------------
# Main program
# -----------------------------
def main():

    # ---------------------------------------------------------
    # 1. Read design-condition table
    # ---------------------------------------------------------
    design_table = read_design_condition_table()

    if not design_table.empty:
        source_file = (
            design_table["Source Design Condition File"].iloc[0]
            if "Source Design Condition File" in design_table.columns
            else "design condition table"
        )

        print(
            f"Design condition table loaded from: "
            f"{source_file}"
        )

    else:
        print(
            "No location-specific design conditions found. "
            "Fits and plots will still be created."
        )


    # ---------------------------------------------------------
    # 2. Collect results across all building sizes
    # ---------------------------------------------------------
    all_size_summaries = []
    all_size_design_selections = []


    # ---------------------------------------------------------
    # 3. Process each building size
    # ---------------------------------------------------------
    for building_size_sqft, input_folder in BUILDING_SIZE_FOLDERS.items():

        print("\n" + "=" * 80)
        print(
            f"PROCESSING BUILDING SIZE: "
            f"{building_size_sqft} sqft"
        )
        print("=" * 80)

        print(f"Input folder: {input_folder}")

        if not input_folder.exists():
            print(
                f"WARNING: {input_folder} does not exist. "
                f"Skipping {building_size_sqft} sqft."
            )
            continue


        # Each size has its own Load_Fit_Results folder
        output_folder = (
            input_folder / "Load_Fit_Results"
        )

        print(f"Output folder: {output_folder}")


        # Find simulation files
        files = find_input_files(input_folder)

        if not files:
            print(
                f"WARNING: No simulation files found "
                f"for {building_size_sqft} sqft."
            )
            continue

        print(
            f"Found {len(files)} simulation files "
            f"for {building_size_sqft} sqft."
        )


        # Results for current building size
        size_summaries = []
        size_design_selections = []


        # -----------------------------------------------------
        # Process each location/vintage
        # -----------------------------------------------------
        for file_path in files:

            try:

                summary_df, design_selection_df = (
                    process_one_file(
                        file_path=file_path,
                        output_folder=output_folder,
                        design_table=design_table,
                        building_size_sqft=building_size_sqft,
                    )
                )

                size_summaries.append(summary_df)
                all_size_summaries.append(summary_df)

                if not design_selection_df.empty:

                    size_design_selections.append(
                        design_selection_df
                    )

                    all_size_design_selections.append(
                        design_selection_df
                    )

            except Exception as e:

                print(
                    f"ERROR processing "
                    f"{file_path.name}: {e}"
                )


        # -----------------------------------------------------
        # Save fitting summary for current size
        # -----------------------------------------------------
        if size_summaries:

            size_summary_df = pd.concat(
                size_summaries,
                ignore_index=True,
            )

            size_summary_output = (
                output_folder
                / "all_files_fit_summary.csv"
            )

            size_summary_df.to_csv(
                size_summary_output,
                index=False,
            )

            print(
                f"\n{building_size_sqft} sqft "
                f"fitting summary saved to: "
                f"{size_summary_output}"
            )


        # -----------------------------------------------------
        # Save design selections for current size
        # -----------------------------------------------------
        if size_design_selections:

            size_design_selection_df = pd.concat(
                size_design_selections,
                ignore_index=True,
            )

            size_design_selection_output = (
                output_folder
                / "all_files_design_condition_selection.csv"
            )

            size_design_selection_df.to_csv(
                size_design_selection_output,
                index=False,
            )

            print(
                f"{building_size_sqft} sqft "
                f"design-condition selections saved to: "
                f"{size_design_selection_output}"
            )


    # ---------------------------------------------------------
    # 4. Save combined results for ALL building sizes
    # ---------------------------------------------------------
    ALL_SIZE_OUTPUT_FOLDER.mkdir(
        parents=True,
        exist_ok=True,
    )


    if all_size_summaries:

        all_summary_df = pd.concat(
            all_size_summaries,
            ignore_index=True,
        )

        all_summary_output = (
            ALL_SIZE_OUTPUT_FOLDER
            / "all_files_fit_summary.csv"
        )

        all_summary_df.to_csv(
            all_summary_output,
            index=False,
        )

        print(
            "\nCombined fitting summary saved to: "
            f"{all_summary_output}"
        )


    if all_size_design_selections:

        all_design_selection_df = pd.concat(
            all_size_design_selections,
            ignore_index=True,
        )

        all_design_selection_output = (
            ALL_SIZE_OUTPUT_FOLDER
            / "all_files_design_condition_selection.csv"
        )

        all_design_selection_df.to_csv(
            all_design_selection_output,
            index=False,
        )

        print(
            "Combined design-condition selections "
            f"saved to: {all_design_selection_output}"
        )

if __name__ == "__main__":
    main()
