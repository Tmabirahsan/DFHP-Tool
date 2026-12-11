"""Plot the two kinds of script 3 fits on one chart for one case.

Curve A = two-piece load curve (heating 3rd order, cooling 2nd order, both 0 at 60 F).
          Script 4 uses it to build the hourly loads for the simulation.
Curve B = upper-envelope straight lines (every hourly point is at or below them).
          Script 5 uses them, at the design OATs, to size the equipment.

Reads only; it writes one PNG into the "my_plots" folder next to this script.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# -----------------------------------------------------------------------------
# Settings: which case to plot
# -----------------------------------------------------------------------------
SCRIPT_FOLDER = Path(__file__).resolve().parent
WORKBOOK_NAME = "Chicago,IL-1800sqft_1980 RD.xlsx"
SIZE_FOLDER = "1800sqft"

WORKBOOK_PATH = SCRIPT_FOLDER / "Energy Simulation" / SIZE_FOLDER / WORKBOOK_NAME
FIT_SUMMARY_PATH = SCRIPT_FOLDER / "Energy Simulation" / "Load_Fit_Results_All_Sizes" / "all_files_fit_summary.csv"
DESIGN_PATH = SCRIPT_FOLDER / "Energy Simulation" / "Load_Fit_Results_All_Sizes" / "all_files_design_condition_selection.csv"
OUTPUT_FOLDER = SCRIPT_FOLDER / "my_plots"

# Column names in the BEopt workbook ("Plot Data" sheet)
OAT_COL = "My Design - Weather: Outdoor Drybulb (F)"
HEAT_COL = "My Design - Delivered Energy: Heating Delivered (main) (Btu)"
COOL_SENS_COL = "My Design - Delivered Energy: Cooling Delivered (sensible) (Btu)"
COOL_LAT_COL = "My Design - Delivered Energy: Cooling Delivered (latent) (Btu)"

BALANCE_TEMP_F = 60.0


# -----------------------------------------------------------------------------
# Helper functions
# -----------------------------------------------------------------------------
def read_coefficients(row, prefix, highest_power):
    """Read polynomial coefficients from a summary row, highest power first.

    Example: prefix 'Heating_Branch_Coefficient_power_', highest_power 3
    returns [c3, c2, c1, c0], ready for np.polyval.
    """
    coefficients = []
    power = highest_power
    while power >= 0:
        column_name = prefix + str(power)
        value = float(row[column_name])
        coefficients.append(value)
        power = power - 1
    return coefficients


def find_one_row(table, file_name, column, text):
    """Return the single row for this file whose `column` contains `text`."""
    # Keep rows for this workbook only
    same_file = table["File"] == file_name
    # Keep rows whose column contains the text we look for
    has_text = table[column].astype(str).str.contains(text, case=False, regex=False)
    matches = table[same_file & has_text]
    if len(matches) != 1:
        raise ValueError("Expected 1 row with '" + text + "' for " + file_name + ", found " + str(len(matches)))
    return matches.iloc[0]


# -----------------------------------------------------------------------------
# 1. Read the hourly BEopt data
# -----------------------------------------------------------------------------
print("Reading", WORKBOOK_PATH.name)
hourly = pd.read_excel(WORKBOOK_PATH, sheet_name="Plot Data")

# Pull out the columns as plain numpy arrays
oat = pd.to_numeric(hourly[OAT_COL], errors="coerce").to_numpy(dtype=float)
heating_btu = pd.to_numeric(hourly[HEAT_COL], errors="coerce").to_numpy(dtype=float)
cool_sensible_btu = pd.to_numeric(hourly[COOL_SENS_COL], errors="coerce").to_numpy(dtype=float)
cool_latent_btu = pd.to_numeric(hourly[COOL_LAT_COL], errors="coerce").to_numpy(dtype=float)

# Convert Btu (per hour) to kBtu
heating_kbtu = heating_btu / 1000.0
# Total cooling = sensible + latent (same as the workbook's Total Cooling column)
cooling_kbtu = (cool_sensible_btu + cool_latent_btu) / 1000.0

# Same point selection as script 3: heating > 0 below 60 F, cooling > 0 above 60 F
heating_points = (heating_kbtu > 0) & (oat < BALANCE_TEMP_F)
cooling_points = (cooling_kbtu > 0) & (oat > BALANCE_TEMP_F)
# Hours with no load at all (these are left out of the fits)
no_load_points = (heating_kbtu <= 0) & (cooling_kbtu <= 0)

print("  Hours with heating load:", int(heating_points.sum()))
print("  Hours with cooling load:", int(cooling_points.sum()))
print("  Hours with no load:     ", int(no_load_points.sum()))

# -----------------------------------------------------------------------------
# 2. Read the fitted equations that script 3 saved
# -----------------------------------------------------------------------------
fit_summary = pd.read_csv(FIT_SUMMARY_PATH)

# Curve A: the two-piece row holds both branches
two_piece_row = find_one_row(fit_summary, WORKBOOK_NAME, "Fit", "piecewise")
curve_a_heating = read_coefficients(two_piece_row, "Heating_Branch_Coefficient_power_", 3)
curve_a_cooling = read_coefficients(two_piece_row, "Total_Cooling_Branch_Coefficient_power_", 2)

# Curve B: one row per upper-envelope line, slope and intercept
heating_envelope_row = find_one_row(fit_summary, WORKBOOK_NAME, "Fit", "Total Heating Load from Heating Delivered main vs OAT - upper-envelope")
cooling_envelope_row = find_one_row(fit_summary, WORKBOOK_NAME, "Fit", "Total Cooling Load from Cooling Delivered total vs OAT - upper-envelope")
curve_b_heating = read_coefficients(heating_envelope_row, "Coefficient_power_", 1)
curve_b_cooling = read_coefficients(cooling_envelope_row, "Coefficient_power_", 1)

# -----------------------------------------------------------------------------
# 3. Read the design OATs and design loads
# -----------------------------------------------------------------------------
design_table = pd.read_csv(DESIGN_PATH)
heating_design_row = find_one_row(design_table, WORKBOOK_NAME, "Selection Type", "Heating design")
cooling_design_row = find_one_row(design_table, WORKBOOK_NAME, "Selection Type", "Cooling design")

heating_design_oat = float(heating_design_row["Heating Design OAT (F)"])
cooling_design_oat = float(cooling_design_row["Cooling Design OAT (F)"])
heating_design_load = float(heating_design_row["Design Total Heating Load (kBtu)"])
cooling_design_load = float(cooling_design_row["Design Total Cooling Load (kBtu)"])

# What curve A (the hourly-simulation curve) gives at the same design OATs
curve_a_at_heating_design = float(np.polyval(curve_a_heating, heating_design_oat))
curve_a_at_cooling_design = float(np.polyval(curve_a_cooling, cooling_design_oat))

print("")
print("Heating design OAT", heating_design_oat, "F")
print("  Design load (curve B, used for sizing):     ", round(heating_design_load, 2), "kBtu/h")
print("  Curve A at same OAT (used in simulation):   ", round(curve_a_at_heating_design, 2), "kBtu/h")
print("Cooling design OAT", cooling_design_oat, "F")
print("  Design load (curve B, used for sizing):     ", round(cooling_design_load, 2), "kBtu/h")
print("  Curve A at same OAT (used in simulation):   ", round(curve_a_at_cooling_design, 2), "kBtu/h")

# -----------------------------------------------------------------------------
# 4. Build x/y points for drawing each curve
# -----------------------------------------------------------------------------
lowest_oat = float(np.nanmin(oat))
highest_oat = float(np.nanmax(oat))

# Heating side runs from the coldest hour up to 60 F
heating_x = np.linspace(min(lowest_oat, heating_design_oat), BALANCE_TEMP_F, 200)
# Cooling side runs from 60 F up to the hottest hour
cooling_x = np.linspace(BALANCE_TEMP_F, max(highest_oat, cooling_design_oat), 200)

curve_a_heating_y = np.polyval(curve_a_heating, heating_x)
curve_a_cooling_y = np.polyval(curve_a_cooling, cooling_x)
curve_b_heating_y = np.polyval(curve_b_heating, heating_x)
curve_b_cooling_y = np.polyval(curve_b_cooling, cooling_x)

# -----------------------------------------------------------------------------
# 5. Draw the chart
# -----------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 6.5))

# Hourly BEopt points
ax.scatter(oat[no_load_points], np.zeros(int(no_load_points.sum())), s=4, color="lightgrey", label="Hours with no load (left out of fits)")
ax.scatter(oat[heating_points], heating_kbtu[heating_points], s=5, alpha=0.35, color="tab:red", label="Hourly heating delivered")
ax.scatter(oat[cooling_points], cooling_kbtu[cooling_points], s=5, alpha=0.35, color="tab:blue", label="Hourly total cooling delivered")

# Curve A: solid lines
ax.plot(heating_x, curve_a_heating_y, color="darkred", linewidth=2, label="Curve A heating (3rd order) -> script 4 hourly loads")
ax.plot(cooling_x, curve_a_cooling_y, color="navy", linewidth=2, label="Curve A cooling (2nd order) -> script 4 hourly loads")

# Curve B: dashed lines
ax.plot(heating_x, curve_b_heating_y, color="darkred", linestyle="--", linewidth=1.5, label="Curve B heating ceiling -> script 5 sizing")
ax.plot(cooling_x, curve_b_cooling_y, color="navy", linestyle="--", linewidth=1.5, label="Curve B cooling ceiling -> script 5 sizing")

# Design OATs as vertical lines
ax.axvline(heating_design_oat, color="grey", linestyle=":", linewidth=1)
ax.axvline(cooling_design_oat, color="grey", linestyle=":", linewidth=1)

# Design loads (curve B) as black stars
ax.scatter([heating_design_oat, cooling_design_oat], [heating_design_load, cooling_design_load], marker="*", s=220, color="black", zorder=6, label="Design load used for sizing (curve B)")
# Curve A at the design OATs as open circles
ax.scatter([heating_design_oat, cooling_design_oat], [curve_a_at_heating_design, curve_a_at_cooling_design], marker="o", s=90, facecolors="none", edgecolors="black", linewidths=1.5, zorder=6, label="Curve A at design OAT")

# 60 F balance point
ax.scatter([BALANCE_TEMP_F], [0.0], marker="D", s=50, color="green", zorder=6, label="Balance point 60 F, 0 load")

# Text labels next to the design points
heating_text = "Heating design " + str(heating_design_oat) + " F\nB: " + str(round(heating_design_load, 1)) + "  A: " + str(round(curve_a_at_heating_design, 1)) + " kBtu/h"
cooling_text = "Cooling design " + str(cooling_design_oat) + " F\nB: " + str(round(cooling_design_load, 1)) + "  A: " + str(round(curve_a_at_cooling_design, 1)) + " kBtu/h"
ax.annotate(heating_text, (heating_design_oat, heating_design_load), xytext=(10, 10), textcoords="offset points", fontsize=9)
ax.annotate(cooling_text, (cooling_design_oat, cooling_design_load), xytext=(-150, 15), textcoords="offset points", fontsize=9)

# Axis labels, title, legend
ax.set_xlabel("Outdoor dry-bulb temperature from BEopt (F)")
ax.set_ylabel("Load (kBtu/h)")
ax.set_title("Script 3 fits: " + WORKBOOK_NAME)
ax.grid(True, alpha=0.3)
ax.legend(fontsize=8, loc="upper center")
fig.tight_layout()

# -----------------------------------------------------------------------------
# 6. Save and show
# -----------------------------------------------------------------------------
OUTPUT_FOLDER.mkdir(exist_ok=True)
output_path = OUTPUT_FOLDER / (WORKBOOK_PATH.stem + "_fits_A_and_B.png")
fig.savefig(output_path, dpi=200)
print("")
print("Saved:", output_path)
plt.show()
