# Created by Meng Kong for Project 23433 on 05/01/2026
# How to use this code:
# 1. Add/update site items in site_configurations_ph2.csv.
# 2. Each site row includes site_name, equipment sizing, and total installed-cost columns.
#    The hybrid/reference furnace is selected globally in this script with BASELINE_AFUE = 80, 90, or 95;
#    all three furnace-only cases remain in final comparisons, and baseline_system is not read from site_configurations_ph2.csv.
#    Strategy installed costs are assembled in this script from the furnace/AC/HP total-cost columns rather than
#    being entered as incremental costs relative to a baseline system.
# 3. (For comparison with Phase I results) Revise the Phase 1 spreadsheet: 
#   3.1 Column AJ: "=IF(E8>0,IF(AF8<E8,2,1),0)" --> "=IF(E8>0,IF(AH8<E8,2,1),0)" (baseline = 95% furnace); 
#   "=IF(E8>0,IF(AF8<E8,2,1),0)" --> "=IF(E8>0,IF(AH8<E8,2,1),0)" (baseline = 80% furnace)
#   3.2 Column AO: "=IF(AJ8=2,(E8-AF8)/3.413,0)" --> "=IF(AJ8=2,(E8-AH8)/3.413,0)" (baseline = 95% furnace);
#   "=IF(AJ8=2,(E8-AF8)/3.413,0)" --> "=IF(AJ8=2,(E8-AH8)/3.413,0)" (baseline = 80% furnace)
#   3.3 Column BT: "=IF($E8=0,0,IF(AS8=0,BI8,IF(BH8>BN8,BO8,BI8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BI8,IF(AS8=2,BI8,IF(BH8>BN8,BO8,BI8))))" (baseline = 95% furnace);
#   "=IF($E8=0,0,IF(AS8=0,BE8,IF(BD8>BN8,BO8,BE8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BE8,IF(AS8=2,BE8,IF(BD8>BN8,BO8,BE8))))" (baseline = 80% furnace)
#   3.4 Column BV: "=IF($E8=0,0,IF(AS8=0,BI8,IF(BI8>BO8,BO8,BI8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BI8,IF(AS8=2,BI8,IF(BI8>BO8,BO8,BI8))))" (baseline = 95% furnace);
#   "=IF($E8=0,0,IF(AS8=0,BE8,IF(BE8>BO8,BO8,BE8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BE8,IF(AS8=2,BE8,IF(BE8>BO8,BO8,BE8))))" (baseline = 80% furnace)
#   3.5 Column CH: "=IF($E8=0,0,IF(AS8=0,BH8,IF(BH8>BN8,BN8,BH8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BH8,IF(AS8=2,BH8,IF(BH8>BN8,BN8,BH8))))" (baseline = 95% furnace);
#   "=IF($E8=0,0,IF(AS8=0,BD8,IF(BD8>BN8,BN8,BD8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BD8,IF(AS8=2,BD8,IF(BD8>BN8,BN8,BD8))))" (baseline = 80% furnace)
#   3.6 Column CJ: "=IF($E8=0,0,IF(AS8=0,BH8,IF(BI8>BO8,BN8,BH8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BH8,IF(AS8=2,BH8,IF(BI8>BO8,BN8,BH8))))" (baseline = 95% furnace);
#   "=IF($E8=0,0,IF(AS8=0,BD8,IF(BE8>BO8,BN8,BD8)))" --> 
#   "=IF($E8=0,0,IF(AS8=0,BD8,IF(AS8=2,BD8,IF(BE8>BO8,BN8,BD8))))" (baseline = 80% furnace)
#   3.7 In Tab "Energy Factors", change the first column into integers series [1,2,3,...], 
#   and the second column into (first column - 1)*5/60 to avoid roundup error.
# 4. Create the input_file in the Site_Input foler: copy the the Column [OAT | ... | SC, MBH] from 
# the Phase I spreadsheet to the input_file (make sure to keep more decimal point in OAT)
# 5. Create the Energy_factor_file in the Site_Input foler: copy the the Column [Hour | ... | Gas (lbs/MMBtu)] from 
# the Phase I spreadsheet to the input_file (make sure to keep more decimal point in Hour and note that the hour column does
# not have column name "Hour")

# Modified by Meng Kong on 06/16/2026 to reorganize hybrid heat-pump modeling script for Project 23433 and add cooling 
# calculation of the AC (baseline with furnace heating), ASHP, and ccASHP
# 1. Reorganize the code into reusable functions so future cooling-energy calculations can be added without duplicating 
# the same blocks for every strategy.
# 2. To use the updated input load and OAT conditions, the Input_Root was changed from "Site_Input" folder to 
# "Updated_Input_Files" folder.
# 3. Moved the site configurations to a separate CSV file and update the size of CS HP and ccASHP.
# 4. Add AC cooling for all furnaces strategies.
# 5. Add CS HP cooling for all HYB 1 strategies.
# 6. Add HS HP cooling for the 9 HSPF ASHP strategy
# 7. Add ccASHP cooling for the ccASHP strategy and all the HYB strategies.
# 8. Update the defrost calculation algorithm of the ccASHP.
# 9. Save the output to "Batch_Results_Phase 2" folder.

# Modified by Meng Kong on 06/26/2026 to add heating strategies for the heating-sized HP + furnace hybrid.
# Current standardized naming (9/24/2026): this family is HYB2 regardless of whether the selected baseline furnace is AFUE-80%, AFUE-90%, or AFUE-95%.
# 1. HYB2 Smart Control-Cost: When HS HP is not enough, run furnace. Otherwise run the lower-cost one between 
# the selected baseline furnace and HS HP. Always use HS HP for cooling. 
# 2. HYB2 Smart Control-Emission: When HS HP is not enough, run furnace. Otherwise run the lower-emission one 
# between the selected baseline furnace and HS HP. Always use HS HP for cooling. 
# 3. HYB2 Switchover-30°F: When OAT>30 and HS HP can meet load, run HS HP; otherwise run baseline furnace. Always use HS HP for cooling.
# 4. HYB2 Switchover-35°F: When OAT>35 and HS HP can meet load, run HS HP; otherwise run baseline furnace. Always use HS HP for cooling.
# 5. HYB2 Switchover-40°F: When OAT>40 and HS HP can meet load, run HS HP; otherwise run baseline furnace. Always use HS HP for cooling.
# 6. HYB2 Switchover-45°F: When OAT>45 and HS HP can meet load, run HS HP; otherwise run baseline furnace. Always use HS HP for cooling.

# Modified by Meng Kong on 7/18/2026 to 
# 1. Change the input cooling load column from "Sensible SC, MBH" to "SC_MBH".
# 2. Change the way AC cooling is calculated: 
#   2.1. PLR will be determined by SC, MBH (total load) and total capacity. So update the iterative method to calculate 
#   part-load ratio. 
#   2.2. Change the Total cooling provided to be calculated by = IF(PLR>=1, Temperated derated total capacity-fan power, SC MBH)
#   2.3. keep the PLR between 0 and 1.
# 3. Change the way CS HP cooling is calculated:
#   3.1. PLR will be determined by SC, MBH (total load) and total capacity, = IF(SC > 0, MIN(1, SC/temperature derate total 
#   cooling capacity),0) 
#   3.2. Change the Total cooling provided to be calculated by = IF(PLR=1, temperature derate total cooling capacity, SC MBH)
# 4. Change the way HS HP cooling is calculated:
#   4.1. PLR will be determined by SC, MBH (total load) and total capacity, = IF(SC > 0, MIN(1, SC/temperature derate total 
#   cooling capacity),0) 
#   4.2. Change the Total cooling provided to be calculated by = IF(PLR=1, temperature derate total cooling capacity, SC MBH)
# 5. Change the way ccASHP cooling is calculated:
#   5.1. Change all the sensible cooling capacity in the ccASHP VRF to total cooling capacity. 
#   5.2. Change the ccASHP PL =IF(SC>0,IF(ccASHP VRF=0.2,SC/total cooling capacity,1),0) 
#   5.3. Calculate total cooling provided as =IF(SC<total cooling capacity,SC,total cooling capacity) 
#   5.4. Calculate ccASHP power as =IF(SC>0,(total cooling provided/3.413)/COP,0)
# 6. Add another method for AC cooling using the OEM data.
#   6.1. Step A. calculate temperature derate total cooling capacity =IF (SC>0, -0.000026*OATdb^2+0.000027*OATdb+1.157872, 0)*Capacity_AC  
#   6.2. Step B. calculate sensible cooling capacity =IF(SC>0, -0.000011*OATdb^2-0.000034*OATdb+0.780992, 0)*Capacity_AC
#   6.3. Step C. calculate AC power rate =IF(SC>0, 0.000268*OATdb^2-0.014029*OATdb+2.486161,0)*Capacity_AC/48
#   6.4. Step D. calculate steady-state EER = IF(SC>0, Step A/Step C,0) 
#   6.5. Step E. calculate steady-state EIR = IF(SC>0, Step C/Step A,0) 
#   6.6. Step F. calculate PLR = IF(SC>0, MIN(1,SC/Step A),0) 
#   6.7. Step G. calculate derate factor = IF(SC>0, IF(Step F<0.5,1.81*Step F^3-3.59*Step F^2+2.37*Step F+0.406,0.0844*Step F+0.8732),0) 
#   6.8. Step H. calculate adj. EER = IF(SC>0,Step D*Step G,0) 
#   6.9. Step I. calculate total cooling provided = IF(Step F=1, Step A, SC)  
#   6.10. Step J. calculate AC power = IF(SC>0, Step I/Step H, 0) 
#
# Modified by Meng Kong on 7/23/2026 to
# 1. Update the peak electricity demand. The current peak electricity demand is calculated based on the hourly total electricity 
# use. However, the backup heater is step-change and on/off control (for example, when the backup heat needed for this hour is 
# between 0 and 5kWh, the peak demand is 5kW; when the backup heat for this hour is between 5kWh and 10kWh, the peak demand is 
# 10kW; when the backup heat needed for this hour is between 10kWh and 15kWh, the peak demand is 15kW; and when the backup heat 
# for this hour is between 15kWh and 20kWh, the peak demand is 20kW. 20kW is the maximum. Please update the logic of peak 
# electricity calculation demand to consider this step change of the electric heater for HS_HP and ccASHP (5W, 10kW, 15kW, or 
# 20kW)
# 2. Update how the total cooling capacity is calculated for ccASHP: the current total cooling capacity is calculated using 
# total_cap =(-0.0000268 * df["OAT_F"] ** 2 + 0.000923 * df["OAT_F"] + 1.1)*ccASHP_capacity. Please change it to total_cap 
# =(-0.0000246 * df["OAT_F"] ** 2 + 0.000846 * df["OAT_F"] + 1)*ccASHP_capacity.
# 3. Plot the peak electricity demand for just heating
# 4. Changed the CCASHP_HEATING_CAPACITY_MULTIPLIER from 1.151515 to 1.0.
#
# Modified by Meng Kong on 8/4/2026 to plot the max (hourly space cooling load/hourly cooling capacity) for AC, CS HP, HS HP 
# and ccASHP for each location and vintage year.
# 
# Note by Meng Kong on 8/14/2026 to manually change the size of CS_HP and AC (in site_configurations_ph2.csv) for Bend_1980, 
# Chicago_1980, Minneapolis_1980, Toronto_1980, and Vancouver_1980 to make sure the max cooling/capacity is lower than 1.
# 
# Modified by Meng Kong on 8/14/2026 to update how the backup heat energy consumption and peak demand of the HS_HP is calculated:
# when backup heat is needed, the heat pump will be off and the backup heater will take care of the heating load alone. 
# The energy consumption will be only for the backup electrical heater (the amount equals to the heating load) and the peak 
# heating demand will be stage electric heating demand (5, 10, 15, or 20 kW).
#
# Modified by Meng Kong on 9/21/2026 to update hybrid switchover-temperature cases:
# 1. Remove the 10°F switchover case for the ccASHP + furnace hybrid strategy.
# 2. Add 35°F and 45°F switchover cases for the CS HP + furnace hybrid strategy.
# 3. Add a 35°F switchover case for the ccASHP + furnace hybrid strategy.
#
# Modified by Meng Kong on 9/22/2026 to update installed-cost calculations:
# 1. Read total installed equipment costs from site_configurations_ph2.csv instead of legacy incremental-cost entries.
# 2. Furnace-only strategies use furnace + central AC installed cost.
# 3. Hybrid strategies use the selected baseline furnace + the applicable CS HP, HS HP, or ccASHP installed cost.
# 4. Standalone 9 HSPF ASHP and 10.5 HSPF ccASHP use the HP installed cost only.
# 5. Add COP King and Mild Master variable-capacity HP energy models and the same standalone/hybrid strategy set used for ccASHP.
# 6. Their heating/cooling COP is interpolated from user-supplied min/max-capacity COP tables; low-load cycling uses Cd = 0.25.
#
# Modified by Meng Kong on 9/23/2026 to standardize hybrid strategy names independent of baseline AFUE:
# 1. HYB1 = CS HP + furnace.
# 2. HYB2 = HS HP + furnace.
# 3. HYB3 = ccASHP + furnace.
# 4. HYB4 = COP King + furnace.
# 5. HYB5 = Mild Master + furnace.
# 6. AFUE-80%, AFUE-90%, and AFUE-95% furnace-only cases are all retained in strategy outputs for comparison.
# BASELINE_AFUE selects the furnace paired with HYB1-HYB5 and the reference furnace used for baseline-difference/LCC metrics.
# The HYB1-HYB5 names remain unchanged when the selected baseline furnace changes.
#
# Modified by Meng Kong on 9/24/2026 to simplify baseline selection and multi-size summaries:
# 1. Select the hybrid/reference baseline furnace globally in this script with BASELINE_AFUE = 80, 90, or 95. The model no 
# longer reads baseline_system from site_configurations_ph2.csv. 
#
# Modified by Meng Kong on 9/28/2026 to update COP King / Mild Master cycling treatment:
# 1. Replace the linear Cd=0.25 cycling COP derate below minimum capacity with a normalized ccASHP-like nonlinear low-load COP 
# derate curve.
# 2. For cycling hours, map Load/CapMin to the ccASHP 0-0.2 low-load region:
#       equivalent_cc_plr = 0.2 * (Load / CapMin)
# and normalize the curve so the derate factor equals 1.0 at Load = CapMin.
# 3. Update the defrost runtime factor (RTF) to follow the same method of ccASHP:
#       if Load < CapMin: RTF = Load / CapMax
#       if Load >= CapMin and CapMax > 0: RTF = 1.0
# RTF is used for frost-risk / defrost accumulation.
#
# Modified by Meng Kong on 9/28/2026 to update all fixed-switchover-temperature controls:
# 1. First check whether the applicable HP can meet the full hourly heating load.
# 2. If HP capacity is insufficient, use the selected baseline furnace regardless of OAT.
# 3. If HP capacity is sufficient, use the fixed OAT switchover setpoint:
#       OAT > switchover temperature  -> use HP
#       OAT <= switchover temperature -> use furnace
#
# Model changes from 12/11/2026 onward are logged in CHANGELOG.md (C01, C02, ...). C12 replaces the 9/28/2026
# COP King / Mild Master cycling derate and frost-risk defrost described above.



from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Mapping
import re
import matplotlib
matplotlib.use("Agg")  # Use non-interactive backend; save figures without opening a Tk window.
import matplotlib.pyplot as plt
plt.ioff()
from matplotlib.ticker import StrMethodFormatter
import numpy as np
import pandas as pd


# =============================================================================
# User controls
# =============================================================================
SAVE_OUTPUTS = True
PLOT_OUTPUTS = True
PLOT_DPI = 150       # Use 300 for publication-quality figures, but 150 is much faster for batch runs.

# Reference/hybrid furnace AFUE used for ALL sites in this run.
# Supported values: 80, 90, or 95.
# All three furnace-only cases remain in the final comparison. This setting only
# selects (1) the furnace used in HYB1-HYB5 and (2) the reference baseline for
# difference, incremental-cost, and life-cycle-cost metrics.
BASELINE_AFUE = 95

# Updated input folder for Phase 1
INPUT_ROOT = Path("Updated_Input_Files")
# INPUT_ROOT = Path("Site_Input")  # original input folder for Phase 1
# Updated output folder for Phase 2
OUTPUT_ROOT = Path("Batch_Results_Phase 2")
# OUTPUT_ROOT = Path("Batch_Results")  # original input folder for Phase 1
# Cross-site summary outputs for the maximum hourly cooling load/capacity ratio.
MAX_COOLING_RATIO_SUMMARY_CSV = OUTPUT_ROOT / "Max_Cooling_Load_to_Capacity_Ratio_by_Site.csv"
MAX_COOLING_RATIO_SUMMARY_PNG = OUTPUT_ROOT / "Max_Cooling_Load_to_Capacity_Ratio_by_Site.png"

ANALYSIS_PERIOD_YEARS = 15
LBS_TO_TON = 0.0005
KWH_TO_KBTU = 3.413
BACKUP_HEATER_STEP_KW = 5.0
BACKUP_HEATER_MAX_KW = 20.0
CCASHP_HEATING_CAPACITY_MULTIPLIER = 1.0 # the nomimal heating and cooling capacity of ccASHP is the same

# COP King / Mild Master variable-capacity model assumptions.
VARIABLE_HP_HEATING_COP_OAT_F = np.array([-25.0, -10.0, -3.0, 5.0, 17.0, 34.0, 47.0, 54.0])
VARIABLE_HP_COOLING_COP_OAT_F = np.array([77.0, 82.0, 95.0, 104.0, 113.0])

VARIABLE_CAPACITY_HP_SPECS = {
    "COPKing": {
        "display_name": "COP King",
        "size_col": "COPKing_sz",
        "heating_max_capacity_coeffs": (-0.000021525, 0.013373, 0.50922),
        "heating_min_capacity_coeffs": (0.00001207, 0.0040049, 0.16342),
        "cooling_max_capacity_coeffs": (-0.00030096, 0.045853, -0.63028),
        "cooling_min_capacity_coeffs": (-0.00014127, 0.022768, -0.55235),
        "heating_cop_at_max_capacity": np.array([1.00, 1.52, 2.25, 2.52, 2.80, 3.24, 3.53, 3.53]),
        "heating_cop_at_min_capacity": np.array([1.00, 1.48, 2.16, 3.00, 3.27, 4.55, 5.41, 5.41]),
        "cooling_cop_at_max_capacity": np.array([5.36, 4.84, 3.88, 3.14, 1.50]),
        "cooling_cop_at_min_capacity": np.array([7.39, 6.79, 5.43, 4.75, 1.50]),
    },
    "MildMaster": {
        "display_name": "Mild Master",
        "size_col": "MildMaster_sz",
        "heating_max_capacity_coeffs": (-0.00010239, 0.014795, 0.44288),
        "heating_min_capacity_coeffs": (0.0000068591, -0.00061856, 0.010978, 0.42279),
        "cooling_max_capacity_coeffs": (-0.00047633, 0.079069, -2.1828),
        "cooling_min_capacity_coeffs": (-0.000059456, 0.0055512, 0.32913),
        "heating_cop_at_max_capacity": np.array([1.00, 1.00, 1.77, 2.10, 2.64, 3.26, 3.67, 3.67]),
        "heating_cop_at_min_capacity": np.array([1.00, 1.00, 1.74, 2.33, 3.22, 4.29, 5.00, 5.00]),
        "cooling_cop_at_max_capacity": np.array([4.46, 3.98, 3.09, 2.41, 1.50]),
        "cooling_cop_at_min_capacity": np.array([6.38, 5.41, 3.61, 2.22, 1.50]),
    },
}


# =============================================================================
# Site configurations
# =============================================================================
# Site configurations are stored outside the Python script so large batches of
# cities/vintages can be managed without editing code.
#
# The loader first looks for site_configurations.csv in the working directory.
# If it is not found there, it also checks Site_Input/site_configurations.csv.
# SITE_CONFIG_FILE = Path("site_configurations.csv")
SITE_CONFIG_FILE = Path("site_configurations_ph2.csv") # Phase 2

# Set to False only when you intentionally want to run inactive rows too.
# In normal use, edit the CSV active column: 1 = run, 0 = keep as inactive.
RUN_ONLY_ACTIVE_SITES = True

SITE_METADATA_COLUMNS = {
    "site_id",
    "active",
    "site_name",
    "floor_area_sqft",
    "Furnace_sz",
    "HP_CS_sz",
    "HP_HS_sz",
    "ccASHP_sz",
    "COPKing_sz",
    "MildMaster_sz",
    "AC_sz",
    "duplicate_site_name",
}

SIZING_COLUMNS = [
    "Furnace_sz",
    "HP_CS_sz",
    "HP_HS_sz",
    "ccASHP_sz",
    "COPKing_sz",
    "MildMaster_sz",
    "AC_sz",
]

# Total installed-cost columns produced by Script 5.
FURNACE_80_INSTALLED_COST_COL = "Furnace80_total_cost_USD"
FURNACE_90_INSTALLED_COST_COL = "Furnace90_total_cost_USD"
FURNACE_95_INSTALLED_COST_COL = "Furnace95_total_cost_USD"
AC_INSTALLED_COST_COL = "AC_SEER14_total_cost_USD"
CS_HP_INSTALLED_COST_COL = "HP_CS_total_cost_USD"
HS_HP_INSTALLED_COST_COL = "HP_HS_total_cost_USD"
CCASHP_INSTALLED_COST_COL = "ccASHP_total_cost_USD"

# COP King and Mild Master total installed-cost columns produced by Script 5.
COPKING_INSTALLED_COST_COL = "COPKing_total_cost_USD"
MILDMASTER_INSTALLED_COST_COL = "MildMaster_total_cost_USD"

REQUIRED_EQUIPMENT_INSTALLED_COST_COLUMNS = [
    FURNACE_80_INSTALLED_COST_COL,
    FURNACE_90_INSTALLED_COST_COL,
    FURNACE_95_INSTALLED_COST_COL,
    AC_INSTALLED_COST_COL,
    CS_HP_INSTALLED_COST_COL,
    HS_HP_INSTALLED_COST_COL,
    CCASHP_INSTALLED_COST_COL,
    COPKING_INSTALLED_COST_COL,
    MILDMASTER_INSTALLED_COST_COL,
]

OPTIONAL_FUTURE_INSTALLED_COST_COLUMNS: list[str] = []


def resolve_site_config_path(config_file: Path = SITE_CONFIG_FILE) -> Path:
    """Return the first existing site-configuration CSV path."""
    candidates = [config_file]
    if not config_file.is_absolute():
        candidates.append(INPUT_ROOT / config_file.name)

    for candidate in candidates:
        if candidate.exists():
            return candidate

    tried = ", ".join(str(candidate) for candidate in candidates)
    raise FileNotFoundError(f"Site configuration CSV was not found. Tried: {tried}")


def parse_active_flag(value: object) -> bool:
    """Convert common CSV active flags to True/False."""
    if pd.isna(value):
        return False
    if isinstance(value, (int, float, np.integer, np.floating)):
        return value != 0

    text = str(value).strip().lower()
    return text in {"1", "true", "t", "yes", "y", "active", "run"}


def numeric_from_csv(value: object, field_name: str, site_name: str) -> float:
    """Convert a required numeric CSV value to float with a clear error message."""
    if pd.isna(value) or str(value).strip() == "":
        raise ValueError(f"Missing numeric value for {field_name} in site '{site_name}'.")

    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Invalid numeric value for {field_name} in site '{site_name}': {value!r}"
        ) from exc


def load_site_configurations(
    config_file: Path = SITE_CONFIG_FILE,
    active_only: bool = RUN_ONLY_ACTIVE_SITES,
) -> list[dict]:
    """Load site configurations from a flat CSV file.

    Required columns include the active/site identifiers, current equipment sizing
    columns, and the total installed-cost columns produced by Script 5.

    COP King and Mild Master sizing and total-cost columns are required because
    their standalone and hybrid strategies are included in the current model.
    """
    resolved_path = resolve_site_config_path(config_file)
    config_df = pd.read_csv(resolved_path, encoding="utf-8-sig")
    config_df.columns = config_df.columns.str.strip()

    required_columns = {
        "active",
        "site_name",
        *SIZING_COLUMNS,
        *REQUIRED_EQUIPMENT_INSTALLED_COST_COLUMNS,
    }
    missing_columns = required_columns - set(config_df.columns)
    if missing_columns:
        raise ValueError(
            f"Site configuration CSV is missing required columns: {sorted(missing_columns)}"
        )

    config_df["_active_bool"] = config_df["active"].apply(parse_active_flag)
    if active_only:
        config_df = config_df[config_df["_active_bool"]].copy()

    if config_df.empty:
        raise ValueError(
            "No site configurations are selected to run. Set active = 1 for at least one row "
            "or set RUN_ONLY_ACTIVE_SITES = False."
        )

    duplicate_active_names = config_df.loc[
        config_df["site_name"].duplicated(keep=False),
        "site_name",
    ].tolist()
    if duplicate_active_names:
        raise ValueError(
            "Duplicate site_name values were selected to run. Please keep only one active row for: "
            + ", ".join(sorted(set(duplicate_active_names)))
        )

    equipment_cost_columns = list(REQUIRED_EQUIPMENT_INSTALLED_COST_COLUMNS)
    equipment_cost_columns.extend(
        column
        for column in OPTIONAL_FUTURE_INSTALLED_COST_COLUMNS
        if column in config_df.columns
    )

    sites: list[dict] = []
    for _, row in config_df.iterrows():
        site_name = str(row["site_name"]).strip()

        sizing = {
            column: numeric_from_csv(row[column], column, site_name)
            for column in SIZING_COLUMNS
        }

        equipment_installed_cost = {
            column: numeric_from_csv(row[column], column, site_name)
            for column in equipment_cost_columns
        }

        sites.append(
            {
                "site_name": site_name,
                "sizing": sizing,
                "equipment_installed_cost": equipment_installed_cost,
            }
        )

    return sites


# =============================================================================
# Configuration helpers
# =============================================================================
@dataclass(frozen=True)
class BaselineConfig:
    baseline_system: str
    hybrid_furnace_name: str
    hybrid_furnace_cost_col: str
    hybrid_furnace_ghg_col: str
    hybrid_furnace_elec_col: str
    hybrid_furnace_gas_col: str


def get_baseline_config(baseline_afue: int = BASELINE_AFUE) -> BaselineConfig:
    """Return furnace column mappings for the globally selected baseline AFUE.

    Supported baseline AFUE values are 80, 90, and 95. Hybrid numbering is fixed
    and does NOT change with baseline AFUE:
        HYB1 = CS HP + furnace
        HYB2 = HS HP + furnace
        HYB3 = ccASHP + furnace
        HYB4 = COP King + furnace
        HYB5 = Mild Master + furnace
    """
    try:
        afue = int(baseline_afue)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"BASELINE_AFUE must be 80, 90, or 95. Got: {baseline_afue!r}"
        ) from exc

    if afue not in {80, 90, 95}:
        raise ValueError(
            f"BASELINE_AFUE must be 80, 90, or 95. Got: {baseline_afue!r}"
        )

    baseline_system = f"AFUE-{afue}%"
    furnace_name = f"Furnace{afue}"

    return BaselineConfig(
        baseline_system=baseline_system,
        hybrid_furnace_name=furnace_name,
        hybrid_furnace_cost_col=f"{furnace_name}_Total_Cost_USD",
        hybrid_furnace_ghg_col=f"{furnace_name}_Total_GHG_lbs",
        hybrid_furnace_elec_col=f"{furnace_name}_Furnace_Elec_kWh",
        hybrid_furnace_gas_col=f"{furnace_name}_Furnace_Gas_kBtu",
    )


def build_strategy_prefixes(cfg: BaselineConfig) -> Dict[str, str]:
    """Map report strategy names to hourly-output prefixes.

    Keep all three furnace-only cases (AFUE-80%, AFUE-90%, and AFUE-95%) in
    every final comparison. BASELINE_AFUE only selects the furnace used by
    HYB1-HYB5 and the reference furnace for baseline-difference/LCC metrics.
    Hybrid names remain fixed when BASELINE_AFUE changes.
    """
    return {
        # Furnace-only comparison cases. All three are always retained.
        "AFUE-80%": "Sys01_Baseline_Furnace80",
        "AFUE-90%": "Sys01_Baseline_Furnace90",
        "AFUE-95%": "Sys01_Baseline_Furnace95",

        # HYB1 = CS HP + furnace
        "HYB1 Smart Control-Cost": "Sys02_HYB1_CostDriven",
        "HYB1 Smart Control-Emission": "Sys03_HYB1_EmissionDriven",
        "HYB1 Switchover-35°F": "Sys04_HYB1_35F",
        "HYB1 Switchover-40°F": "Sys05_HYB1_40F",
        "HYB1 Switchover-45°F": "Sys06_HYB1_45F",

        # HYB2 = HS HP + furnace
        "HYB2 Smart Control-Cost": "Sys07_HYB2_CostDriven",
        "HYB2 Smart Control-Emission": "Sys08_HYB2_EmissionDriven",
        "HYB2 Switchover-30°F": "Sys09_HYB2_30F",
        "HYB2 Switchover-35°F": "Sys10_HYB2_35F",
        # Add new HS-HP switchover cases without renumbering existing Sys11-Sys32 outputs.
        "HYB2 Switchover-40°F": "Sys33_HYB2_40F",
        "HYB2 Switchover-45°F": "Sys34_HYB2_45F",

        # HYB3 = ccASHP + furnace
        "HYB3 Smart Control-Cost": "Sys11_HYB3_CostDriven",
        "HYB3 Smart Control-Emission": "Sys12_HYB3_EmissionDriven",
        "HYB3 Switchover-20°F": "Sys13_HYB3_20F",
        "HYB3 Switchover-30°F": "Sys14_HYB3_30F",
        "HYB3 Switchover-35°F": "Sys15_HYB3_35F",
        "HYB3 Switchover-40°F": "Sys16_HYB3_40F",

        # HYB4 = COP King + furnace
        "HYB4 Smart Control-Cost": "Sys17_HYB4_CostDriven",
        "HYB4 Smart Control-Emission": "Sys18_HYB4_EmissionDriven",
        "HYB4 Switchover-20°F": "Sys19_HYB4_20F",
        "HYB4 Switchover-30°F": "Sys20_HYB4_30F",
        "HYB4 Switchover-35°F": "Sys21_HYB4_35F",
        "HYB4 Switchover-40°F": "Sys22_HYB4_40F",

        # HYB5 = Mild Master + furnace
        "HYB5 Smart Control-Cost": "Sys23_HYB5_CostDriven",
        "HYB5 Smart Control-Emission": "Sys24_HYB5_EmissionDriven",
        "HYB5 Switchover-20°F": "Sys25_HYB5_20F",
        "HYB5 Switchover-30°F": "Sys26_HYB5_30F",
        "HYB5 Switchover-35°F": "Sys27_HYB5_35F",
        "HYB5 Switchover-40°F": "Sys28_HYB5_40F",

        # Standalone HP cases
        "9 HSPF ASHP": "Sys29_ASHP",
        "10.5 HSPF ccASHP": "Sys30_ccASHP",
        "COP King": "Sys31_COPKing",
        "Mild Master": "Sys32_MildMaster",
    }


def build_total_installed_costs_by_strategy(
    equipment_costs: Mapping[str, float],
    cfg: BaselineConfig,
) -> Dict[str, float]:
    """Build total installed cost for the selected baseline and all HP strategies.

    Fixed hybrid definitions:
        HYB1 = baseline furnace + CS HP
        HYB2 = baseline furnace + HS HP
        HYB3 = baseline furnace + ccASHP
        HYB4 = baseline furnace + COP King
        HYB5 = baseline furnace + Mild Master

    All three furnace-only cases are included in the strategy table. BASELINE_AFUE
    selects only the furnace used in HYB1-HYB5 and the reference baseline.
    """
    furnace_cost_by_afue = {
        80: float(equipment_costs[FURNACE_80_INSTALLED_COST_COL]),
        90: float(equipment_costs[FURNACE_90_INSTALLED_COST_COL]),
        95: float(equipment_costs[FURNACE_95_INSTALLED_COST_COL]),
    }
    ac = float(equipment_costs[AC_INSTALLED_COST_COL])
    hp_cs = float(equipment_costs[CS_HP_INSTALLED_COST_COL])
    hp_hs = float(equipment_costs[HS_HP_INSTALLED_COST_COL])
    ccashp = float(equipment_costs[CCASHP_INSTALLED_COST_COL])
    copking = float(equipment_costs[COPKING_INSTALLED_COST_COL])
    mildmaster = float(equipment_costs[MILDMASTER_INSTALLED_COST_COL])

    baseline_afue = int(cfg.hybrid_furnace_name.replace("Furnace", ""))
    baseline_furnace = furnace_cost_by_afue[baseline_afue]

    installed_costs: Dict[str, float] = {
        # Keep all three furnace + AC cases in the final comparison.
        "AFUE-80%": furnace_cost_by_afue[80] + ac,
        "AFUE-90%": furnace_cost_by_afue[90] + ac,
        "AFUE-95%": furnace_cost_by_afue[95] + ac,
        "9 HSPF ASHP": hp_hs,
        "10.5 HSPF ccASHP": ccashp,
        "COP King": copking,
        "Mild Master": mildmaster,
    }

    hybrid_cost_specs = [
        ("HYB1", baseline_furnace + hp_cs, [35, 40, 45]),
        ("HYB2", baseline_furnace + hp_hs, [30, 35, 40, 45]),
        ("HYB3", baseline_furnace + ccashp, [20, 30, 35, 40]),
        ("HYB4", baseline_furnace + copking, [20, 30, 35, 40]),
        ("HYB5", baseline_furnace + mildmaster, [20, 30, 35, 40]),
    ]

    for hyb_label, hybrid_cost, switchover_temperatures in hybrid_cost_specs:
        installed_costs[f"{hyb_label} Smart Control-Cost"] = hybrid_cost
        installed_costs[f"{hyb_label} Smart Control-Emission"] = hybrid_cost
        for temperature_f in switchover_temperatures:
            installed_costs[f"{hyb_label} Switchover-{temperature_f}°F"] = hybrid_cost

    return installed_costs


# =============================================================================
# Input handling
# =============================================================================
def derive_input_paths(site_name: str) -> tuple[Path, Path]:
    """Derive load/weather and energy-factor paths from a site name.

    Current multi-size site names follow, for example:
        Chicago_IL_2022_1980_1800sqft

    Script 4 stores the corresponding load/weather file under:
        Updated_Input_Files/1800sqft/Chicago_IL_2022_1980_1800sqft.csv

    The energy-factor file remains location/weather-year specific and is shared
    by all floor areas and vintages, for example:
        Updated_Input_Files/Energy_factor_Chicago_IL_2022.csv

    A few fallback locations are retained so older single-size input layouts
    can still be used.
    """
    stem = Path(str(site_name)).stem

    # Backward compatibility: remove a legacy trailing baseline tag if present
    # (for example, _HYB95 or _HYB80). Current site names do not need this suffix.
    load_stem = re.sub(r"_HYB\d+$", "", stem, flags=re.IGNORECASE)

    # Extract the optional multi-size token.
    area_match = re.search(r"_(\d+)sqft$", load_stem, flags=re.IGNORECASE)
    floor_area_token = f"{area_match.group(1)}sqft" if area_match else None

    # Energy factors are shared across vintage/floor area. Strip the trailing
    # _<vintage>[_<area>sqft] portion while preserving the weather year.
    factor_key = re.sub(
        r"_(?:1980|2006)(?:_\d+sqft)?$",
        "",
        load_stem,
        flags=re.IGNORECASE,
    )

    load_candidates: list[Path] = []
    if floor_area_token is not None:
        load_candidates.append(INPUT_ROOT / floor_area_token / f"{load_stem}.csv")
    load_candidates.append(INPUT_ROOT / f"{load_stem}.csv")

    # Backward-compatible candidate for the pre-floor-area naming convention.
    legacy_load_stem = re.sub(r"_\d+sqft$", "", load_stem, flags=re.IGNORECASE)
    if legacy_load_stem != load_stem:
        load_candidates.append(INPUT_ROOT / f"{legacy_load_stem}.csv")

    factor_candidates = [
        INPUT_ROOT / f"Energy_factor_{factor_key}.csv",
    ]
    if floor_area_token is not None:
        factor_candidates.append(
            INPUT_ROOT / floor_area_token / f"Energy_factor_{factor_key}.csv"
        )

    # Return the first existing candidate. If none exists, return the preferred
    # current-layout path so the downstream FileNotFoundError is informative.
    load_file = next((path for path in load_candidates if path.exists()), load_candidates[0])
    factor_file = next((path for path in factor_candidates if path.exists()), factor_candidates[0])

    return load_file, factor_file


def load_site_loads(load_file: Path) -> pd.DataFrame:
    """Load and clean the hourly OAT/heating/cooling load file."""
    if not load_file.exists():
        raise FileNotFoundError(f"Input load/weather file was not found: {load_file}")

    df = pd.read_csv(load_file)
    df.columns = df.columns.str.replace('"', '', regex=False).str.strip()

    rename_map = {
    "OAT, F": "OAT_F",
    "Load, MBH": "Load_MBH",
    "SH, MBH": "SH_MBH",
    }

    input_folder_name = load_file.parent.name

    if input_folder_name == "Site_Input":
        rename_map["SC, MBH"] = "SC_MBH"

    elif input_folder_name == "Updated_Input_Files":
        # Updated_Input_Files now uses SC, MBH as the cooling load column.
        # If the file already has SC_MBH, keep it as-is; otherwise rename SC, MBH to SC_MBH.
        if "SC_MBH" not in df.columns:
            rename_map["SC, MBH"] = "SC_MBH"

    else:
        if "Sensible SC, MBH" in df.columns:
            rename_map["Sensible SC, MBH"] = "SC_MBH"
        elif "SC, MBH" in df.columns:
            rename_map["SC, MBH"] = "SC_MBH"

    df = df.rename(columns=rename_map)

    df = df.loc[:, ~df.columns.duplicated()]

    required_cols = ["Hour", "Time", "OAT_F", "Load_MBH", "SH_MBH", "SC_MBH", "RH"]
    missing = sorted(set(required_cols) - set(df.columns))
    if missing:
        raise ValueError(f"Missing required columns in {load_file}: {missing}")

    df = df[required_cols].replace(["#N/A", "N/A", ""], np.nan)
    numeric_cols = ["Hour", "OAT_F", "Load_MBH", "SH_MBH", "SC_MBH", "RH"]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")

    # RH is expected to be in percent, 0–100.
    df["RH"] = df["RH"].clip(lower=0.0, upper=100.0)

    return df.sort_values("Hour").reset_index(drop=True)


def load_hourly_energy_factors(factor_file: Path) -> pd.DataFrame:
    """Load subhourly energy/cost factors and aggregate them to hourly values."""
    if not factor_file.exists():
        raise FileNotFoundError(f"Energy factor file was not found: {factor_file}")

    factor_df = pd.read_csv(factor_file)
    factor_df.columns = factor_df.columns.str.replace('"', '', regex=False).str.strip()

    factor_df = factor_df.rename(
        columns={
            "Electricity Price (USD/kWh)": "Elec_Price_USD_per_kWh",
            "Natural Gas Price (USD/kBtu)": "Gas_Price_USD_per_kBtu",
            "MOER (lbs/MW-h)": "MOER_lbs_per_MWh",
            "Gas (lbs/MMBtu)": "Gas_lbs_per_MMBtu",
        }
    )

    numeric_cols = [
        "Hour",
        "Elec_Price_USD_per_kWh",
        "Gas_Price_USD_per_kBtu",
        "MOER_lbs_per_MWh",
        "Gas_lbs_per_MMBtu",
    ]
    missing = sorted(set(numeric_cols) - set(factor_df.columns))
    if missing:
        raise ValueError(f"Missing required columns in {factor_file}: {missing}")

    factor_df[numeric_cols] = factor_df[numeric_cols].apply(pd.to_numeric, errors="coerce")
    factor_df["Gas_lbs_per_MMBtu"] = factor_df["Gas_lbs_per_MMBtu"].ffill().bfill()
    # C13 (F19): fill missing MOER from the previous hour instead of leaving it blank.
    factor_df["MOER_lbs_per_MWh"] = factor_df["MOER_lbs_per_MWh"].ffill().bfill()
    factor_df["Hour_int"] = np.floor(factor_df["Hour"]).astype(int)

    hourly = (
        factor_df.groupby("Hour_int", as_index=False)
        .agg(
            {
                "Elec_Price_USD_per_kWh": "mean",
                "Gas_Price_USD_per_kBtu": "mean",
                "MOER_lbs_per_MWh": "mean",
                "Gas_lbs_per_MMBtu": "mean",
            }
        )
        .rename(
            columns={
                "Hour_int": "Hour",
                "Elec_Price_USD_per_kWh": "Hourly_Elec_Price_USD_per_kWh",
                "Gas_Price_USD_per_kBtu": "Hourly_Gas_Price_USD_per_kBtu",
                "MOER_lbs_per_MWh": "Hourly_MOER_lbs_per_MWh",
                "Gas_lbs_per_MMBtu": "Hourly_Gas_lbs_per_MMBtu",
            }
        )
    )

    hour_8759 = hourly.loc[hourly["Hour"] == 8759].copy()
    if hour_8759.empty:
        raise ValueError("Hour = 8759 was not found in the hourly energy factor table.")

    hour_8760 = hour_8759.copy()
    hour_8760["Hour"] = 8760
    hourly = pd.concat([hourly, hour_8760], ignore_index=True)
    hourly["Hourly_MOER_lbs_per_kWh"] = hourly["Hourly_MOER_lbs_per_MWh"] / 1000
    return hourly


# =============================================================================
# Equipment calculations: heating mode
# =============================================================================
def add_furnace_calculations(df: pd.DataFrame, furnace_size_mbh: float) -> pd.DataFrame:
    """Add 80%, 90%, and 95% AFUE furnace heating energy columns."""
    for afue in (80, 90, 95):
        name = f"Furnace{afue}"
        afue_ratio = afue / 100

        df[f"{name}_PL"] = np.where(df["SH_MBH"] > 0, df["SH_MBH"] / furnace_size_mbh * afue_ratio, 0.0)
        df[f"{name}_Eff"] = (
            -0.07713 * df[f"{name}_PL"] ** 2
            + 0.23495 * df[f"{name}_PL"]
            + 0.7922
        ) * afue_ratio / 0.95
        df[f"{name}_Gas"] = np.where(df[f"{name}_Eff"] > 0, df["SH_MBH"] / df[f"{name}_Eff"], 0.0)
        df[f"{name}_Elec_kWh"] = df[f"{name}_Gas"] * (-0.013 * df[f"{name}_PL"] + 0.0386) / KWH_TO_KBTU

    return df


def add_cooling_sized_hp_heating(df: pd.DataFrame, hp_size_mbh: float) -> pd.DataFrame:
    """Add heating-mode performance for the cooling-sized heat pump.

    C09 (12/13/2026): EnergyPlus timed reverse-cycle defrost (DXCoils, as used by
    ResStock/OpenStudio-HPXML). Frost penalty depends on outdoor humidity, PLR is on
    defrost-adjusted capacity, and defrost energy scales with compressor runtime (RTF).
    """
    heating = df["SH_MBH"] > 0

    # Step A. Steady-state capacity and COP, no frost (curves unchanged)
    df["HP_CS_RealHeatCap"] = np.where(
        heating,
        (0.000998 * df["OAT_F"] ** 2 + 0.181 * df["OAT_F"] + 7.15) * hp_size_mbh / 18,
        0.0,
    )
    df["HP_CS_COP_SS"] = np.where(
        heating,
        0.000119 * df["OAT_F"] ** 2 + 0.0417 * df["OAT_F"] + 1.75,
        0.0,
    )

    # Step B. Frost on the outdoor coil (EnergyPlus), only at OAT <= 40 F
    #   coil temp = 0.82 * T_out - 8.589 (C); dW = outdoor W - saturated W at coil temp
    #   capacity multiplier = 0.909 - 107.33 * dW ; input power multiplier = 0.90 - 36.45 * dW
    t_out_c = (df["OAT_F"] - 32.0) / 1.8
    t_coil_c = 0.82 * t_out_c - 8.589
    p_ws_out = np.where(
        t_out_c >= 0,
        0.61094 * np.exp(17.625 * t_out_c / (t_out_c + 243.04)),
        0.61115 * np.exp(22.452 * t_out_c / (t_out_c + 272.55)),
    )
    p_ws_coil = np.where(
        t_coil_c >= 0,
        0.61094 * np.exp(17.625 * t_coil_c / (t_coil_c + 243.04)),
        0.61115 * np.exp(22.452 * t_coil_c / (t_coil_c + 272.55)),
    )
    p_v_out = df["RH"].fillna(0.0).clip(lower=0.0, upper=100.0) / 100.0 * p_ws_out
    w_out = 0.622 * p_v_out / (101.325 - p_v_out)
    w_coil = 0.622 * p_ws_coil / (101.325 - p_ws_coil)
    frosting = heating & (df["OAT_F"] <= 40)
    df["HP_CS_Frost_dW"] = np.where(frosting, np.maximum(1e-6, w_out - w_coil), 0.0)
    df["HP_CS_Defrost_CapMult"] = np.where(frosting, 0.909 - 107.33 * df["HP_CS_Frost_dW"], 1.0)
    df["HP_CS_Defrost_PwrMult"] = np.where(frosting, 0.90 - 36.45 * df["HP_CS_Frost_dW"], 1.0)

    # Step C. Capacity after the defrost loss
    df["HP_CS_AdjustedHeatCap"] = df["HP_CS_RealHeatCap"] * df["HP_CS_Defrost_CapMult"]

    # Step D. HP must carry the whole load (hybrid: otherwise furnace)
    df["HP_CS_CanMeetLoad"] = np.where(
        heating & (df["HP_CS_AdjustedHeatCap"] > df["SH_MBH"]),
        1,
        0,
    )
    on = df["HP_CS_CanMeetLoad"] == 1

    # Step E. PLR on adjusted capacity, PLF (same curve as cooling), RTF = PLR / PLF
    df["HP_CS_PLR"] = np.where(on, df["SH_MBH"] / df["HP_CS_AdjustedHeatCap"], 0.0)
    df["HP_CS_PLF"] = np.where(
        on,
        np.where(
            df["HP_CS_PLR"] < 0.5,
            1.81 * df["HP_CS_PLR"] ** 3 - 3.59 * df["HP_CS_PLR"] ** 2 + 2.37 * df["HP_CS_PLR"] + 0.406,
            0.0844 * df["HP_CS_PLR"] + 0.8732,
        ),
        0.0,
    )
    df["HP_CS_RTF"] = np.where(on, np.minimum(df["HP_CS_PLR"] / df["HP_CS_PLF"], 1.0), 0.0)

    # Step F. Compressor energy. EnergyPlus power = (RealCap / COP_SS) * RTF * PwrMult,
    #         which equals load / (COP_SS * PLF * CapMult / PwrMult)
    df["HP_CS_COP_Adj"] = np.where(
        on,
        df["HP_CS_COP_SS"] * df["HP_CS_PLF"] * df["HP_CS_Defrost_CapMult"] / df["HP_CS_Defrost_PwrMult"],
        0.0,
    )
    df["HP_CS_Elec_Heating_kWh"] = np.where(on, df["SH_MBH"] / df["HP_CS_COP_Adj"] / KWH_TO_KBTU, 0.0)

    # Step G. Defrost energy, only while the compressor runs:
    #         defrost EIR 0.1528 * rated kW / 1.01667 * defrost time fraction 0.058333 * RTF
    df["HP_CS_Elec_Defrost_kWh"] = np.where(
        on & frosting,
        0.1528 * (hp_size_mbh / KWH_TO_KBTU / 1.01667) * 0.058333 * df["HP_CS_RTF"],
        0.0,
    )
    df["HP_CS_Elec_Total_kWh"] = df["HP_CS_Elec_Heating_kWh"] + df["HP_CS_Elec_Defrost_kWh"]
    return df


def add_heating_sized_hp_heating(df: pd.DataFrame, hp_size_mbh: float) -> pd.DataFrame:
    """Add heating-mode performance for the heating-sized ASHP.

    C09 (12/13/2026): same EnergyPlus timed reverse-cycle defrost as the CS HP.
    """
    heating = df["SH_MBH"] > 0

    # Step A. Steady-state capacity and COP, no frost
    df["HP_HS_RealHeatCap"] = np.where(
        heating,
        (0.00327 * df["OAT_F"] ** 2 + 0.596 * df["OAT_F"] + 24.3) * hp_size_mbh / 60,
        0.0,
    )
    # C08 (12/13/2026): same heating COP curve as the CS HP (same SEER 15 single-stage unit).
    # Was 0.0000838*T^2 + 0.0371*T + 1.69, which ran 6-10% below the CS HP curve.
    df["HP_HS_COP_SS"] = np.where(
        heating,
        0.000119 * df["OAT_F"] ** 2 + 0.0417 * df["OAT_F"] + 1.75,
        0.0,
    )

    # Step B. Frost on the outdoor coil (EnergyPlus), only at OAT <= 40 F
    t_out_c = (df["OAT_F"] - 32.0) / 1.8
    t_coil_c = 0.82 * t_out_c - 8.589
    p_ws_out = np.where(
        t_out_c >= 0,
        0.61094 * np.exp(17.625 * t_out_c / (t_out_c + 243.04)),
        0.61115 * np.exp(22.452 * t_out_c / (t_out_c + 272.55)),
    )
    p_ws_coil = np.where(
        t_coil_c >= 0,
        0.61094 * np.exp(17.625 * t_coil_c / (t_coil_c + 243.04)),
        0.61115 * np.exp(22.452 * t_coil_c / (t_coil_c + 272.55)),
    )
    p_v_out = df["RH"].fillna(0.0).clip(lower=0.0, upper=100.0) / 100.0 * p_ws_out
    w_out = 0.622 * p_v_out / (101.325 - p_v_out)
    w_coil = 0.622 * p_ws_coil / (101.325 - p_ws_coil)
    frosting = heating & (df["OAT_F"] <= 40)
    df["HP_HS_Frost_dW"] = np.where(frosting, np.maximum(1e-6, w_out - w_coil), 0.0)
    df["HP_HS_Defrost_CapMult"] = np.where(frosting, 0.909 - 107.33 * df["HP_HS_Frost_dW"], 1.0)
    df["HP_HS_Defrost_PwrMult"] = np.where(frosting, 0.90 - 36.45 * df["HP_HS_Frost_dW"], 1.0)

    # Step C. Capacity after the defrost loss
    df["HP_HS_AdjustedHeatCap"] = df["HP_HS_RealHeatCap"] * df["HP_HS_Defrost_CapMult"]

    # Step D. Mode 0: no load; Mode 1: HP meets the whole load; Mode 2: HP + electric backup
    df["HP_HS_Mode"] = np.where(
        heating,
        np.where(df["HP_HS_AdjustedHeatCap"] < df["SH_MBH"], 2, 1),
        0,
    )

    # Step E. PLR on adjusted capacity, PLF (same curve as CS HP and cooling), RTF = PLR / PLF.
    #         Mode 2: HP runs the full hour (PLR = PLF = RTF = 1).
    df["HP_HS_PLR"] = np.where(
        df["HP_HS_Mode"] == 1,
        df["SH_MBH"] / df["HP_HS_AdjustedHeatCap"],
        np.where(df["HP_HS_Mode"] == 2, 1.0, 0.0),
    )
    df["HP_HS_PLF"] = np.where(
        df["HP_HS_Mode"] == 2,
        1.0,
        np.where(
            df["HP_HS_Mode"] == 1,
            np.where(
                df["HP_HS_PLR"] < 0.5,
                1.81 * df["HP_HS_PLR"] ** 3 - 3.59 * df["HP_HS_PLR"] ** 2 + 2.37 * df["HP_HS_PLR"] + 0.406,
                0.0844 * df["HP_HS_PLR"] + 0.8732,
            ),
            0.0,
        ),
    )
    df["HP_HS_RTF"] = np.where(
        df["HP_HS_Mode"] > 0,
        np.minimum(df["HP_HS_PLR"] / df["HP_HS_PLF"].where(df["HP_HS_PLF"] > 0, 1.0), 1.0),
        0.0,
    )

    # Step F. Compressor energy: effective COP = COP_SS * PLF * CapMult / PwrMult
    df["HP_HS_COP_Adj"] = np.where(
        df["HP_HS_Mode"] > 0,
        df["HP_HS_COP_SS"] * df["HP_HS_PLF"] * df["HP_HS_Defrost_CapMult"] / df["HP_HS_Defrost_PwrMult"],
        0.0,
    )

    # C06 (12/12/2026, F10): standalone HP + electric backup, no compressor lockout.
    # Mode 1: HP meets the whole load alone.
    # Mode 2: HP stays on at full output (runtime 1, PLF 1) and delivers its
    #         defrost-adjusted capacity; the electric backup covers only the shortfall.
    #         (Before C06 the HP switched off and the backup carried 100% of the load.)
    # Hybrids (HYB2) use the HP only in Mode 1 hours, so they are not affected.
    df["HP_HS_Delivered_MBH"] = np.where(
        df["HP_HS_Mode"] == 1,
        df["SH_MBH"],
        np.where(df["HP_HS_Mode"] == 2, np.maximum(df["HP_HS_AdjustedHeatCap"], 0.0), 0.0),
    )
    df["HP_HS_Elec_Heating_kWh"] = np.where(
        df["HP_HS_Mode"] > 0,
        df["HP_HS_Delivered_MBH"] / df["HP_HS_COP_Adj"] / KWH_TO_KBTU,
        0.0,
    )

    df["HP_HS_Elec_Backup_kWh"] = np.where(
        df["HP_HS_Mode"] == 2,
        (df["SH_MBH"] - df["HP_HS_Delivered_MBH"]) / KWH_TO_KBTU,
        0.0,
    )

    # Step G. Defrost energy, only while the compressor runs (scaled by RTF)
    df["HP_HS_Elec_Defrost_kWh"] = np.where(
        (df["HP_HS_Mode"] > 0) & frosting,
        0.1528 * (hp_size_mbh / KWH_TO_KBTU / 1.01667) * 0.058333 * df["HP_HS_RTF"],
        0.0,
    )

    df["HP_HS_Elec_Total_kWh"] = (
        df["HP_HS_Elec_Heating_kWh"] + df["HP_HS_Elec_Backup_kWh"] + df["HP_HS_Elec_Defrost_kWh"]
    )
    return df


def add_ccashp_heating(df: pd.DataFrame, hp_size_mbh: float) -> pd.DataFrame:
    """Add heating-mode performance for the cold-climate ASHP.
    C10 (12/13/2026): defrost capacity loss and defrost energy use the same EnergyPlus
    timed reverse-cycle model as the single-stage HPs (C09). Replaces the frost-risk counter.
    C15 (12/13/2026, F38): variable-speed model as in ResStock / OpenStudio-HPXML. Maximum- and
    minimum-speed capacity and COP at 47/17/5/-15 F from RESNET HERS Addendum 82 for the ResStock
    "Typical Cold Climate" central heat pump (variable speed, 17 F capacity = 69% of 47 F, NEEP),
    at HSPF2 8.9 (= 10.5 HSPF x 0.85). hp_size_mbh = nominal capacity at 47 F.
    Between minimum and maximum speed, power is interpolated linearly between the two speeds
    (EnergyPlus variable-speed coil), so efficiency rises at low speed. Below minimum speed the unit
    cycles (C11 PLF, Cd 0.40). Replaces the linear capacity line and the single COP curve.
    """
    active = df["SH_MBH"] > 0
    oat = df["OAT_F"].to_numpy(dtype=float)
    # C15 performance points (fraction of nominal 47 F capacity; COP in W/W)
    perf_oat_f = np.array([-15.0, 5.0, 17.0, 47.0])
    cap_frac_max = np.array([0.4876, 0.7314, 0.8446, 1.1013])
    cap_frac_min = np.array([0.1586, 0.2348, 0.2880, 0.2996])
    cop_max_pts = np.array([1.4595, 1.9204, 2.2353, 3.1438])
    cop_min_pts = np.array([1.6853, 2.2175, 2.8011, 4.3066])

    def interp_oat(values: np.ndarray) -> np.ndarray:
        # Straight lines between the points, extended past -15 F and 47 F with the end slopes
        out = np.interp(oat, perf_oat_f, values)
        below = oat < perf_oat_f[0]
        above = oat > perf_oat_f[-1]
        out[below] = values[0] + (values[1] - values[0]) / (perf_oat_f[1] - perf_oat_f[0]) * (oat[below] - perf_oat_f[0])
        out[above] = values[-1] + (values[-1] - values[-2]) / (perf_oat_f[-1] - perf_oat_f[-2]) * (oat[above] - perf_oat_f[-1])
        return out

    q_max_frac = np.maximum(interp_oat(cap_frac_max), 0.0)
    q_min_frac = np.clip(interp_oat(cap_frac_min), 0.0, q_max_frac)
    cop_max = np.maximum(interp_oat(cop_max_pts), 0.5)
    cop_min = np.maximum(interp_oat(cop_min_pts), 0.5)
    # Step A. Maximum- and minimum-speed capacity, no frost
    df["ccASHP_RealHeatCap"] = np.where(active, q_max_frac * hp_size_mbh, 0.0)
    df["ccASHP_RealMinHeatCap"] = np.where(active, q_min_frac * hp_size_mbh, 0.0)
    # Step B. Frost on the outdoor coil (EnergyPlus, same as C09), only at OAT <= 40 F
    t_out_c = (df["OAT_F"] - 32.0) / 1.8
    t_coil_c = 0.82 * t_out_c - 8.589
    p_ws_out = np.where(
        t_out_c >= 0,
        0.61094 * np.exp(17.625 * t_out_c / (t_out_c + 243.04)),
        0.61115 * np.exp(22.452 * t_out_c / (t_out_c + 272.55)),
    )
    p_ws_coil = np.where(
        t_coil_c >= 0,
        0.61094 * np.exp(17.625 * t_coil_c / (t_coil_c + 243.04)),
        0.61115 * np.exp(22.452 * t_coil_c / (t_coil_c + 272.55)),
    )
    p_v_out = df["RH"].fillna(0.0).clip(lower=0.0, upper=100.0) / 100.0 * p_ws_out
    w_out = 0.622 * p_v_out / (101.325 - p_v_out)
    w_coil = 0.622 * p_ws_coil / (101.325 - p_ws_coil)
    frosting = active & (df["OAT_F"] <= 40)
    df["ccASHP_Frost_dW"] = np.where(frosting, np.maximum(1e-6, w_out - w_coil), 0.0)
    df["ccASHP_Defrost_CapMult"] = np.where(frosting, 0.909 - 107.33 * df["ccASHP_Frost_dW"], 1.0)
    df["ccASHP_Defrost_PwrMult"] = np.where(frosting, 0.90 - 36.45 * df["ccASHP_Frost_dW"], 1.0)
    # Step C. Capacity after the defrost loss (both speeds), and power at each speed, kW
    df["ccASHP_AdjustedHeatCap"] = df["ccASHP_RealHeatCap"] * df["ccASHP_Defrost_CapMult"]
    df["ccASHP_AdjustedMinHeatCap"] = df["ccASHP_RealMinHeatCap"] * df["ccASHP_Defrost_CapMult"]
    p_max_kw = np.where(active, q_max_frac * hp_size_mbh / KWH_TO_KBTU / cop_max, 0.0) * df["ccASHP_Defrost_PwrMult"]
    p_min_kw = np.where(active, q_min_frac * hp_size_mbh / KWH_TO_KBTU / cop_min, 0.0) * df["ccASHP_Defrost_PwrMult"]
    # Step D. Mode 1: HP covers the load alone; Mode 2: HP at maximum speed + electric strip; Mode 0: no load
    df["ccASHP_Mode"] = np.where(
        active,
        np.where(df["ccASHP_AdjustedHeatCap"] < df["SH_MBH"], 2, 1),
        0,
    )
    mode1 = df["ccASHP_Mode"] == 1
    cycling = mode1 & (df["SH_MBH"] <= df["ccASHP_AdjustedMinHeatCap"])
    modulating = mode1 & ~cycling
    # Step E. Load fraction of maximum capacity (PLR) and running output as a fraction of maximum (VRF)
    df["ccASHP_PLR"] = np.where(
        mode1,
        df["SH_MBH"] / df["ccASHP_AdjustedHeatCap"],
        np.where(df["ccASHP_Mode"] == 2, 1.0, 0.0),
    )
    df["ccASHP_VRF"] = np.where(
        df["ccASHP_Mode"] > 0,
        np.maximum(df["SH_MBH"], df["ccASHP_AdjustedMinHeatCap"]) / df["ccASHP_AdjustedHeatCap"],
        0.0,
    )
    df["ccASHP_VRF"] = np.where(df["ccASHP_Mode"] == 2, 1.0, df["ccASHP_VRF"])
    # Step F. Cycling below minimum speed (C11): x = load / minimum-speed capacity,
    #         PLF = max(1 - 0.40 * (1 - x), 0.7), RTF = x / PLF. Otherwise PLF = RTF = 1.
    x_min = np.where(cycling, df["SH_MBH"] / df["ccASHP_AdjustedMinHeatCap"].where(cycling, 1.0), 1.0)
    df["ccASHP_PLF"] = np.where(cycling, np.maximum(1.0 - 0.40 * (1.0 - x_min), 0.7), np.where(df["ccASHP_Mode"] > 0, 1.0, 0.0))
    df["ccASHP_RTF"] = np.where(cycling, np.minimum(x_min / df["ccASHP_PLF"].where(cycling, 1.0), 1.0), np.where(df["ccASHP_Mode"] > 0, 1.0, 0.0))
    # Step G. Compressor power, kWh for the one-hour timestep
    #         cycling: P_min * RTF; between speeds: P_min + s * (P_max - P_min),
    #         s = (load - Q_min) / (Q_max - Q_min); Mode 2: P_max
    speed_span = (df["ccASHP_AdjustedHeatCap"] - df["ccASHP_AdjustedMinHeatCap"]).where(modulating, 1.0)
    speed_ratio = np.where(
        modulating,
        np.clip((df["SH_MBH"] - df["ccASHP_AdjustedMinHeatCap"]) / speed_span, 0.0, 1.0),
        0.0,
    )
    df["ccASHP_Elec_Heating_kWh"] = np.where(
        cycling,
        p_min_kw * df["ccASHP_RTF"],
        np.where(
            modulating,
            p_min_kw + speed_ratio * (p_max_kw - p_min_kw),
            np.where(df["ccASHP_Mode"] == 2, p_max_kw, 0.0),
        ),
    )
    # Step H. Electric strip covers the shortfall in Mode 2
    df["ccASHP_BackupHeat_MBH"] = np.where(
        df["ccASHP_Mode"] == 2,
        df["SH_MBH"] - df["ccASHP_AdjustedHeatCap"],
        0.0,
    )
    # Step I. Effective COP = HP heat delivered / compressor electricity (includes defrost and cycling)
    hp_heat_kwh = (df["SH_MBH"] - df["ccASHP_BackupHeat_MBH"]) / KWH_TO_KBTU
    df["ccASHP_COP"] = np.where(
        (df["ccASHP_Mode"] > 0) & (df["ccASHP_Elec_Heating_kWh"] > 0),
        hp_heat_kwh / df["ccASHP_Elec_Heating_kWh"].where(df["ccASHP_Elec_Heating_kWh"] > 0, 1.0),
        0.0,
    )
    # Step J. Defrost energy, only while the compressor runs (C10):
    #         defrost EIR 0.1528 * rated kW / 1.01667 * defrost time fraction 0.058333 * VRF * RTF
    df["ccASHP_Elec_Defrost_kWh"] = np.where(
        frosting & (df["ccASHP_Mode"] > 0),
        0.1528 * (hp_size_mbh / KWH_TO_KBTU / 1.01667) * 0.058333 * df["ccASHP_VRF"] * df["ccASHP_RTF"],
        0.0,
    )
    # Step K. Total ccASHP electricity = compressor + defrost + strip
    df["ccASHP_Elec_Total_kWh"] = np.where(
        active,
        df["ccASHP_Elec_Heating_kWh"]
        + df["ccASHP_Elec_Defrost_kWh"]
        + df["ccASHP_BackupHeat_MBH"] / KWH_TO_KBTU,
        0.0,
    )
    return df


def add_ac_cooling_calculations(df: pd.DataFrame, sizing: Mapping[str, float]) -> pd.DataFrame:
    """Add AC cooling energy for furnace-only cases (OEM-curve method).

    The AC size is read from sizing["AC_sz"] in MBH. The hourly cooling load
    df["SC_MBH"] is total (sensible + latent) cooling load.

    D1 (12/12/2026): the unused "existing" wet-bulb method, the
    AC_COOLING_METHOD switch, and the unused sensible-capacity and EIR columns
    were removed. Results are unchanged.
    """
    capacity_ac = float(sizing["AC_sz"])
    cooling_needed = df["SC_MBH"] > 0

    # Step A: temperature-derated total cooling capacity, MBH
    ac_total_cap_curve = (
        -0.000026 * df["OAT_F"] ** 2
        + 0.000027 * df["OAT_F"]
        + 1.157872
    )
    df["AC_Cooling_TotalCap_MBH"] = np.where(
        cooling_needed,
        ac_total_cap_curve * capacity_ac,
        0.0,
    )

    # Step B: AC power rate, kW,  note: power curve is in absolute kW for one specific 4-ton (48 MBH) AC
    ac_power_rate_curve = (
        0.000268 * df["OAT_F"] ** 2
        - 0.014029 * df["OAT_F"]
        + 2.486161
    )
    df["AC_Cooling_PowerRate_kW"] = np.where(
        cooling_needed,
        ac_power_rate_curve * capacity_ac / 48,
        0.0,
    )

    # Step C: steady-state EER
    df["AC_Cooling_EER_SS"] = np.where(
        cooling_needed & (df["AC_Cooling_PowerRate_kW"] > 0),
        df["AC_Cooling_TotalCap_MBH"] / df["AC_Cooling_PowerRate_kW"],
        0.0,
    )

    # Step D: part-load ratio
    df["AC_Cooling_PLR"] = np.where(
        cooling_needed & (df["AC_Cooling_TotalCap_MBH"] > 0),
        np.minimum(1.0, df["SC_MBH"] / df["AC_Cooling_TotalCap_MBH"]),
        0.0,
    )

    # Step E: derate factor, # uses the part load curve for a single stage HP
    df["AC_Cooling_DerateFactor"] = np.where(
        cooling_needed,
        np.where(
            df["AC_Cooling_PLR"] < 0.5,
            1.81 * df["AC_Cooling_PLR"] ** 3
            - 3.59 * df["AC_Cooling_PLR"] ** 2
            + 2.37 * df["AC_Cooling_PLR"]
            + 0.406,
            0.0844 * df["AC_Cooling_PLR"] + 0.8732,
        ),
        0.0,
    )

    # Step F: adjusted EER
    df["AC_Cooling_EER_Adj"] = np.where(
        cooling_needed,
        df["AC_Cooling_EER_SS"] * df["AC_Cooling_DerateFactor"],
        0.0,
    )

    # Step G: total cooling provided, MBH
    df["AC_Cooling_TotalCoolingProvided_MBH"] = np.where(
        cooling_needed,
        np.where(
            df["AC_Cooling_PLR"] >= 1.0,
            df["AC_Cooling_TotalCap_MBH"],
            df["SC_MBH"],
        ),
        0.0,
    )

    # Step H: AC power, kW. For a one-hour timestep, this is also kWh.
    df["AC_Cooling_Power_kW"] = np.where(
        cooling_needed & (df["AC_Cooling_EER_Adj"] > 0),
        df["AC_Cooling_TotalCoolingProvided_MBH"] / df["AC_Cooling_EER_Adj"],
        0.0,
    )
    df["AC_Cooling_Elec_kWh"] = df["AC_Cooling_Power_kW"]

    return df


def add_hp_cs_cooling_calculations(df: pd.DataFrame, sizing: Mapping[str, float]) -> pd.DataFrame:
    """Add cooling energy calculation for the cooling-sized heat pump.

    This is used for HYB1 cooling strategies. The HP cooling size is read
    from sizing["HP_CS_sz"]. In the current workflow, df["SC_MBH"] is the
    hourly total cooling load from the input file.
    """
    capacity_hp = float(sizing["HP_CS_sz"])
    cooling_needed = df["SC_MBH"] > 0

    # C07: SEER 15 single-stage HP. ResStock single-speed curves (OpenStudio-HPXML v1.5;
    # Cutler et al., NREL 2013) evaluated at indoor WB 67 F and normalized to 1.0 at 95 F.
    hp_cooling_seer = 15.0

    # Step A: temperature-derated total cooling capacity, MBH (HP size = rated capacity at 95 F)
    hp_cs_cap_ratio_curve = (
        -0.00001281 * df["OAT_F"] ** 2
        - 0.003011 * df["OAT_F"]
        + 1.401663
    )
    df["HP_CS_Cooling_TotalCap_MBH"] = np.where(
        cooling_needed,
        hp_cs_cap_ratio_curve * capacity_hp,
        0.0,
    )

    # Step B: steady-state EER from SEER
    #   EER_82 = SEER / PLF(0.5), with PLF(0.5) = 0.0844*0.5 + 0.8732 (same PLF curve as HP heating)
    #   EER_95 = EER_82 * EIR ratio at 82 F
    #   EER(OAT) = EER_95 / EIR ratio(OAT)
    hp_cs_eir_ratio_curve = (
        0.00018344 * df["OAT_F"] ** 2
        - 0.017403 * df["OAT_F"]
        + 0.997761
    )
    hp_cs_eer_82 = hp_cooling_seer / (0.0844 * 0.5 + 0.8732)
    hp_cs_eer_95 = hp_cs_eer_82 * (0.00018344 * 82.0 ** 2 - 0.017403 * 82.0 + 0.997761)
    df["HP_CS_Cooling_EER_SS"] = np.where(
        cooling_needed,
        hp_cs_eer_95 / hp_cs_eir_ratio_curve,
        0.0,
    )

    # Step C: HP power at full output, kW
    df["HP_CS_Cooling_PowerRate_kW"] = np.where(
        cooling_needed & (df["HP_CS_Cooling_EER_SS"] > 0),
        df["HP_CS_Cooling_TotalCap_MBH"] / df["HP_CS_Cooling_EER_SS"],
        0.0,
    )

    # Step D: part-load ratio
    df["HP_CS_Cooling_PLR"] = np.where(
        cooling_needed & (df["HP_CS_Cooling_TotalCap_MBH"] > 0),
        np.minimum(1.0, df["SC_MBH"] / df["HP_CS_Cooling_TotalCap_MBH"]),
        0.0,
    )

    # Step E: derate factor
    df["HP_CS_Cooling_DerateFactor"] = np.where(
        cooling_needed,
        np.where(
            df["HP_CS_Cooling_PLR"] < 0.5,
            1.81 * df["HP_CS_Cooling_PLR"] ** 3
            - 3.59 * df["HP_CS_Cooling_PLR"] ** 2
            + 2.37 * df["HP_CS_Cooling_PLR"]
            + 0.406,
            0.0844 * df["HP_CS_Cooling_PLR"] + 0.8732,
        ),
        0.0,
    )

    # Step F: adjusted EER
    df["HP_CS_Cooling_EER_Adj"] = np.where(
        cooling_needed,
        df["HP_CS_Cooling_EER_SS"] * df["HP_CS_Cooling_DerateFactor"],
        0.0,
    )

    # Step G: total cooling provided, MBH
    df["HP_CS_Cooling_TotalCoolingProvided_MBH"] = np.where(
        cooling_needed,
        np.where(
            df["HP_CS_Cooling_PLR"] >= 1.0,
            df["HP_CS_Cooling_TotalCap_MBH"],
            df["SC_MBH"],
        ),
        0.0,
    )

    # Step H: HP cooling electricity, kWh for the one-hour timestep
    df["HP_CS_Cooling_Elec_kWh"] = np.where(
        cooling_needed & (df["HP_CS_Cooling_EER_Adj"] > 0),
        df["HP_CS_Cooling_TotalCoolingProvided_MBH"] / df["HP_CS_Cooling_EER_Adj"],
        0.0,
    )

    return df

def add_hp_hs_cooling_calculations(df: pd.DataFrame, sizing: Mapping[str, float]) -> pd.DataFrame:
    """Add cooling energy calculation for the heating-sized heat pump.

    This is used for the 9 HSPF ASHP and HYB2 cooling strategies. The HP
    cooling size is read from sizing["HP_HS_sz"]. In the current workflow,
    df["SC_MBH"] is the hourly total cooling load from the input file.
    """
    capacity_hp = float(sizing["HP_HS_sz"])
    cooling_needed = df["SC_MBH"] > 0

    # C07: SEER 15 single-stage HP. ResStock single-speed curves (OpenStudio-HPXML v1.5;
    # Cutler et al., NREL 2013) evaluated at indoor WB 67 F and normalized to 1.0 at 95 F.
    hp_cooling_seer = 15.0

    # Step A: temperature-derated total cooling capacity, MBH (HP size = rated capacity at 95 F)
    hp_hs_cap_ratio_curve = (
        -0.00001281 * df["OAT_F"] ** 2
        - 0.003011 * df["OAT_F"]
        + 1.401663
    )
    df["HP_HS_Cooling_TotalCap_MBH"] = np.where(
        cooling_needed,
        hp_hs_cap_ratio_curve * capacity_hp,
        0.0,
    )

    # Step B: steady-state EER from SEER
    #   EER_82 = SEER / PLF(0.5), with PLF(0.5) = 0.0844*0.5 + 0.8732 (same PLF curve as HP heating)
    #   EER_95 = EER_82 * EIR ratio at 82 F
    #   EER(OAT) = EER_95 / EIR ratio(OAT)
    hp_hs_eir_ratio_curve = (
        0.00018344 * df["OAT_F"] ** 2
        - 0.017403 * df["OAT_F"]
        + 0.997761
    )
    hp_hs_eer_82 = hp_cooling_seer / (0.0844 * 0.5 + 0.8732)
    hp_hs_eer_95 = hp_hs_eer_82 * (0.00018344 * 82.0 ** 2 - 0.017403 * 82.0 + 0.997761)
    df["HP_HS_Cooling_EER_SS"] = np.where(
        cooling_needed,
        hp_hs_eer_95 / hp_hs_eir_ratio_curve,
        0.0,
    )

    # Step C: HP power at full output, kW
    df["HP_HS_Cooling_PowerRate_kW"] = np.where(
        cooling_needed & (df["HP_HS_Cooling_EER_SS"] > 0),
        df["HP_HS_Cooling_TotalCap_MBH"] / df["HP_HS_Cooling_EER_SS"],
        0.0,
    )

    # Step D: PLR
    df["HP_HS_Cooling_PLR"] = np.where(
        cooling_needed & (df["HP_HS_Cooling_TotalCap_MBH"] > 0),
        np.minimum(1.0, df["SC_MBH"] / df["HP_HS_Cooling_TotalCap_MBH"]),
        0.0,
    )

    # Step E: derate factor
    df["HP_HS_Cooling_DerateFactor"] = np.where(
        cooling_needed,
        np.where(
            df["HP_HS_Cooling_PLR"] < 0.5,
            1.81 * df["HP_HS_Cooling_PLR"] ** 3
            - 3.59 * df["HP_HS_Cooling_PLR"] ** 2
            + 2.37 * df["HP_HS_Cooling_PLR"]
            + 0.406,
            0.0844 * df["HP_HS_Cooling_PLR"] + 0.8732,
        ),
        0.0,
    )

    # Step F: adjusted EER
    df["HP_HS_Cooling_EER_Adj"] = np.where(
        cooling_needed,
        df["HP_HS_Cooling_EER_SS"] * df["HP_HS_Cooling_DerateFactor"],
        0.0,
    )

    # Step G: total cooling provided, MBH
    df["HP_HS_Cooling_TotalCoolingProvided_MBH"] = np.where(
        cooling_needed,
        np.where(
            df["HP_HS_Cooling_PLR"] >= 1.0,
            df["HP_HS_Cooling_TotalCap_MBH"],
            df["SC_MBH"],
        ),
        0.0,
    )

    # Step H: HP cooling electricity, kWh for the one-hour timestep
    df["HP_HS_Cooling_Elec_kWh"] = np.where(
        cooling_needed & (df["HP_HS_Cooling_EER_Adj"] > 0),
        df["HP_HS_Cooling_TotalCoolingProvided_MBH"] / df["HP_HS_Cooling_EER_Adj"],
        0.0,
    )

    return df

def add_ccashp_cooling_calculations(df: pd.DataFrame, sizing: Mapping[str, float]) -> pd.DataFrame:
    """Add cooling energy calculation for the cold-climate ASHP.
    This is used for HYB3 cooling strategies and the 10.5 HSPF
    ccASHP strategy. The HP cooling size is read from sizing["ccASHP_sz"].
    In the current workflow, df["SC_MBH"] is the hourly total cooling load
    from the input file.
    C15 (12/13/2026, F38): variable-speed model as in ResStock / OpenStudio-HPXML. Maximum- and
    minimum-speed capacity and COP at 95/82 F from RESNET HERS Addendum 82 for SEER2 18
    (EER2 12.0, ResStock "Typical Cold Climate"). Capacity as a fraction of the nominal size.
    Same speed logic as ccASHP heating: power interpolated between minimum and maximum speed,
    cycling below minimum speed (C11 PLF, Cd 0.40). Straight lines through 82 and 95 F,
    extended outside that range. Replaces the capacity curve and the linear COP line.
    """
    capacity_hp = float(sizing["ccASHP_sz"])
    cooling_needed = df["SC_MBH"] > 0
    oat = df["OAT_F"].to_numpy(dtype=float)
    # C15 performance points (fraction of nominal capacity; COP in W/W)
    perf_oat_f = np.array([82.0, 95.0])
    cap_frac_max = np.array([1.1390, 1.0707])
    cap_frac_min = np.array([0.2953, 0.2799])
    cop_max_pts = np.array([4.3386, 3.2719])
    cop_min_pts = np.array([6.8873, 5.2375])

    def line_oat(values: np.ndarray) -> np.ndarray:
        return values[0] + (values[1] - values[0]) / (perf_oat_f[1] - perf_oat_f[0]) * (oat - perf_oat_f[0])

    q_max = np.maximum(line_oat(cap_frac_max), 0.0) * capacity_hp
    q_min = np.clip(line_oat(cap_frac_min) * capacity_hp, 0.0, q_max)
    p_max_kw = q_max / KWH_TO_KBTU / np.maximum(line_oat(cop_max_pts), 0.5)
    p_min_kw = q_min / KWH_TO_KBTU / np.maximum(line_oat(cop_min_pts), 0.5)
    # Step A: maximum-speed total cooling capacity, MBH
    df["ccASHP_Cooling_TotalCap_MBH"] = np.where(cooling_needed, q_max, 0.0)
    df["ccASHP_Cooling_MinCap_MBH"] = np.where(cooling_needed, q_min, 0.0)
    # Step B: load fraction of maximum capacity (PL) and running output as a fraction of maximum (VRF)
    df["ccASHP_Cooling_PL"] = np.where(
        cooling_needed & (df["ccASHP_Cooling_TotalCap_MBH"] > 0),
        np.minimum(df["SC_MBH"] / df["ccASHP_Cooling_TotalCap_MBH"].where(df["ccASHP_Cooling_TotalCap_MBH"] > 0, 1.0), 1.0),
        0.0,
    )
    df["ccASHP_Cooling_VRF"] = np.where(
        cooling_needed & (df["ccASHP_Cooling_TotalCap_MBH"] > 0),
        np.maximum(df["ccASHP_Cooling_PL"], q_min / np.where(q_max > 0, q_max, 1.0)),
        0.0,
    )
    # Step C: total cooling provided, MBH (capped at maximum capacity)
    df["ccASHP_Cooling_TotalCoolingProvided_MBH"] = np.where(
        cooling_needed,
        np.minimum(df["SC_MBH"], df["ccASHP_Cooling_TotalCap_MBH"]),
        0.0,
    )
    load = df["ccASHP_Cooling_TotalCoolingProvided_MBH"]
    cycling = cooling_needed & (load <= q_min)
    modulating = cooling_needed & ~cycling
    # Step D: cycling below minimum speed, same PLF as ccASHP heating (C11, F06):
    #         x = load / minimum-speed capacity, PLF = max(1 - 0.40 * (1 - x), 0.7); otherwise PLF = 1
    x_min = np.where(cycling, load / np.where(q_min > 0, q_min, 1.0), 1.0)
    df["ccASHP_Cooling_PLF"] = np.where(
        cycling,
        np.maximum(1.0 - 0.40 * (1.0 - x_min), 0.7),
        np.where(cooling_needed, 1.0, 0.0),
    )
    rtf = np.where(cycling, np.minimum(x_min / df["ccASHP_Cooling_PLF"].where(cycling, 1.0), 1.0), 1.0)
    # Step E: ccASHP cooling electricity, kWh for one-hour timestep
    #         cycling: P_min * RTF; between speeds: P_min + s * (P_max - P_min), s = (load - Q_min) / (Q_max - Q_min)
    speed_ratio = np.where(
        modulating,
        np.clip((load - q_min) / np.where(q_max > q_min, q_max - q_min, 1.0), 0.0, 1.0),
        0.0,
    )
    df["ccASHP_Cooling_Elec_kWh"] = np.where(
        cycling,
        p_min_kw * rtf,
        np.where(modulating, p_min_kw + speed_ratio * (p_max_kw - p_min_kw), 0.0),
    )
    # Step F: effective COP = cooling provided / electricity
    df["ccASHP_Cooling_COP"] = np.where(
        cooling_needed & (df["ccASHP_Cooling_Elec_kWh"] > 0),
        (load / KWH_TO_KBTU) / df["ccASHP_Cooling_Elec_kWh"].where(df["ccASHP_Cooling_Elec_kWh"] > 0, 1.0),
        0.0,
    )
    return df


# =============================================================================
# COP King / Mild Master variable-capacity calculations
# =============================================================================
def _polynomial_capacity_mbh(oat_f, size_mbh: float, coeffs) -> np.ndarray:
    """Evaluate a user-supplied polynomial capacity curve and prevent negative capacity."""
    oat = np.asarray(oat_f, dtype=float)
    normalized_capacity = np.polyval(np.asarray(coeffs, dtype=float), oat)
    return np.maximum(normalized_capacity * float(size_mbh), 0.0)


def _interp_cop_clamped(oat_f, oat_points_f: np.ndarray, cop_points: np.ndarray) -> np.ndarray:
    """Linearly interpolate COP by OAT; hold the nearest endpoint outside the table range."""
    oat = np.asarray(oat_f, dtype=float)
    return np.interp(oat, oat_points_f, cop_points)


def add_variable_capacity_hp_heating(
    df: pd.DataFrame,
    hp_size_mbh: float,
    name: str,
    spec: Mapping[str, object],
) -> pd.DataFrame:
    """Heating energy model for COP King or Mild Master using min/max capacity operation.

    C12 (12/13/2026): cycling PLF = Cd 0.40 with 0.7 floor (as ccASHP, C11); defrost capacity
    loss and defrost energy = same EnergyPlus model as the single-stage HPs (C09) and ccASHP (C10).
    """
    load = df["SH_MBH"].to_numpy(dtype=float)
    oat = df["OAT_F"].to_numpy(dtype=float)
    active = load > 0

    # Step A. Max and min capacity, no frost (spec curves unchanged)
    cap_max = _polynomial_capacity_mbh(oat, hp_size_mbh, spec["heating_max_capacity_coeffs"])
    cap_min_raw = _polynomial_capacity_mbh(oat, hp_size_mbh, spec["heating_min_capacity_coeffs"])
    # Physical guard: minimum capacity cannot exceed maximum capacity.
    cap_min = np.minimum(cap_min_raw, cap_max)

    # Step B. Frost on the outdoor coil (EnergyPlus, same as C09/C10), only at OAT <= 40 F
    t_out_c = (oat - 32.0) / 1.8
    t_coil_c = 0.82 * t_out_c - 8.589
    p_ws_out = np.where(
        t_out_c >= 0,
        0.61094 * np.exp(17.625 * t_out_c / (t_out_c + 243.04)),
        0.61115 * np.exp(22.452 * t_out_c / (t_out_c + 272.55)),
    )
    p_ws_coil = np.where(
        t_coil_c >= 0,
        0.61094 * np.exp(17.625 * t_coil_c / (t_coil_c + 243.04)),
        0.61115 * np.exp(22.452 * t_coil_c / (t_coil_c + 272.55)),
    )
    p_v_out = df["RH"].fillna(0.0).clip(lower=0.0, upper=100.0).to_numpy(dtype=float) / 100.0 * p_ws_out
    w_out = 0.622 * p_v_out / (101.325 - p_v_out)
    w_coil = 0.622 * p_ws_coil / (101.325 - p_ws_coil)
    frosting = active & (oat <= 40)
    frost_dw = np.where(frosting, np.maximum(1e-6, w_out - w_coil), 0.0)
    cap_mult = np.where(frosting, 0.909 - 107.33 * frost_dw, 1.0)
    pwr_mult = np.where(frosting, 0.90 - 36.45 * frost_dw, 1.0)

    # Step C. Capacities after the defrost loss
    adj_cap_max = cap_max * cap_mult
    adj_cap_min = cap_min * cap_mult

    # Step D. COP at max and min capacity (spec tables unchanged)
    cop_at_max = _interp_cop_clamped(
        oat,
        VARIABLE_HP_HEATING_COP_OAT_F,
        np.asarray(spec["heating_cop_at_max_capacity"], dtype=float),
    )
    cop_at_min = _interp_cop_clamped(
        oat,
        VARIABLE_HP_HEATING_COP_OAT_F,
        np.asarray(spec["heating_cop_at_min_capacity"], dtype=float),
    )

    # Step E. Operating region: cycling below min capacity, modulating between min and max, Mode 2 above max
    plr = np.zeros(len(df), dtype=float)
    valid_min = active & (adj_cap_min > 0)
    plr[valid_min] = load[valid_min] / adj_cap_min[valid_min]
    plr[active & ~valid_min] = np.inf

    cycling = active & (adj_cap_min > 0) & (load < adj_cap_min)
    within_capacity = active & (adj_cap_max > 0) & (load >= adj_cap_min) & (load <= adj_cap_max)
    above_max = active & ((adj_cap_max <= 0) | (load > adj_cap_max))
    running = cycling | within_capacity | (above_max & (adj_cap_max > 0))

    # Step F. Cycling PLF below min capacity (C12): x = Load / CapMin,
    #         PLF = max(1 - 0.40 * (1 - x), 0.7)  (RESNET Addendum 82 / ResStock, same as ccASHP C11).
    #         RTF = x / PLF while cycling; 1 when modulating or at max.
    plf = np.ones(len(df), dtype=float)
    plf[cycling] = np.maximum(1.0 - 0.40 * (1.0 - plr[cycling]), 0.7)
    rtf = np.where(running, 1.0, 0.0)
    rtf[cycling] = np.minimum(plr[cycling] / plf[cycling], 1.0)

    # Step G. COP: min-capacity COP x PLF when cycling; interpolated between min and max when modulating;
    #         max-capacity COP above max. Then x CapMult / PwrMult (EnergyPlus frost multipliers).
    cop = np.zeros(len(df), dtype=float)
    cop[cycling] = plf[cycling] * cop_at_min[cycling]

    modulation_span = adj_cap_max - adj_cap_min
    mod_fraction = np.ones(len(df), dtype=float)
    positive_span = within_capacity & (modulation_span > 0)
    mod_fraction[positive_span] = (
        (load[positive_span] - adj_cap_min[positive_span])
        / modulation_span[positive_span]
    )
    mod_fraction = np.clip(mod_fraction, 0.0, 1.0)
    cop[within_capacity] = (
        cop_at_min[within_capacity]
        + mod_fraction[within_capacity]
        * (cop_at_max[within_capacity] - cop_at_min[within_capacity])
    )
    cop[above_max & (adj_cap_max > 0)] = cop_at_max[above_max & (adj_cap_max > 0)]
    cop = cop * cap_mult / pwr_mult

    # Step H. Heat delivered by the HP and electric strip backup for the shortfall
    hp_heat_provided = np.minimum(load, adj_cap_max)
    hp_heat_provided = np.where(active, np.maximum(hp_heat_provided, 0.0), 0.0)
    backup_heat = np.where(active, np.maximum(load - adj_cap_max, 0.0), 0.0)

    hp_elec = np.zeros(len(df), dtype=float)
    valid_cop = active & (hp_heat_provided > 0) & (cop > 0)
    hp_elec[valid_cop] = (hp_heat_provided[valid_cop] / KWH_TO_KBTU) / cop[valid_cop]
    backup_elec = backup_heat / KWH_TO_KBTU

    # Step I. Defrost energy, only while the compressor runs, scaled by compressor output and runtime:
    #         0.1528 * rated kW / 1.01667 * 0.058333 * (operating capacity / max capacity) * RTF
    operating_cap = np.where(cycling, adj_cap_min, hp_heat_provided)
    speed_fraction = np.divide(
        operating_cap, adj_cap_max, out=np.zeros(len(df), dtype=float), where=adj_cap_max > 0
    )
    defrost_elec = np.where(
        frosting & running,
        0.1528 * (hp_size_mbh / KWH_TO_KBTU / 1.01667) * 0.058333 * np.clip(speed_fraction, 0.0, 1.0) * rtf,
        0.0,
    )

    df[f"{name}_Heating_CapMax_MBH"] = np.where(active, cap_max, 0.0)
    df[f"{name}_Heating_CapMin_Raw_MBH"] = np.where(active, cap_min_raw, 0.0)
    df[f"{name}_Heating_CapMin_MBH"] = np.where(active, cap_min, 0.0)
    df[f"{name}_Frost_dW"] = frost_dw
    df[f"{name}_Defrost_CapMult"] = cap_mult
    df[f"{name}_Defrost_PwrMult"] = pwr_mult
    df[f"{name}_Heating_AdjCapMax_MBH"] = np.where(active, adj_cap_max, 0.0)
    df[f"{name}_Heating_AdjCapMin_MBH"] = np.where(active, adj_cap_min, 0.0)
    df[f"{name}_Heating_COP_at_MaxCapacity"] = np.where(active, cop_at_max, 0.0)
    df[f"{name}_Heating_COP_at_MinCapacity"] = np.where(active, cop_at_min, 0.0)
    df[f"{name}_Heating_PLR"] = np.where(active, plr, 0.0)
    df[f"{name}_Heating_PLF"] = np.where(active, plf, 0.0)
    df[f"{name}_Heating_RTF"] = np.where(active, rtf, 0.0)
    df[f"{name}_Heating_COP"] = np.where(active, cop, 0.0)
    df[f"{name}_Heating_Provided_MBH"] = hp_heat_provided
    df[f"{name}_BackupHeat_MBH"] = backup_heat
    df[f"{name}_Elec_Heating_kWh"] = hp_elec
    df[f"{name}_Elec_Backup_kWh"] = backup_elec
    df[f"{name}_Mode"] = np.select(
        [~active, active & (load <= adj_cap_max) & (adj_cap_max > 0), active],
        [0, 1, 2],
        default=0,
    )
    df[f"{name}_Elec_Defrost_kWh"] = defrost_elec
    df[f"{name}_Elec_Total_kWh"] = (
        df[f"{name}_Elec_Heating_kWh"]
        + df[f"{name}_Elec_Backup_kWh"]
        + df[f"{name}_Elec_Defrost_kWh"]
    )
    return df


def add_variable_capacity_hp_cooling(
    df: pd.DataFrame,
    hp_size_mbh: float,
    name: str,
    spec: Mapping[str, object],
) -> pd.DataFrame:
    """Cooling energy model for COP King or Mild Master using min/max capacity operation."""
    load = df["SC_MBH"].to_numpy(dtype=float)
    oat = df["OAT_F"].to_numpy(dtype=float)
    active = load > 0

    cap_max = _polynomial_capacity_mbh(oat, hp_size_mbh, spec["cooling_max_capacity_coeffs"])
    cap_min_raw = _polynomial_capacity_mbh(oat, hp_size_mbh, spec["cooling_min_capacity_coeffs"])
    cap_min = np.minimum(cap_min_raw, cap_max)

    cop_at_max = _interp_cop_clamped(
        oat,
        VARIABLE_HP_COOLING_COP_OAT_F,
        np.asarray(spec["cooling_cop_at_max_capacity"], dtype=float),
    )
    cop_at_min = _interp_cop_clamped(
        oat,
        VARIABLE_HP_COOLING_COP_OAT_F,
        np.asarray(spec["cooling_cop_at_min_capacity"], dtype=float),
    )

    plr = np.zeros(len(df), dtype=float)
    valid_min = active & (cap_min > 0)
    plr[valid_min] = load[valid_min] / cap_min[valid_min]
    plr[active & ~valid_min] = np.inf

    cycling = active & (cap_min > 0) & (load < cap_min)
    within_capacity = active & (cap_max > 0) & (load >= cap_min) & (load <= cap_max)
    above_max = active & ((cap_max <= 0) | (load > cap_max))

    # Cooling cycling PLF below minimum capacity (C12): x = CoolingLoad / CoolingCapMin,
    # PLF = max(1 - 0.40 * (1 - x), 0.7), same curve as heating and the ccASHP (C11).
    plf = np.ones(len(df), dtype=float)
    plf[cycling] = np.maximum(1.0 - 0.40 * (1.0 - plr[cycling]), 0.7)

    # Cooling runtime fraction (diagnostic only, same definition as heating, C12):
    #   cycling: RTF = x / PLF (on-time at minimum capacity); modulating or at max: RTF = 1
    rtf = np.where(within_capacity | (above_max & (cap_max > 0)), 1.0, 0.0)
    rtf[cycling] = np.minimum(plr[cycling] / plf[cycling], 1.0)

    cop = np.zeros(len(df), dtype=float)
    cop[cycling] = plf[cycling] * cop_at_min[cycling]

    modulation_span = cap_max - cap_min
    mod_fraction = np.ones(len(df), dtype=float)
    positive_span = within_capacity & (modulation_span > 0)
    mod_fraction[positive_span] = (
        (load[positive_span] - cap_min[positive_span])
        / modulation_span[positive_span]
    )
    mod_fraction = np.clip(mod_fraction, 0.0, 1.0)
    cop[within_capacity] = (
        cop_at_min[within_capacity]
        + mod_fraction[within_capacity]
        * (cop_at_max[within_capacity] - cop_at_min[within_capacity])
    )
    cop[above_max & (cap_max > 0)] = cop_at_max[above_max & (cap_max > 0)]

    cooling_provided = np.where(active, np.minimum(load, cap_max), 0.0)
    cooling_provided = np.maximum(cooling_provided, 0.0)
    unmet_cooling = np.where(active, np.maximum(load - cap_max, 0.0), 0.0)

    hp_elec = np.zeros(len(df), dtype=float)
    valid_cop = active & (cooling_provided > 0) & (cop > 0)
    hp_elec[valid_cop] = (cooling_provided[valid_cop] / KWH_TO_KBTU) / cop[valid_cop]

    df[f"{name}_Cooling_CapMax_MBH"] = np.where(active, cap_max, 0.0)
    df[f"{name}_Cooling_CapMin_Raw_MBH"] = np.where(active, cap_min_raw, 0.0)
    df[f"{name}_Cooling_CapMin_MBH"] = np.where(active, cap_min, 0.0)
    df[f"{name}_Cooling_COP_at_MaxCapacity"] = np.where(active, cop_at_max, 0.0)
    df[f"{name}_Cooling_COP_at_MinCapacity"] = np.where(active, cop_at_min, 0.0)
    df[f"{name}_Cooling_PLR"] = np.where(active, plr, 0.0)
    df[f"{name}_Cooling_PLF"] = np.where(active, plf, 0.0)
    df[f"{name}_Cooling_RTF"] = np.where(active, rtf, 0.0)
    df[f"{name}_Cooling_COP"] = np.where(active, cop, 0.0)
    df[f"{name}_Cooling_TotalCoolingProvided_MBH"] = cooling_provided
    df[f"{name}_Cooling_UnmetLoad_MBH"] = unmet_cooling
    df[f"{name}_Cooling_Elec_kWh"] = hp_elec
    return df


# =============================================================================
# Cost, emissions, and component calculations
# =============================================================================
def add_equipment_costs_and_emissions(df: pd.DataFrame) -> pd.DataFrame:
    """Convert equipment energy use into hourly operating cost and emissions."""
    for afue in (80, 90, 95):
        name = f"Furnace{afue}"
        df[f"{name}_Total_Cost_USD"] = (
            df[f"{name}_Gas"] * df["Hourly_Gas_Price_USD_per_kBtu"]
            + df[f"{name}_Elec_kWh"] * df["Hourly_Elec_Price_USD_per_kWh"]
        )
        df[f"{name}_Total_GHG_lbs"] = (
            df[f"{name}_Gas"] * df["Hourly_Gas_lbs_per_MMBtu"] / 1000
            + df[f"{name}_Elec_kWh"] * df["Hourly_MOER_lbs_per_MWh"] / 1000
        )

    df["HP_CS_Total_Cost_USD"] = df["HP_CS_CanMeetLoad"] * df["HP_CS_Elec_Total_kWh"] * df["Hourly_Elec_Price_USD_per_kWh"]
    df["HP_CS_Total_GHG_lbs"] = df["HP_CS_CanMeetLoad"] * df["HP_CS_Elec_Total_kWh"] * df["Hourly_MOER_lbs_per_MWh"] / 1000

    for name in ("HP_HS", "ccASHP", "COPKing", "MildMaster"):
        total_col = f"{name}_Elec_Total_kWh"
        df[f"{name}_Total_Cost_USD"] = np.where(
            df["SH_MBH"] > 0,
            df[total_col] * df["Hourly_Elec_Price_USD_per_kWh"],
            0.0,
        )
        df[f"{name}_Total_GHG_lbs"] = np.where(
            df["SH_MBH"] > 0,
            df[total_col] * df["Hourly_MOER_lbs_per_MWh"] / 1000,
            0.0,
        )

    return df


def add_base_equipment_components(df: pd.DataFrame) -> pd.DataFrame:
    """Create consistent equipment-level electricity and gas component columns."""
    heating_needed = df["SH_MBH"] > 0

    for afue in (80, 90, 95):
        name = f"Furnace{afue}"
        df[f"{name}_Furnace_Elec_kWh"] = np.where(heating_needed, df[f"{name}_Elec_kWh"], 0.0)
        df[f"{name}_Furnace_Gas_kBtu"] = np.where(heating_needed, df[f"{name}_Gas"], 0.0)

    df["HP_CS_HP_Heating_Elec_kWh"] = np.where(heating_needed, df["HP_CS_Elec_Heating_kWh"], 0.0)
    df["HP_CS_HP_Defrost_Elec_kWh"] = np.where(heating_needed, df["HP_CS_Elec_Defrost_kWh"], 0.0)
    df["HP_CS_HP_Backup_Elec_kWh"] = 0.0

    df["HP_HS_HP_Heating_Elec_kWh"] = np.where(heating_needed, df["HP_HS_Elec_Heating_kWh"], 0.0)
    df["HP_HS_HP_Defrost_Elec_kWh"] = np.where(heating_needed, df["HP_HS_Elec_Defrost_kWh"], 0.0)
    df["HP_HS_HP_Backup_Elec_kWh"] = np.where(heating_needed, df["HP_HS_Elec_Backup_kWh"], 0.0)

    df["ccASHP_HP_Backup_Elec_kWh"] = np.where(heating_needed, df["ccASHP_BackupHeat_MBH"] / KWH_TO_KBTU, 0.0)
    df["ccASHP_HP_Heating_Elec_kWh"] = np.where(
        heating_needed & (df["ccASHP_COP"] > 0),
        ((df["SH_MBH"] - df["ccASHP_BackupHeat_MBH"]) / KWH_TO_KBTU) / df["ccASHP_COP"],
        0.0,
    )
    df["ccASHP_HP_Defrost_Elec_kWh"] = np.where(heating_needed, df["ccASHP_Elec_Defrost_kWh"], 0.0)

    for name in ("COPKing", "MildMaster"):
        df[f"{name}_HP_Heating_Elec_kWh"] = np.where(heating_needed, df[f"{name}_Elec_Heating_kWh"], 0.0)
        df[f"{name}_HP_Defrost_Elec_kWh"] = np.where(heating_needed, df[f"{name}_Elec_Defrost_kWh"], 0.0)
        df[f"{name}_HP_Backup_Elec_kWh"] = np.where(heating_needed, df[f"{name}_Elec_Backup_kWh"], 0.0)
    return df


# =============================================================================
# Strategy calculations
# =============================================================================
def _write_strategy(df: pd.DataFrame, prefix: str, mode, cost, ghg) -> None:
    df[f"{prefix}_Mode"] = mode
    df[f"{prefix}_Cost_USD"] = cost
    df[f"{prefix}_GHG_lbs"] = ghg


def add_system_strategies(df: pd.DataFrame, cfg: BaselineConfig, prefixes: Mapping[str, str]) -> pd.DataFrame:
    """Create hourly mode/cost/GHG columns for the selected baseline and all strategies.

    Fixed hybrid numbering:
        HYB1 = CS HP + furnace
        HYB2 = HS HP + furnace
        HYB3 = ccASHP + furnace
        HYB4 = COP King + furnace
        HYB5 = Mild Master + furnace
    """
    heating_needed = df["SH_MBH"] > 0

    # Furnace-only comparison cases: always write AFUE-80%, AFUE-90%, and AFUE-95%.
    # BASELINE_AFUE does not remove the other furnace cases; it only controls the
    # furnace used by HYB1-HYB5 and the reference baseline for comparison metrics.
    for afue in (80, 90, 95):
        strategy = f"AFUE-{afue}%"
        furnace_name = f"Furnace{afue}"
        _write_strategy(
            df,
            prefixes[strategy],
            np.where(heating_needed, furnace_name, "Off"),
            np.where(heating_needed, df[f"{furnace_name}_Total_Cost_USD"], 0.0),
            np.where(heating_needed, df[f"{furnace_name}_Total_GHG_lbs"], 0.0),
        )

    hp_cs_available = heating_needed & (df["HP_CS_CanMeetLoad"] == 1)
    hp_hs_available = heating_needed & (df["HP_HS_Mode"] == 1)
    cc_available = heating_needed & (df["ccASHP_Mode"] == 1)
    copking_available = heating_needed & (df["COPKing_Mode"] == 1)
    mildmaster_available = heating_needed & (df["MildMaster_Mode"] == 1)

    # Smart-control strategies: HP must be able to meet the full hourly heating load.
    hybrid_definitions = [
        ("HYB1 Smart Control-Cost", "HP_CS", hp_cs_available & (df["HP_CS_Total_Cost_USD"] < df[cfg.hybrid_furnace_cost_col]), "HP_CS_Total_Cost_USD", "HP_CS_Total_GHG_lbs"),
        ("HYB1 Smart Control-Emission", "HP_CS", hp_cs_available & (df["HP_CS_Total_GHG_lbs"] < df[cfg.hybrid_furnace_ghg_col]), "HP_CS_Total_Cost_USD", "HP_CS_Total_GHG_lbs"),
        ("HYB2 Smart Control-Cost", "HP_HS", hp_hs_available & (df["HP_HS_Total_Cost_USD"] < df[cfg.hybrid_furnace_cost_col]), "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),
        ("HYB2 Smart Control-Emission", "HP_HS", hp_hs_available & (df["HP_HS_Total_GHG_lbs"] < df[cfg.hybrid_furnace_ghg_col]), "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),
        ("HYB3 Smart Control-Cost", "ccASHP", cc_available & (df["ccASHP_Total_Cost_USD"] < df[cfg.hybrid_furnace_cost_col]), "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),
        ("HYB3 Smart Control-Emission", "ccASHP", cc_available & (df["ccASHP_Total_GHG_lbs"] < df[cfg.hybrid_furnace_ghg_col]), "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),
        ("HYB4 Smart Control-Cost", "COPKing", copking_available & (df["COPKing_Total_Cost_USD"] < df[cfg.hybrid_furnace_cost_col]), "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),
        ("HYB4 Smart Control-Emission", "COPKing", copking_available & (df["COPKing_Total_GHG_lbs"] < df[cfg.hybrid_furnace_ghg_col]), "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),
        ("HYB5 Smart Control-Cost", "MildMaster", mildmaster_available & (df["MildMaster_Total_Cost_USD"] < df[cfg.hybrid_furnace_cost_col]), "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
        ("HYB5 Smart Control-Emission", "MildMaster", mildmaster_available & (df["MildMaster_Total_GHG_lbs"] < df[cfg.hybrid_furnace_ghg_col]), "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
    ]

    for strategy, hp_mode, use_hp, hp_cost_col, hp_ghg_col in hybrid_definitions:
        _write_strategy(
            df,
            prefixes[strategy],
            np.select([~heating_needed, use_hp, heating_needed], ["Off", hp_mode, cfg.hybrid_furnace_name], default="Off"),
            np.select([~heating_needed, use_hp, heating_needed], [0.0, df[hp_cost_col], df[cfg.hybrid_furnace_cost_col]], default=0.0),
            np.select([~heating_needed, use_hp, heating_needed], [0.0, df[hp_ghg_col], df[cfg.hybrid_furnace_ghg_col]], default=0.0),
        )

    # Fixed-switchover strategies: capacity-first control for ALL HYB1-HYB5.
    #
    # Control sequence for every heating hour:
    #   1. Check whether the applicable HP can meet the full hourly heating load.
    #      If not, use the selected baseline furnace regardless of OAT.
    #   2. If the HP can meet the full load, compare OAT with the switchover setpoint:
    #         OAT > threshold  -> HP
    #         OAT <= threshold -> furnace
    #
    # This prevents a fixed-switchover hybrid from using HP electric backup when
    # the HP itself does not have enough capacity.
    switchover_definitions = [
        # strategy, HP mode, HP full-load availability, OAT threshold, cost column, GHG column
        ("HYB1 Switchover-35°F", "HP_CS", hp_cs_available, 35, "HP_CS_Total_Cost_USD", "HP_CS_Total_GHG_lbs"),
        ("HYB1 Switchover-40°F", "HP_CS", hp_cs_available, 40, "HP_CS_Total_Cost_USD", "HP_CS_Total_GHG_lbs"),
        ("HYB1 Switchover-45°F", "HP_CS", hp_cs_available, 45, "HP_CS_Total_Cost_USD", "HP_CS_Total_GHG_lbs"),

        ("HYB2 Switchover-30°F", "HP_HS", hp_hs_available, 30, "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),
        ("HYB2 Switchover-35°F", "HP_HS", hp_hs_available, 35, "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),
        ("HYB2 Switchover-40°F", "HP_HS", hp_hs_available, 40, "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),
        ("HYB2 Switchover-45°F", "HP_HS", hp_hs_available, 45, "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),

        ("HYB3 Switchover-20°F", "ccASHP", cc_available, 20, "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),
        ("HYB3 Switchover-30°F", "ccASHP", cc_available, 30, "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),
        ("HYB3 Switchover-35°F", "ccASHP", cc_available, 35, "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),
        ("HYB3 Switchover-40°F", "ccASHP", cc_available, 40, "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),

        ("HYB4 Switchover-20°F", "COPKing", copking_available, 20, "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),
        ("HYB4 Switchover-30°F", "COPKing", copking_available, 30, "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),
        ("HYB4 Switchover-35°F", "COPKing", copking_available, 35, "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),
        ("HYB4 Switchover-40°F", "COPKing", copking_available, 40, "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),

        ("HYB5 Switchover-20°F", "MildMaster", mildmaster_available, 20, "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
        ("HYB5 Switchover-30°F", "MildMaster", mildmaster_available, 30, "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
        ("HYB5 Switchover-35°F", "MildMaster", mildmaster_available, 35, "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
        ("HYB5 Switchover-40°F", "MildMaster", mildmaster_available, 40, "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
    ]

    for (
        strategy,
        hp_mode,
        hp_available,
        oat_threshold,
        hp_cost_col,
        hp_ghg_col,
    ) in switchover_definitions:
        use_hp = hp_available & (df["OAT_F"] > oat_threshold)

        _write_strategy(
            df,
            prefixes[strategy],
            np.select(
                [~heating_needed, use_hp, heating_needed],
                ["Off", hp_mode, cfg.hybrid_furnace_name],
                default="Off",
            ),
            np.select(
                [~heating_needed, use_hp, heating_needed],
                [0.0, df[hp_cost_col], df[cfg.hybrid_furnace_cost_col]],
                default=0.0,
            ),
            np.select(
                [~heating_needed, use_hp, heating_needed],
                [0.0, df[hp_ghg_col], df[cfg.hybrid_furnace_ghg_col]],
                default=0.0,
            ),
        )

    # Standalone HP strategies.
    for strategy, hp_mode, hp_cost_col, hp_ghg_col in [
        ("9 HSPF ASHP", "HP_HS", "HP_HS_Total_Cost_USD", "HP_HS_Total_GHG_lbs"),
        ("10.5 HSPF ccASHP", "ccASHP", "ccASHP_Total_Cost_USD", "ccASHP_Total_GHG_lbs"),
        ("COP King", "COPKing", "COPKing_Total_Cost_USD", "COPKing_Total_GHG_lbs"),
        ("Mild Master", "MildMaster", "MildMaster_Total_Cost_USD", "MildMaster_Total_GHG_lbs"),
    ]:
        _write_strategy(
            df,
            prefixes[strategy],
            np.where(heating_needed, hp_mode, "Off"),
            np.where(heating_needed, df[hp_cost_col], 0.0),
            np.where(heating_needed, df[hp_ghg_col], 0.0),
        )

    return df


def step_backup_heater_demand_kw(backup_elec_kwh) -> np.ndarray:
    """Convert hourly backup-heater electricity use into stepped demand, kW.

    Backup electric resistance heater staging:
        0 kWh           -> 0 kW
        0 < kWh <= 5    -> 5 kW
        5 < kWh <= 10   -> 10 kW
        10 < kWh <= 15  -> 15 kW
        15 < kWh <= 20  -> 20 kW
        kWh > 20        -> 20 kW maximum

    The model uses one-hour timesteps, so non-backup kWh is treated as average
    hourly kW for demand summaries. Only the backup component is converted to
    staged demand.
    """
    values = np.asarray(backup_elec_kwh, dtype=float)
    values = np.nan_to_num(values, nan=0.0, posinf=0.0, neginf=0.0)

    demand = np.zeros_like(values, dtype=float)
    active = values > 0
    demand[active] = np.ceil(values[active] / BACKUP_HEATER_STEP_KW) * BACKUP_HEATER_STEP_KW
    demand[active] = np.minimum(demand[active], BACKUP_HEATER_MAX_KW)

    return demand

def add_strategy_energy_components(df: pd.DataFrame, prefixes: Mapping[str, str]) -> pd.DataFrame:
    """Create hourly electricity/gas component columns for every strategy."""
    equipment_elec_cols = {
        "Furnace80": {"Furnace": "Furnace80_Furnace_Elec_kWh"},
        "Furnace90": {"Furnace": "Furnace90_Furnace_Elec_kWh"},
        "Furnace95": {"Furnace": "Furnace95_Furnace_Elec_kWh"},
        "HP_CS": {"HP_Heating": "HP_CS_HP_Heating_Elec_kWh", "HP_Defrost": "HP_CS_HP_Defrost_Elec_kWh", "HP_Backup": None},
        "HP_HS": {"HP_Heating": "HP_HS_HP_Heating_Elec_kWh", "HP_Defrost": "HP_HS_HP_Defrost_Elec_kWh", "HP_Backup": "HP_HS_HP_Backup_Elec_kWh"},
        "ccASHP": {"HP_Heating": "ccASHP_HP_Heating_Elec_kWh", "HP_Defrost": "ccASHP_HP_Defrost_Elec_kWh", "HP_Backup": "ccASHP_HP_Backup_Elec_kWh"},
        "COPKing": {"HP_Heating": "COPKing_HP_Heating_Elec_kWh", "HP_Defrost": "COPKing_HP_Defrost_Elec_kWh", "HP_Backup": "COPKing_HP_Backup_Elec_kWh"},
        "MildMaster": {"HP_Heating": "MildMaster_HP_Heating_Elec_kWh", "HP_Defrost": "MildMaster_HP_Defrost_Elec_kWh", "HP_Backup": "MildMaster_HP_Backup_Elec_kWh"},
    }
    equipment_gas_cols = {
        "Furnace80": "Furnace80_Furnace_Gas_kBtu",
        "Furnace90": "Furnace90_Furnace_Gas_kBtu",
        "Furnace95": "Furnace95_Furnace_Gas_kBtu",
    }
    elec_components = [
        "Furnace",
        "HP_Heating",
        "HP_Defrost",
        "HP_Backup",
        "AC_Cooling",
        "HP_CS_Cooling",
        "HP_HS_Cooling",
        "ccASHP_Cooling",
        "COPKing_Cooling",
        "MildMaster_Cooling",
    ]

    heating_elec_components = [
        "Furnace",
        "HP_Heating",
        "HP_Defrost",
        "HP_Backup",
    ]

    # All three furnace-only AFUE cases receive central-AC cooling.
    furnace_only_prefixes = {
        prefix
        for strategy, prefix in prefixes.items()
        if strategy.startswith("AFUE-")
    }

    # Fixed hybrid numbering:
    # HYB1 = CS HP, HYB2 = HS HP, HYB3 = ccASHP,
    # HYB4 = COP King, HYB5 = Mild Master.
    hyb1_cs_cooling_prefixes = {
        prefix for prefix in prefixes.values() if "_HYB1_" in prefix
    }

    ashp_hs_cooling_prefixes = {prefixes["9 HSPF ASHP"]}
    ashp_hs_cooling_prefixes.update(
        prefix for prefix in prefixes.values() if "_HYB2_" in prefix
    )

    ccashp_cooling_prefixes = {
        prefix for prefix in prefixes.values() if "_HYB3_" in prefix
    }
    ccashp_cooling_prefixes.add(prefixes["10.5 HSPF ccASHP"])

    copking_cooling_prefixes = {prefixes["COP King"]}
    copking_cooling_prefixes.update(
        prefix for prefix in prefixes.values() if "_HYB4_" in prefix
    )

    mildmaster_cooling_prefixes = {prefixes["Mild Master"]}
    mildmaster_cooling_prefixes.update(
        prefix for prefix in prefixes.values() if "_HYB5_" in prefix
    )

    for prefix in prefixes.values():
        mode_col = f"{prefix}_Mode"

        for component in elec_components:
            out_col = f"{prefix}_{component}_Elec_kWh"
            df[out_col] = 0.0

            if component == "AC_Cooling":
                if prefix in furnace_only_prefixes:
                    df[out_col] = df["AC_Cooling_Elec_kWh"]
                continue
            
            if component == "HP_CS_Cooling":
                if prefix in hyb1_cs_cooling_prefixes:
                    df[out_col] = df["HP_CS_Cooling_Elec_kWh"]
                continue

            if component == "HP_HS_Cooling":
                if prefix in ashp_hs_cooling_prefixes:
                    df[out_col] = df["HP_HS_Cooling_Elec_kWh"]
                continue

            if component == "ccASHP_Cooling":
                if prefix in ccashp_cooling_prefixes:
                    df[out_col] = df["ccASHP_Cooling_Elec_kWh"]
                continue

            if component == "COPKing_Cooling":
                if prefix in copking_cooling_prefixes:
                    df[out_col] = df["COPKing_Cooling_Elec_kWh"]
                continue

            if component == "MildMaster_Cooling":
                if prefix in mildmaster_cooling_prefixes:
                    df[out_col] = df["MildMaster_Cooling_Elec_kWh"]
                continue
            
            for equipment, component_map in equipment_elec_cols.items():
                source_col = component_map.get(component)
                if source_col is not None:
                    df[out_col] += np.where(df[mode_col] == equipment, df[source_col], 0.0)

        # Create demand columns.
        # For one-hour timesteps, non-backup kWh is treated as average kW.
        # Backup heater demand uses staged on/off electric resistance capacity.
        for component in elec_components:
            if component == "HP_Backup":
                df[f"{prefix}_HP_Backup_Elec_Demand_kW"] = step_backup_heater_demand_kw(
                    df[f"{prefix}_HP_Backup_Elec_kWh"]
                )
            else:
                df[f"{prefix}_{component}_Elec_Demand_kW"] = df[f"{prefix}_{component}_Elec_kWh"]

        # Keep the original annual electricity-energy calculation unchanged.
        df[f"{prefix}_Total_Elec_kWh"] = sum(
            df[f"{prefix}_{component}_Elec_kWh"] for component in elec_components
        )

        # Heating-only electricity demand excludes cooling.
        df[f"{prefix}_Heating_Elec_Demand_kW"] = sum(
            df[f"{prefix}_{component}_Elec_Demand_kW"] for component in heating_elec_components
        )

        # Cooling-only electricity demand 
        df[f"{prefix}_Cooling_Elec_Demand_kW"] = sum(
            df[f"{prefix}_{component}_Elec_Demand_kW"]
            for component in ["AC_Cooling", "HP_CS_Cooling", "HP_HS_Cooling", "ccASHP_Cooling", "COPKing_Cooling", "MildMaster_Cooling"]
        )

        # Total electricity demand includes heating + cooling, but with staged backup demand.
        df[f"{prefix}_Total_Elec_Demand_kW"] = df[f"{prefix}_Heating_Elec_Demand_kW"] + sum(
            df[f"{prefix}_{component}_Elec_Demand_kW"]
            for component in ["AC_Cooling", "HP_CS_Cooling", "HP_HS_Cooling", "ccASHP_Cooling", "COPKing_Cooling", "MildMaster_Cooling"]
        )

        df[f"{prefix}_Furnace_Gas_kBtu"] = 0.0
        for equipment, source_col in equipment_gas_cols.items():
            df[f"{prefix}_Furnace_Gas_kBtu"] += np.where(df[mode_col] == equipment, df[source_col], 0.0)
        df[f"{prefix}_Total_Gas_kBtu"] = df[f"{prefix}_Furnace_Gas_kBtu"]

    return df


# =============================================================================
# Annual summaries
# =============================================================================
def summarize_annual_energy(df: pd.DataFrame, prefixes: Mapping[str, str]) -> pd.DataFrame:
    rows = []
    for strategy, prefix in prefixes.items():
        heating_elec_kwh = (
            df[f"{prefix}_HP_Heating_Elec_kWh"].sum()
            + df[f"{prefix}_HP_Backup_Elec_kWh"].sum()
            + df[f"{prefix}_HP_Defrost_Elec_kWh"].sum()
            + df[f"{prefix}_Furnace_Elec_kWh"].sum()
        )
        ac_cooling_kwh = df[f"{prefix}_AC_Cooling_Elec_kWh"].sum()
        hp_cs_cooling_kwh = df[f"{prefix}_HP_CS_Cooling_Elec_kWh"].sum()
        hp_hs_cooling_kwh = df[f"{prefix}_HP_HS_Cooling_Elec_kWh"].sum()
        ccashp_cooling_kwh = df[f"{prefix}_ccASHP_Cooling_Elec_kWh"].sum()
        copking_cooling_kwh = df[f"{prefix}_COPKing_Cooling_Elec_kWh"].sum()
        mildmaster_cooling_kwh = df[f"{prefix}_MildMaster_Cooling_Elec_kWh"].sum()
        gas_kbtu = df[f"{prefix}_Total_Gas_kBtu"].sum()

        heating_elec_kbtu = heating_elec_kwh * KWH_TO_KBTU
        ac_cooling_kbtu = ac_cooling_kwh * KWH_TO_KBTU
        hp_cs_cooling_kbtu = hp_cs_cooling_kwh * KWH_TO_KBTU
        hp_hs_cooling_kbtu = hp_hs_cooling_kwh * KWH_TO_KBTU
        ccashp_cooling_kbtu = ccashp_cooling_kwh * KWH_TO_KBTU
        copking_cooling_kbtu = copking_cooling_kwh * KWH_TO_KBTU
        mildmaster_cooling_kbtu = mildmaster_cooling_kwh * KWH_TO_KBTU
        total_elec_kbtu = (
            heating_elec_kbtu
            + ac_cooling_kbtu
            + hp_cs_cooling_kbtu
            + hp_hs_cooling_kbtu
            + ccashp_cooling_kbtu
            + copking_cooling_kbtu
            + mildmaster_cooling_kbtu
        )

        rows.append(
            {
                "Strategy": strategy,
                "Annual_Heating_Electricity_kBtu": heating_elec_kbtu,
                "Annual_AC_Cooling_Electricity_kBtu": ac_cooling_kbtu,
                "Annual_HP_CS_Cooling_Electricity_kBtu": hp_cs_cooling_kbtu,
                "Annual_HP_HS_Cooling_Electricity_kBtu": hp_hs_cooling_kbtu,
                "Annual_ccASHP_Cooling_Electricity_kBtu": ccashp_cooling_kbtu,
                "Annual_COPKing_Cooling_Electricity_kBtu": copking_cooling_kbtu,
                "Annual_MildMaster_Cooling_Electricity_kBtu": mildmaster_cooling_kbtu,
                "Annual_Electricity_kBtu": total_elec_kbtu,
                "Annual_Gas_kBtu": gas_kbtu,
                "Annual_Total_kBtu": total_elec_kbtu + gas_kbtu,
            }
        )

    return pd.DataFrame(rows)


def summarize_annual_electricity(df: pd.DataFrame, prefixes: Mapping[str, str]) -> pd.DataFrame:
    rows = []
    for strategy, prefix in prefixes.items():
        hp_heating = df[f"{prefix}_HP_Heating_Elec_kWh"].sum()
        backup = df[f"{prefix}_HP_Backup_Elec_kWh"].sum()
        defrost = df[f"{prefix}_HP_Defrost_Elec_kWh"].sum()
        furnace = df[f"{prefix}_Furnace_Elec_kWh"].sum()
        ac_cooling = df[f"{prefix}_AC_Cooling_Elec_kWh"].sum()
        hp_cs_cooling = df[f"{prefix}_HP_CS_Cooling_Elec_kWh"].sum()
        hp_hs_cooling = df[f"{prefix}_HP_HS_Cooling_Elec_kWh"].sum()
        ccashp_cooling = df[f"{prefix}_ccASHP_Cooling_Elec_kWh"].sum()
        copking_cooling = df[f"{prefix}_COPKing_Cooling_Elec_kWh"].sum()
        mildmaster_cooling = df[f"{prefix}_MildMaster_Cooling_Elec_kWh"].sum()

        rows.append(
            {
                "Strategy": strategy,
                "Annual_HP_Heating_kWh": hp_heating,
                "Annual_Backup_Heater_kWh": backup,
                "Annual_Defrost_kWh": defrost,
                "Annual_Furnace_kWh": furnace,
                "Annual_AC_Cooling_kWh": ac_cooling,
                "Annual_HP_CS_Cooling_kWh": hp_cs_cooling,
                "Annual_HP_HS_Cooling_kWh": hp_hs_cooling,
                "Annual_ccASHP_Cooling_kWh": ccashp_cooling,
                "Annual_COPKing_Cooling_kWh": copking_cooling,
                "Annual_MildMaster_Cooling_kWh": mildmaster_cooling,
                "Annual_Total_Electricity_kWh": (
                    hp_heating
                    + backup
                    + defrost
                    + furnace
                    + ac_cooling
                    + hp_cs_cooling
                    + hp_hs_cooling
                    + ccashp_cooling
                    + copking_cooling
                    + mildmaster_cooling
                ),
            }
        )
    return pd.DataFrame(rows)


def summarize_peak_demand(df: pd.DataFrame, prefixes: Mapping[str, str], fuel: str) -> pd.DataFrame:
    if fuel == "electricity":
        suffix = "Total_Elec_Demand_kW"
        value_name = "Peak_Hourly_Total_Electricity_Demand_kW"
        extra = {}
    elif fuel == "heating_electricity":
        suffix = "Heating_Elec_Demand_kW"
        value_name = "Peak_Hourly_Heating_Electricity_Demand_kW"
        extra = {}
    elif fuel == "cooling_electricity":
        suffix = "Cooling_Elec_Demand_kW"
        value_name = "Peak_Hourly_Cooling_Electricity_Demand_kW"
        extra = {}
    elif fuel == "gas":
        suffix = "Total_Gas_kBtu"
        value_name = "Peak_Hourly_Total_Gas_Demand_kBtuh"
        extra = {"Peak_Hourly_Total_Gas_Demand_MBtuh": lambda v: v / 1000}
    else:
        raise ValueError("fuel must be 'electricity', 'heating_electricity', or 'gas'.")

    rows = []
    for strategy, prefix in prefixes.items():
        col = f"{prefix}_{suffix}"
        peak_value = df[col].max()
        peak_idx = df[col].idxmax()
        row = {
            "Strategy": strategy,
            value_name: peak_value,
            "Peak_Hour_Index": peak_idx,
            "Peak_Hour": df.loc[peak_idx, "Hour"],
            "Peak_OAT_F": df.loc[peak_idx, "OAT_F"],
            "Peak_SH_MBH": df.loc[peak_idx, "SH_MBH"],
            "Peak_SC_MBH": df.loc[peak_idx, "SC_MBH"],
            "Peak_HP_Backup_Elec_kWh": df.loc[peak_idx, f"{prefix}_HP_Backup_Elec_kWh"],
            "Peak_HP_Backup_Elec_Demand_kW": df.loc[peak_idx, f"{prefix}_HP_Backup_Elec_Demand_kW"],
        }
        for name, func in extra.items():
            row[name] = func(peak_value)
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_annual_cost(df: pd.DataFrame, prefixes: Mapping[str, str]) -> pd.DataFrame:
    rows = []
    hp_modes = ["HP_CS", "HP_HS", "ccASHP", "COPKing", "MildMaster"]
    furnace_modes = ["Furnace80", "Furnace90", "Furnace95"]

    for strategy, prefix in prefixes.items():
        mode_col = f"{prefix}_Mode"
        cost_col = f"{prefix}_Cost_USD"

        # Heating cost from existing strategy logic
        hp_cost = np.where(df[mode_col].isin(hp_modes), df[cost_col], 0.0).sum()
        furnace_cost = np.where(df[mode_col].isin(furnace_modes), df[cost_col], 0.0).sum()

        # Cooling cost from AC electricity consumption
        ac_cooling_elec_col = f"{prefix}_AC_Cooling_Elec_kWh"
        ac_cooling_elec_kwh = df.get(ac_cooling_elec_col, 0.0)

        ac_cooling_cost = (
            ac_cooling_elec_kwh * df["Hourly_Elec_Price_USD_per_kWh"]
        ).sum()

        # Cooling cost from cooling-sized HP electricity consumption
        hp_cs_cooling_elec_col = f"{prefix}_HP_CS_Cooling_Elec_kWh"
        hp_cs_cooling_elec_kwh = df.get(hp_cs_cooling_elec_col, 0.0)

        hp_cs_cooling_cost = (
            hp_cs_cooling_elec_kwh * df["Hourly_Elec_Price_USD_per_kWh"]
        ).sum()

        # Cooling cost from heating-sized HP electricity consumption
        hp_hs_cooling_elec_col = f"{prefix}_HP_HS_Cooling_Elec_kWh"
        hp_hs_cooling_elec_kwh = df.get(hp_hs_cooling_elec_col, 0.0)

        hp_hs_cooling_cost = (
            hp_hs_cooling_elec_kwh * df["Hourly_Elec_Price_USD_per_kWh"]
        ).sum()

        # Cooling cost from cold-climate ASHP electricity consumption
        ccashp_cooling_elec_col = f"{prefix}_ccASHP_Cooling_Elec_kWh"
        ccashp_cooling_elec_kwh = df.get(ccashp_cooling_elec_col, 0.0)

        ccashp_cooling_cost = (
            ccashp_cooling_elec_kwh * df["Hourly_Elec_Price_USD_per_kWh"]
        ).sum()

        copking_cooling_elec_kwh = df.get(f"{prefix}_COPKing_Cooling_Elec_kWh", 0.0)
        copking_cooling_cost = (
            copking_cooling_elec_kwh * df["Hourly_Elec_Price_USD_per_kWh"]
        ).sum()

        mildmaster_cooling_elec_kwh = df.get(f"{prefix}_MildMaster_Cooling_Elec_kWh", 0.0)
        mildmaster_cooling_cost = (
            mildmaster_cooling_elec_kwh * df["Hourly_Elec_Price_USD_per_kWh"]
        ).sum()

        rows.append(
            {
                "Strategy": strategy,
                "Heat_Pump_Annual_Cost_USD": hp_cost,
                "Furnace_Annual_Cost_USD": furnace_cost,
                "AC_Cooling_Annual_Cost_USD": ac_cooling_cost,
                "HP_CS_Cooling_Annual_Cost_USD": hp_cs_cooling_cost,
                "HP_HS_Cooling_Annual_Cost_USD": hp_hs_cooling_cost,
                "ccASHP_Cooling_Annual_Cost_USD": ccashp_cooling_cost,
                "COPKing_Cooling_Annual_Cost_USD": copking_cooling_cost,
                "MildMaster_Cooling_Annual_Cost_USD": mildmaster_cooling_cost,
                "Total_Annual_Cost_USD": (
                    hp_cost
                    + furnace_cost
                    + ac_cooling_cost
                    + hp_cs_cooling_cost
                    + hp_hs_cooling_cost
                    + ccashp_cooling_cost
                    + copking_cooling_cost
                    + mildmaster_cooling_cost
                ),
            }
        )

    return pd.DataFrame(rows)


def summarize_annual_emissions(df: pd.DataFrame, prefixes: Mapping[str, str]) -> pd.DataFrame:
    rows = []

    for strategy, prefix in prefixes.items():
        hp_elec_kwh = (
            df[f"{prefix}_HP_Heating_Elec_kWh"]
            + df[f"{prefix}_HP_Backup_Elec_kWh"]
            + df[f"{prefix}_HP_Defrost_Elec_kWh"]
        )

        hp_emissions = (
            hp_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        furnace_gas_emissions = (
            df[f"{prefix}_Furnace_Gas_kBtu"]
            * df["Hourly_Gas_lbs_per_MMBtu"]
            / 1000
        ).sum()

        furnace_elec_emissions = (
            df[f"{prefix}_Furnace_Elec_kWh"]
            * df["Hourly_MOER_lbs_per_MWh"]
            / 1000
        ).sum()

        furnace_emissions = furnace_gas_emissions + furnace_elec_emissions

        # Cooling emissions from AC electricity consumption
        ac_cooling_elec_col = f"{prefix}_AC_Cooling_Elec_kWh"
        ac_cooling_elec_kwh = df.get(ac_cooling_elec_col, 0.0)

        ac_cooling_emissions = (
            ac_cooling_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        # Cooling emissions from cooling-sized HP electricity consumption
        hp_cs_cooling_elec_col = f"{prefix}_HP_CS_Cooling_Elec_kWh"
        hp_cs_cooling_elec_kwh = df.get(hp_cs_cooling_elec_col, 0.0)

        hp_cs_cooling_emissions = (
            hp_cs_cooling_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        # Cooling emissions from heating-sized HP electricity consumption
        hp_hs_cooling_elec_col = f"{prefix}_HP_HS_Cooling_Elec_kWh"
        hp_hs_cooling_elec_kwh = df.get(hp_hs_cooling_elec_col, 0.0)

        hp_hs_cooling_emissions = (
            hp_hs_cooling_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        # Cooling emissions from cold-climate ASHP electricity consumption
        ccashp_cooling_elec_col = f"{prefix}_ccASHP_Cooling_Elec_kWh"
        ccashp_cooling_elec_kwh = df.get(ccashp_cooling_elec_col, 0.0)

        ccashp_cooling_emissions = (
            ccashp_cooling_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        copking_cooling_elec_kwh = df.get(f"{prefix}_COPKing_Cooling_Elec_kWh", 0.0)
        copking_cooling_emissions = (
            copking_cooling_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        mildmaster_cooling_elec_kwh = df.get(f"{prefix}_MildMaster_Cooling_Elec_kWh", 0.0)
        mildmaster_cooling_emissions = (
            mildmaster_cooling_elec_kwh * df["Hourly_MOER_lbs_per_MWh"] / 1000
        ).sum()

        rows.append(
            {
                "Strategy": strategy,
                "Heat_Pump_Annual_Emissions_lbs_CO2": hp_emissions,
                "Furnace_Annual_Emissions_lbs_CO2": furnace_emissions,
                "AC_Cooling_Annual_Emissions_lbs_CO2": ac_cooling_emissions,
                "HP_CS_Cooling_Annual_Emissions_lbs_CO2": hp_cs_cooling_emissions,
                "HP_HS_Cooling_Annual_Emissions_lbs_CO2": hp_hs_cooling_emissions,
                "ccASHP_Cooling_Annual_Emissions_lbs_CO2": ccashp_cooling_emissions,
                "COPKing_Cooling_Annual_Emissions_lbs_CO2": copking_cooling_emissions,
                "MildMaster_Cooling_Annual_Emissions_lbs_CO2": mildmaster_cooling_emissions,
                "Total_Annual_Emissions_lbs_CO2": (
                    hp_emissions
                    + furnace_emissions
                    + ac_cooling_emissions
                    + hp_cs_cooling_emissions
                    + hp_hs_cooling_emissions
                    + ccashp_cooling_emissions
                    + copking_cooling_emissions
                    + mildmaster_cooling_emissions
                ),
            }
        )

    out = pd.DataFrame(rows)

    numeric_cols = [
        "Heat_Pump_Annual_Emissions_lbs_CO2",
        "Furnace_Annual_Emissions_lbs_CO2",
        "AC_Cooling_Annual_Emissions_lbs_CO2",
        "HP_CS_Cooling_Annual_Emissions_lbs_CO2",
        "HP_HS_Cooling_Annual_Emissions_lbs_CO2",
        "ccASHP_Cooling_Annual_Emissions_lbs_CO2",
        "COPKing_Cooling_Annual_Emissions_lbs_CO2",
        "MildMaster_Cooling_Annual_Emissions_lbs_CO2",
        "Total_Annual_Emissions_lbs_CO2",
    ]

    out[numeric_cols] = out[numeric_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)

    return out


def summarize_baseline_differences(
    annual_cost: pd.DataFrame,
    annual_emissions: pd.DataFrame,
    installed_costs: Mapping[str, float],
    baseline_system: str,
) -> pd.DataFrame:
    diff = annual_cost[["Strategy", "Total_Annual_Cost_USD"]].merge(
        annual_emissions[["Strategy", "Total_Annual_Emissions_lbs_CO2"]],
        on="Strategy",
        how="inner",
    )

    baseline = diff.loc[diff["Strategy"] == baseline_system]
    if baseline.empty:
        raise ValueError(f"Baseline system '{baseline_system}' was not found in annual summaries.")

    baseline_cost = baseline["Total_Annual_Cost_USD"].iloc[0]
    baseline_emissions = baseline["Total_Annual_Emissions_lbs_CO2"].iloc[0]

    diff["Annual_Cost_Difference_vs_Baseline_USD"] = diff["Total_Annual_Cost_USD"] - baseline_cost
    diff["Annual_Emissions_Difference_vs_Baseline_lbs_CO2"] = diff["Total_Annual_Emissions_lbs_CO2"] - baseline_emissions
    diff["Annual_Cost_Savings_vs_Baseline_USD"] = -diff["Annual_Cost_Difference_vs_Baseline_USD"]
    diff["Annual_Emissions_Reduction_vs_Baseline_lbs_CO2"] = -diff["Annual_Emissions_Difference_vs_Baseline_lbs_CO2"]
    diff["Annual_Cost_Difference_vs_Baseline_pct"] = np.where(
        baseline_cost != 0,
        diff["Annual_Cost_Difference_vs_Baseline_USD"] / baseline_cost * 100,
        np.nan,
    )
    diff["Annual_Emissions_Difference_vs_Baseline_pct"] = np.where(
        baseline_emissions != 0,
        diff["Annual_Emissions_Difference_vs_Baseline_lbs_CO2"] / baseline_emissions * 100,
        np.nan,
    )

    # Total installed cost is assembled from equipment-level total cost columns.
    # Incremental installed cost is therefore always the strategy total minus the
    # selected baseline-system total, for furnace-only and hybrid/HP strategies alike.
    diff["Total_Installed_Cost_USD"] = diff["Strategy"].map(installed_costs)
    if diff["Total_Installed_Cost_USD"].isna().any():
        missing_strategies = diff.loc[
            diff["Total_Installed_Cost_USD"].isna(), "Strategy"
        ].tolist()
        raise KeyError(
            "Installed cost was not defined for strategy/strategies: "
            + ", ".join(missing_strategies)
        )

    if baseline_system not in installed_costs:
        raise KeyError(
            f"Installed cost for baseline system '{baseline_system}' was not defined."
        )

    baseline_installed_cost = float(installed_costs[baseline_system])
    diff["Baseline_Total_Installed_Cost_USD"] = baseline_installed_cost
    diff["Incremental_Installed_Cost_vs_Baseline_USD"] = (
        diff["Total_Installed_Cost_USD"] - baseline_installed_cost
    )
    diff["Incremental_Life_Cycle_Cost_vs_Baseline_USD"] = (
        diff["Incremental_Installed_Cost_vs_Baseline_USD"]
        + ANALYSIS_PERIOD_YEARS * diff["Annual_Cost_Difference_vs_Baseline_USD"]
    )
    diff["Incremental_Lifetime_Relative_GHG_vs_Baseline_ton_CO2"] = (
        ANALYSIS_PERIOD_YEARS * LBS_TO_TON * diff["Annual_Emissions_Difference_vs_Baseline_lbs_CO2"]
    )
    diff["Lifetime_CO2_Reduction_vs_Baseline_ton"] = np.where(
        diff["Incremental_Lifetime_Relative_GHG_vs_Baseline_ton_CO2"] < 0,
        -diff["Incremental_Lifetime_Relative_GHG_vs_Baseline_ton_CO2"],
        0.0,
    )
    diff["Life_Cycle_Cost_per_Ton_CO2_Reduced_vs_Baseline_USD_per_ton"] = np.where(
        diff["Lifetime_CO2_Reduction_vs_Baseline_ton"] > 0,
        diff["Incremental_Life_Cycle_Cost_vs_Baseline_USD"] / diff["Lifetime_CO2_Reduction_vs_Baseline_ton"],
        0.0,
    )
    diff["Life_Cycle_Cost_per_Ton_CO2_Reduced_vs_Baseline_USD_per_ton"] = (
        diff["Life_Cycle_Cost_per_Ton_CO2_Reduced_vs_Baseline_USD_per_ton"]
        .replace([np.inf, -np.inf], np.nan)
        .fillna(0.0)
    )
    return diff

def summarize_all_annual_data(
    annual_energy: pd.DataFrame,
    annual_electricity: pd.DataFrame,
    annual_cost: pd.DataFrame,
    annual_emissions: pd.DataFrame,
    annual_diff: pd.DataFrame,
    peak_heating_electricity: pd.DataFrame,
    peak_cooling_electricity: pd.DataFrame,
    peak_gas: pd.DataFrame,
    peak_electricity: pd.DataFrame,
) -> pd.DataFrame:
    """Merge annual results and annual peak-demand results into one strategy-level summary table."""
    combined = annual_energy.copy()

    # Merge regular annual summary tables.
    for table in [annual_electricity, annual_cost, annual_emissions, annual_diff]:
        columns_to_add = [
            "Strategy",
            *[
                column
                for column in table.columns
                if column != "Strategy" and column not in combined.columns
            ],
        ]
        combined = combined.merge(table[columns_to_add], on="Strategy", how="left")

    # Add annual peak heating electricity demand.
    peak_heating = peak_heating_electricity[
        ["Strategy", "Peak_Hourly_Heating_Electricity_Demand_kW"]
    ].rename(
        columns={
            "Peak_Hourly_Heating_Electricity_Demand_kW": "Annual_Peak_Heating_Electricity_Demand_kW"
        }
    )

    # Add annual peak cooling electricity demand.
    peak_cooling = peak_cooling_electricity[
        ["Strategy", "Peak_Hourly_Cooling_Electricity_Demand_kW"]
    ].rename(
        columns={
            "Peak_Hourly_Cooling_Electricity_Demand_kW": "Annual_Peak_Cooling_Electricity_Demand_kW"
        }
    )

    # Add annual peak gas demand.
    peak_gas_summary = peak_gas[
        [
            "Strategy",
            "Peak_Hourly_Total_Gas_Demand_kBtuh",
            "Peak_Hourly_Total_Gas_Demand_MBtuh",
        ]
    ].rename(
        columns={
            "Peak_Hourly_Total_Gas_Demand_kBtuh": "Annual_Peak_Total_Gas_Demand_kBtuh",
            "Peak_Hourly_Total_Gas_Demand_MBtuh": "Annual_Peak_Total_Gas_Demand_MBtuh",
        }
    )

    # Add annual peak total electricity demand.
    peak_total_electricity = peak_electricity[
        ["Strategy", "Peak_Hourly_Total_Electricity_Demand_kW"]
    ].rename(
        columns={
            "Peak_Hourly_Total_Electricity_Demand_kW": "Annual_Peak_Total_Electricity_Demand_kW"
        }
    )

    for peak_table in [
        peak_heating,
        peak_cooling,
        peak_gas_summary,
        peak_total_electricity,
    ]:
        combined = combined.merge(peak_table, on="Strategy", how="left")

    return combined

def save_summary_tables(output_dir: Path, tables: Mapping[str, pd.DataFrame], baseline_system: str) -> None:
    """Save annual summary tables using the original filenames where practical."""
    output_dir.mkdir(parents=True, exist_ok=True)
    tables["annual_energy"].to_csv(output_dir / "Annual_HVAC_Energy_by_Fuel_and_End_Use_kBtu.csv", index=False)
    tables["annual_electricity"].to_csv(output_dir / "Annual_Electricity_Consumption_by_End_Use.csv", index=False)
    tables["peak_electricity"].to_csv(output_dir / "Peak_Hourly_Total_Electricity_Demand_by_Strategy.csv", index=False)
    tables["peak_heating_electricity"].to_csv(output_dir / "Peak_Hourly_Heating_Electricity_Demand_by_Strategy.csv", index=False)
    tables["peak_cooling_electricity"].to_csv(output_dir / "Peak_Hourly_Cooling_Electricity_Demand_by_Strategy.csv",index=False,)
    tables["peak_gas"].to_csv(output_dir / "Peak_Hourly_Total_Gas_Demand_by_Strategy.csv", index=False)
    tables["annual_cost"].to_csv(output_dir / "Annual_HVAC_Operating_Cost_by_Equipment_and_End_Use.csv", index=False)
    tables["annual_emissions"].to_csv(output_dir / "Annual_Marginal_Operating_Emissions_by_Equipment.csv", index=False)

    baseline_tag = baseline_system.replace("%", "pct").replace(" ", "_")
    tables["annual_diff"].to_csv(output_dir / f"Annual_Difference_and_LCC_vs_{baseline_tag}.csv", index=False)
    tables["annual_summary"].to_csv(output_dir / "Data_Summary.csv",index=False)


# =============================================================================
# Plotting helpers
# =============================================================================
def _prepare_axis(ax, title: str, ylabel: str, labels: Iterable[str]) -> None:
    labels = list(labels)
    ax.set_title(title, fontsize=16, fontweight="bold", pad=12)
    ax.set_ylabel(ylabel, fontsize=14, fontweight="bold")
    ax.set_xticks(np.arange(len(labels)))
    ax.set_xticklabels(labels, rotation=50, ha="right", fontweight="bold")
    ax.grid(axis="y", alpha=0.3)


def _format_plot_label(value: float, dollar_axis: bool = False, decimals: int = 0) -> str:
    """Format a bar-label value for plot annotations."""
    if pd.isna(value) or np.isinf(value):
        value = 0.0

    if dollar_axis:
        return f"${value:,.{decimals}f}"

    return f"{value:,.{decimals}f}"


def _add_single_bar_labels(
    ax,
    bars,
    values: Iterable[float],
    dollar_axis: bool = False,
    decimals: int = 0,
    positive_offset: float = 0.02,
    negative_offset: float = 0.02,
) -> None:
    """Add one numeric label to each simple bar, above positive bars and below negative bars."""
    y_min, y_max = ax.get_ylim()
    y_range = y_max - y_min if y_max != y_min else 1.0
    pos_pad = positive_offset * y_range
    neg_pad = negative_offset * y_range

    for bar, value in zip(bars, values):
        value = 0.0 if pd.isna(value) or np.isinf(value) else float(value)
        x = bar.get_x() + bar.get_width() / 2
        if value >= 0:
            y = value + pos_pad
            va = "bottom"
        else:
            y = value - neg_pad
            va = "top"

        ax.text(
            x,
            y,
            _format_plot_label(value, dollar_axis=dollar_axis, decimals=decimals),
            ha="center",
            va=va,
            fontsize=8,
            fontweight="bold",
            rotation=0,
        )


def _add_stacked_total_labels(
    ax,
    x: np.ndarray,
    totals: np.ndarray,
    dollar_axis: bool = False,
    decimals: int = 0,
) -> None:
    """Add total labels above every stacked-bar column."""
    y_min, y_max = ax.get_ylim()
    y_range = y_max - y_min if y_max != y_min else 1.0
    pad = 0.015 * y_range

    for i, total in enumerate(totals):
        total = 0.0 if pd.isna(total) or np.isinf(total) else float(total)
        ax.text(
            x[i],
            total + pad,
            _format_plot_label(total, dollar_axis=dollar_axis, decimals=decimals),
            ha="center",
            va="bottom",
            fontsize=8,
            fontweight="bold",
        )


def plot_stacked_bar(
    df: pd.DataFrame,
    value_cols: list[str],
    labels: list[str],
    title: str,
    ylabel: str,
    output_path: Path,
    dollar_axis: bool = False,
    annotate_dollars: bool = False,
    label_decimals: int = 0,
) -> None:
    x = np.arange(len(df))
    fig, ax = plt.subplots(figsize=(15, 9))
    bottom = np.zeros(len(df))

    # First pass: calculate total height and set axis with enough room for labels.
    clean_values = []
    for col in value_cols:
        values = df[col].replace([np.inf, -np.inf], np.nan).fillna(0.0).to_numpy(dtype=float)
        clean_values.append(values)
    totals = np.sum(clean_values, axis=0) if clean_values else np.zeros(len(df))
    max_total = max(float(np.nanmax(totals)), 1.0)
    ax.set_ylim(0, np.ceil(max_total * 1.25 / 100) * 100 if dollar_axis else max_total * 1.25)

    # Second pass: draw stacked bars and annotate each visible segment.
    for values, label in zip(clean_values, labels):
        bars = ax.bar(x, values, width=0.55, bottom=bottom, label=label)

        for i, (bar, value) in enumerate(zip(bars, values)):
            value = 0.0 if pd.isna(value) or np.isinf(value) else float(value)
            if value > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bottom[i] + value / 2,
                    _format_plot_label(value, dollar_axis=dollar_axis or annotate_dollars, decimals=label_decimals),
                    ha="center",
                    va="center",
                    fontsize=7,
                    fontweight="bold",
                )
        bottom += values

    # Add one total value above every stacked column.
    _add_stacked_total_labels(
        ax,
        x,
        totals,
        dollar_axis=dollar_axis or annotate_dollars,
        decimals=label_decimals,
    )

    _prepare_axis(ax, title, ylabel, df["Strategy"])
    if dollar_axis:
        ax.yaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    fig.subplots_adjust(bottom=0.36, top=0.90)
    fig.legend(loc="lower center", bbox_to_anchor=(0.5, 0.03), ncol=2, frameon=False)
    fig.savefig(output_path, dpi=PLOT_DPI)
    plt.close(fig)


def plot_simple_bar(
    df: pd.DataFrame,
    value_col: str,
    title: str,
    ylabel: str,
    output_path: Path,
    dollar_axis: bool = False,
    label_decimals: int = 0,
) -> None:
    x = np.arange(len(df))
    values = df[value_col].replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(float)
    fig, ax = plt.subplots(figsize=(15, 9))
    bars = ax.bar(x, values, width=0.55, label=ylabel)
    max_value = max(float(values.max()), 1.0)
    ax.set_ylim(0, max_value * 1.25)
    _prepare_axis(ax, title, ylabel, df["Strategy"])
    if dollar_axis:
        ax.yaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    _add_single_bar_labels(
        ax,
        bars,
        values,
        dollar_axis=dollar_axis,
        decimals=label_decimals,
    )
    fig.subplots_adjust(bottom=0.34, top=0.90)
    fig.legend(loc="lower center", bbox_to_anchor=(0.5, 0.03), ncol=1, frameon=False)
    fig.savefig(output_path, dpi=PLOT_DPI)
    plt.close(fig)


def _plot_single_bar_on_axis(
    ax,
    df: pd.DataFrame,
    value_col: str,
    title: str,
    ylabel: str,
    dollar_axis: bool = False,
    label_decimals: int = 0,
) -> None:
    x = np.arange(len(df))
    values = df[value_col].replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(float)
    bars = ax.bar(x, values, width=0.55, label=ylabel)
    ax.axhline(0, linewidth=0.8)

    max_abs = max(float(values.abs().max()), 1.0)
    ax.set_ylim(-max_abs * 1.30, max_abs * 1.30)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
    ax.set_ylabel(ylabel, fontsize=11, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(df["Strategy"], rotation=50, ha="right", fontsize=8, fontweight="bold")
    ax.grid(axis="y", alpha=0.3)

    if dollar_axis:
        ax.yaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))

    _add_single_bar_labels(
        ax,
        bars,
        values,
        dollar_axis=dollar_axis,
        decimals=label_decimals,
    )


def plot_two_panel_bars(
    df: pd.DataFrame,
    panel_specs: list[tuple],
    output_path: Path,
) -> None:
    """Save a two-panel bar figure, matching the original script's combined-plot behavior."""
    fig, axes = plt.subplots(2, 1, figsize=(15, 13))

    for ax, spec in zip(axes, panel_specs):
        if len(spec) == 4:
            value_col, title, ylabel, dollar_axis = spec
            label_decimals = 0
        else:
            value_col, title, ylabel, dollar_axis, label_decimals = spec

        _plot_single_bar_on_axis(
            ax,
            df,
            value_col,
            title,
            ylabel,
            dollar_axis=dollar_axis,
            label_decimals=label_decimals,
        )

    fig.subplots_adjust(bottom=0.22, top=0.94, hspace=0.60)
    fig.savefig(output_path, dpi=PLOT_DPI, bbox_inches="tight")
    plt.close(fig)

def plot_hourly_cooling_load_capacity_ratio(
    df: pd.DataFrame,
    output_dir: Path,
    site_name: str,
) -> None:
    """Plot hourly space-cooling load divided by available cooling capacity.

    Creates one subplot for each equipment type:
        AC
        CS HP
        HS HP
        ccASHP
        COP King
        Mild Master

    Each subplot shows:
        Left y-axis:  cooling load / cooling capacity
        Right y-axis: OAT, °F
    """
    cooling_hours = df["SC_MBH"] > 0

    ratio_definitions = [
        ("AC", "AC_Cooling_TotalCap_MBH"),
        ("CS HP", "HP_CS_Cooling_TotalCap_MBH"),
        ("HS HP", "HP_HS_Cooling_TotalCap_MBH"),
        ("ccASHP", "ccASHP_Cooling_TotalCap_MBH"),
        ("COP King", "COPKing_Cooling_CapMax_MBH"),
        ("Mild Master", "MildMaster_Cooling_CapMax_MBH"),
    ]

    plot_df = df.loc[cooling_hours, ["Hour", "OAT_F", "SC_MBH"]].copy()

    for label, capacity_col in ratio_definitions:
        if capacity_col not in df.columns:
            raise KeyError(
                f"Cooling capacity column '{capacity_col}' was not found. "
                "Make sure all cooling calculation functions are called before plotting."
            )

        ratio_col = f"{label}_Cooling_Load_to_Capacity_Ratio"
        capacity = df.loc[cooling_hours, capacity_col]
        plot_df[ratio_col] = np.where(
            capacity > 0,
            plot_df["SC_MBH"] / capacity,
            np.nan,
        )

    fig, axes = plt.subplots(3, 2, figsize=(16, 14), sharex=True)
    axes = axes.flatten()

    if plot_df.empty:
        for ax in axes:
            ax.text(
                0.5,
                0.5,
                "No cooling load hours found.",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=12,
                fontweight="bold",
            )
            ax.set_axis_off()
    else:
        ratio_cols = [
            f"{label}_Cooling_Load_to_Capacity_Ratio"
            for label, _capacity_col in ratio_definitions
        ]

        # Use the same ratio y-axis range for all four subplots.
        ratio_max = plot_df[ratio_cols].replace([np.inf, -np.inf], np.nan).max().max()
        ratio_max = 1.0 if pd.isna(ratio_max) or ratio_max <= 0 else float(ratio_max)
        ratio_ylim_top = max(1.2, ratio_max * 1.15)

        oat_min = plot_df["OAT_F"].min()
        oat_max = plot_df["OAT_F"].max()
        oat_pad = max((oat_max - oat_min) * 0.08, 2.0)

        for ax, (label, _capacity_col) in zip(axes, ratio_definitions):
            ratio_col = f"{label}_Cooling_Load_to_Capacity_Ratio"

            ratio_line = ax.plot(
                plot_df["Hour"],
                plot_df[ratio_col],
                linewidth=1.0,
                alpha=0.9,
                label=f"{label}: Load / Capacity",
            )

            load_capacity_line = ax.axhline(
                1.0,
                linestyle="--",
                linewidth=1.0,
                label="Load = capacity",
            )

            ax.set_title(label, fontsize=13, fontweight="bold", pad=8)
            ax.set_ylabel("Load / Capacity (-)", fontsize=11, fontweight="bold")
            ax.set_ylim(0, ratio_ylim_top)
            ax.grid(alpha=0.3)

            # Secondary axis for OAT on each subplot.
            ax_oat = ax.twinx()
            oat_line = ax_oat.plot(
                plot_df["Hour"],
                plot_df["OAT_F"],
                linestyle=":",
                linewidth=1.2,
                alpha=0.85,
                color="tab:red",
                label="OAT",
            )
            ax_oat.set_ylabel("OAT (°F)", fontsize=11, fontweight="bold", color="tab:red")
            ax_oat.tick_params(axis="y", labelcolor="tab:red")
            ax_oat.set_ylim(oat_min - oat_pad, oat_max + oat_pad)

            handles_left, labels_left = ax.get_legend_handles_labels()
            handles_right, labels_right = ax_oat.get_legend_handles_labels()
            ax.legend(
                handles_left + handles_right,
                labels_left + labels_right,
                loc="best",
                frameon=False,
                fontsize=8,
            )

        for ax in axes[-2:]:
            ax.set_xlabel("Hour of Year", fontsize=11, fontweight="bold")

        fig.suptitle(
            f"Hourly Cooling Load / Capacity Ratio and OAT: {site_name}",
            fontsize=16,
            fontweight="bold",
            y=0.98,
        )

    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(output_dir / "Hourly_Cooling_Load_to_Capacity_Ratio.png", dpi=PLOT_DPI)
    plt.close(fig)

def extract_plot_vintage_year(site_name: object) -> int | None:
    """Extract the vintage year from a site name for cross-site plot labels."""
    match = re.search(r"(?<!\d)(1980|2006)(?!\d)", str(site_name))
    if match:
        return int(match.group(1))
    return None


def extract_plot_location_label(site_name: object) -> str:
    """Extract a readable location label from a site name."""
    text = Path(str(site_name)).stem

    if "_2022_" in text:
        location_text = text.split("_2022_", 1)[0]
    else:
        location_text = re.split(r"(?<!\d)(1980|2006)(?!\d)", text)[0]

    location_text = re.sub(r"[_,-]+", " ", location_text).strip()
    location_text = re.sub(r"\s+", " ", location_text)
    return location_text


def extract_plot_floor_area_sqft(site_name: object) -> int | None:
    """Extract floor area in sqft from a multi-size site name."""
    match = re.search(r"_(\d+)sqft(?:_|$)", str(site_name), flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    return None


def format_location_vintage_floor_area_label(site_name: object) -> str:
    """Create a readable x-axis label from site name: location + vintage + floor area."""
    location = extract_plot_location_label(site_name)
    vintage = extract_plot_vintage_year(site_name)
    floor_area = extract_plot_floor_area_sqft(site_name)

    parts = [location]
    if vintage is not None:
        parts.append(str(vintage))
    if floor_area is not None:
        parts.append(f"{floor_area} sqft")
    return "\n".join(parts)


def summarize_max_cooling_load_capacity_ratio(
    df: pd.DataFrame,
    site_name: str,
) -> dict[str, object]:
    """Summarize the maximum hourly cooling load/capacity ratio for one site.

    The ratio is calculated only for hours with positive cooling load and
    positive available cooling capacity:

        SC_MBH / Cooling_TotalCap_MBH
    """
    cooling_hours = df["SC_MBH"] > 0

    ratio_definitions = [
        ("AC", "AC_Cooling_TotalCap_MBH", "Max_AC_Cooling_Load_to_Capacity_Ratio"),
        ("CS_HP", "HP_CS_Cooling_TotalCap_MBH", "Max_CS_HP_Cooling_Load_to_Capacity_Ratio"),
        ("HS_HP", "HP_HS_Cooling_TotalCap_MBH", "Max_HS_HP_Cooling_Load_to_Capacity_Ratio"),
        ("ccASHP", "ccASHP_Cooling_TotalCap_MBH", "Max_ccASHP_Cooling_Load_to_Capacity_Ratio"),
        ("COPKing", "COPKing_Cooling_CapMax_MBH", "Max_COPKing_Cooling_Load_to_Capacity_Ratio"),
        ("MildMaster", "MildMaster_Cooling_CapMax_MBH", "Max_MildMaster_Cooling_Load_to_Capacity_Ratio"),
    ]

    row: dict[str, object] = {
        "site_name": site_name,
        "location": extract_plot_location_label(site_name),
        "vintage_year": extract_plot_vintage_year(site_name),
        "floor_area_sqft": extract_plot_floor_area_sqft(site_name),
        "plot_label": format_location_vintage_floor_area_label(site_name),
    }

    for equipment_label, capacity_col, output_col in ratio_definitions:
        if capacity_col not in df.columns:
            raise KeyError(
                f"Cooling capacity column '{capacity_col}' was not found. "
                "Make sure all cooling calculation functions are called before summarizing."
            )

        valid = cooling_hours & (df[capacity_col] > 0)
        ratio = pd.Series(np.nan, index=df.index, dtype=float)
        ratio.loc[valid] = df.loc[valid, "SC_MBH"] / df.loc[valid, capacity_col]

        if ratio.notna().any():
            peak_idx = ratio.idxmax()
            row[output_col] = ratio.loc[peak_idx]
            row[f"{equipment_label}_Max_Ratio_Hour"] = df.loc[peak_idx, "Hour"]
            row[f"{equipment_label}_Max_Ratio_OAT_F"] = df.loc[peak_idx, "OAT_F"]
            row[f"{equipment_label}_Max_Ratio_SC_MBH"] = df.loc[peak_idx, "SC_MBH"]
            row[f"{equipment_label}_Max_Ratio_Capacity_MBH"] = df.loc[peak_idx, capacity_col]
        else:
            row[output_col] = np.nan
            row[f"{equipment_label}_Max_Ratio_Hour"] = np.nan
            row[f"{equipment_label}_Max_Ratio_OAT_F"] = np.nan
            row[f"{equipment_label}_Max_Ratio_SC_MBH"] = np.nan
            row[f"{equipment_label}_Max_Ratio_Capacity_MBH"] = np.nan

    return row


def plot_max_cooling_load_capacity_ratio_summary(
    summary_df: pd.DataFrame,
    output_png: Path,
) -> None:
    """Plot max hourly cooling load/capacity ratio in three floor-area panels.

    The three subplots are arranged vertically from top to bottom for:
        1800 sqft
        2400 sqft
        3000 sqft

    Each subplot compares AC, CS HP, HS HP, ccASHP, COP King, and Mild Master
    across location/vintage cases. A common y-axis range is used so the three
    building sizes can be compared directly.
    """
    output_png.parent.mkdir(parents=True, exist_ok=True)

    required_cols = [
        "site_name",
        "location",
        "vintage_year",
        "floor_area_sqft",
        "plot_label",
        "Max_AC_Cooling_Load_to_Capacity_Ratio",
        "Max_CS_HP_Cooling_Load_to_Capacity_Ratio",
        "Max_HS_HP_Cooling_Load_to_Capacity_Ratio",
        "Max_ccASHP_Cooling_Load_to_Capacity_Ratio",
        "Max_COPKing_Cooling_Load_to_Capacity_Ratio",
        "Max_MildMaster_Cooling_Load_to_Capacity_Ratio",
    ]
    missing = [col for col in required_cols if col not in summary_df.columns]
    if missing:
        raise ValueError(
            "Cannot create max cooling load/capacity ratio plot because the summary table "
            f"is missing columns: {missing}"
        )

    plot_df = summary_df[required_cols].copy()
    plot_df["floor_area_sqft"] = pd.to_numeric(
        plot_df["floor_area_sqft"],
        errors="coerce",
    )
    plot_df = plot_df.sort_values(
        ["floor_area_sqft", "location", "vintage_year", "site_name"]
    ).reset_index(drop=True)

    # Keep one row for each physical location/vintage/floor-area case. This is
    # mainly a safeguard for legacy result sets that may still contain duplicate rows.
    plot_df = plot_df.drop_duplicates(
        subset=["location", "vintage_year", "floor_area_sqft"],
        keep="first",
    )

    value_columns = [
        ("AC", "Max_AC_Cooling_Load_to_Capacity_Ratio"),
        ("CS HP", "Max_CS_HP_Cooling_Load_to_Capacity_Ratio"),
        ("HS HP", "Max_HS_HP_Cooling_Load_to_Capacity_Ratio"),
        ("ccASHP", "Max_ccASHP_Cooling_Load_to_Capacity_Ratio"),
        ("COP King", "Max_COPKing_Cooling_Load_to_Capacity_Ratio"),
        ("Mild Master", "Max_MildMaster_Cooling_Load_to_Capacity_Ratio"),
    ]

    for _label, col in value_columns:
        plot_df[col] = pd.to_numeric(plot_df[col], errors="coerce")

    if plot_df.empty:
        fig, ax = plt.subplots(figsize=(12, 5))
        ax.text(
            0.5,
            0.5,
            "No cooling load/capacity ratio data found.",
            ha="center",
            va="center",
            transform=ax.transAxes,
            fontsize=13,
            fontweight="bold",
        )
        ax.set_axis_off()
        fig.tight_layout()
        fig.savefig(output_png, dpi=PLOT_DPI)
        plt.close(fig)
        return

    floor_areas = [1800, 2400, 3000]
    bar_width = 0.12
    offsets = (
        np.arange(len(value_columns)) - (len(value_columns) - 1) / 2
    ) * bar_width

    # Use one y-axis range for all three floor-area panels.
    max_value = plot_df[[col for _label, col in value_columns]].replace(
        [np.inf, -np.inf],
        np.nan,
    ).max().max()
    if pd.isna(max_value) or max_value <= 0:
        max_value = 1.0
    common_y_max = max(1.2, float(max_value) * 1.25)

    # Size the figure from the largest number of location/vintage cases in any
    # one floor-area panel, rather than from all three floor areas combined.
    max_cases_per_panel = max(
        int((plot_df["floor_area_sqft"] == floor_area).sum())
        for floor_area in floor_areas
    )
    fig_width = max(14, min(40, max_cases_per_panel * 0.75))
    fig, axes = plt.subplots(
        3,
        1,
        figsize=(fig_width, 20),
        sharey=True,
    )

    legend_handles = None
    legend_labels = None

    for ax, floor_area in zip(axes, floor_areas):
        area_df = plot_df.loc[
            plot_df["floor_area_sqft"] == floor_area
        ].copy()
        area_df = area_df.sort_values(
            ["location", "vintage_year", "site_name"]
        ).reset_index(drop=True)

        ax.set_title(
            f"{floor_area} sqft",
            fontsize=14,
            fontweight="bold",
            pad=10,
        )
        ax.set_ylabel(
            "Max Cooling Load / Capacity (-)",
            fontsize=11,
            fontweight="bold",
        )
        ax.set_ylim(0, common_y_max)
        ax.grid(axis="y", alpha=0.3)

        if area_df.empty:
            ax.text(
                0.5,
                0.5,
                f"No {floor_area} sqft cases found.",
                ha="center",
                va="center",
                transform=ax.transAxes,
                fontsize=12,
                fontweight="bold",
            )
            ax.set_xticks([])
            continue

        x = np.arange(len(area_df))

        for offset, (label, col) in zip(offsets, value_columns):
            values = (
                area_df[col]
                .replace([np.inf, -np.inf], np.nan)
                .fillna(0.0)
            )
            ax.bar(x + offset, values, width=bar_width, label=label)

        ax.axhline(
            1.0,
            linestyle="--",
            linewidth=1.2,
            label="Load = capacity",
        )

        # Floor area is already shown in the subplot title, so keep the x-axis
        # labels to location + vintage only.
        panel_labels = []
        for _, row in area_df.iterrows():
            location = str(row["location"]).strip()
            vintage = row["vintage_year"]
            if pd.notna(vintage):
                panel_labels.append(f"{location}\n{int(vintage)}")
            else:
                panel_labels.append(location)

        ax.set_xticks(x)
        ax.set_xticklabels(
            panel_labels,
            rotation=45,
            ha="right",
            fontsize=8,
        )

        if legend_handles is None:
            legend_handles, legend_labels = ax.get_legend_handles_labels()

    axes[-1].set_xlabel(
        "Location and Vintage",
        fontsize=12,
        fontweight="bold",
    )

    fig.suptitle(
        "Maximum Hourly Cooling Load / Cooling Capacity Ratio by Floor Area",
        fontsize=16,
        fontweight="bold",
        y=0.995,
    )

    if legend_handles is not None and legend_labels is not None:
        fig.legend(
            legend_handles,
            legend_labels,
            loc="lower center",
            bbox_to_anchor=(0.5, 0.01),
            ncol=4,
            frameon=False,
        )

    fig.tight_layout(rect=[0, 0.05, 1, 0.975])
    fig.subplots_adjust(hspace=0.42, bottom=0.10)
    fig.savefig(output_png, dpi=PLOT_DPI, bbox_inches="tight")
    plt.close(fig)

def plot_results(output_dir: Path, tables: Mapping[str, pd.DataFrame], baseline_system: str) -> None:
    """Create only the same plot files as the original script, using original-style filenames."""
    baseline_tag = (
        baseline_system
        .replace("%", "pct")
        .replace(" ", "_")
        .replace("/", "_")
    )

    # 1. Annual space-heating energy by fuel
    plot_stacked_bar(
        tables["annual_energy"],
        [
            "Annual_Heating_Electricity_kBtu",
            "Annual_AC_Cooling_Electricity_kBtu",
            "Annual_HP_CS_Cooling_Electricity_kBtu",
            "Annual_HP_HS_Cooling_Electricity_kBtu",
            "Annual_ccASHP_Cooling_Electricity_kBtu",
            "Annual_COPKing_Cooling_Electricity_kBtu",
            "Annual_MildMaster_Cooling_Electricity_kBtu",
            "Annual_Gas_kBtu",
        ],
        [
            "Annual Electricity Consumption for Heating (kBtu)",
            "Annual AC Cooling Electricity Consumption (kBtu)",
            "Annual CS HP Cooling Electricity Consumption (kBtu)",
            "Annual HS HP Cooling Electricity Consumption (kBtu)",
            "Annual ccASHP Cooling Electricity Consumption (kBtu)",
            "Annual COP King Cooling Electricity Consumption (kBtu)",
            "Annual Mild Master Cooling Electricity Consumption (kBtu)",
            "Annual Gas Consumption for Heating (kBtu)",
        ],
        "Annual HVAC Energy Consumption",
        "Annual Energy Consumption (kBtu)",
        output_dir / "Annual_HVAC_Energy_Consumption_kBtu.png",
    )

    # 2. Annual electricity by end use
    plot_stacked_bar(
        tables["annual_electricity"],
        [
            "Annual_HP_Heating_kWh",
            "Annual_Backup_Heater_kWh",
            "Annual_Defrost_kWh",
            "Annual_Furnace_kWh",
            "Annual_AC_Cooling_kWh",
            "Annual_HP_CS_Cooling_kWh",
            "Annual_HP_HS_Cooling_kWh",
            "Annual_ccASHP_Cooling_kWh",
            "Annual_COPKing_Cooling_kWh",
            "Annual_MildMaster_Cooling_kWh",
        ],
        [
            "Annual Electricity Consumption for HP Heating (kWh)",
            "Annual Backup Heater Electricity Consumption (kWh)",
            "Annual Electricity Consumption for Defrost (kWh)",
            "Annual Electricity Consumption by Furnace (kWh)",
            "Annual AC Cooling Electricity Consumption (kWh)",
            "Annual CS HP Cooling Electricity Consumption (kWh)",
            "Annual HS HP Cooling Electricity Consumption (kWh)",
            "Annual ccASHP Cooling Electricity Consumption (kWh)",
            "Annual COP King Cooling Electricity Consumption (kWh)",
            "Annual Mild Master Cooling Electricity Consumption (kWh)",
        ],
        "Annual Electricity Consumption by End Use",
        "Annual Electricity Consumption (kWh)",
        output_dir / "Annual_Electricity_Consumption_by_End_Use.png",
    )

    # 3. Peak hourly electricity demand
    plot_simple_bar(
        tables["peak_electricity"],
        "Peak_Hourly_Total_Electricity_Demand_kW",
        "Peak Hourly Total Electricity Demand by Strategy",
        "Peak Hourly Total Electricity Demand (kW)",
        output_dir / "Peak_Hourly_Total_Electricity_Demand_by_Strategy.png",
        label_decimals=1,
    )

    plot_simple_bar(
        tables["peak_heating_electricity"],
        "Peak_Hourly_Heating_Electricity_Demand_kW",
        "Peak Hourly Heating Electricity Demand by Strategy",
        "Peak Hourly Heating Electricity Demand (kW)",
        output_dir / "Peak_Hourly_Heating_Electricity_Demand_by_Strategy.png",
        label_decimals=1,
    )

    # 4. Peak hourly gas demand
    plot_simple_bar(
        tables["peak_gas"],
        "Peak_Hourly_Total_Gas_Demand_kBtuh",
        "Peak Hourly Total Gas Demand by Strategy",
        "Peak Hourly Total Gas Demand (kBtu/h)",
        output_dir / "Peak_Hourly_Total_Gas_Demand_by_Strategy.png",
    )

    # 5. Annual HVAC cost by equipment/end use
    plot_stacked_bar(
        tables["annual_cost"],
        [
            "Heat_Pump_Annual_Cost_USD",
            "Furnace_Annual_Cost_USD",
            "AC_Cooling_Annual_Cost_USD",
            "HP_CS_Cooling_Annual_Cost_USD",
            "HP_HS_Cooling_Annual_Cost_USD",
            "ccASHP_Cooling_Annual_Cost_USD",
            "COPKing_Cooling_Annual_Cost_USD",
            "MildMaster_Cooling_Annual_Cost_USD",
        ],
        [
            "Heat Pump Annual Heating Cost ($)",
            "Furnace Annual Heating Cost ($)",
            "AC Cooling Annual Cost ($)",
            "CS HP Cooling Annual Cost ($)",
            "HS HP Cooling Annual Cost ($)",
            "ccASHP Cooling Annual Cost ($)",
            "COP King Cooling Annual Cost ($)",
            "Mild Master Cooling Annual Cost ($)",
        ],
        "Annual HVAC Operating Cost ($/year)",
        "Annual Operating Cost ($)",
        output_dir / "Annual_HVAC_Operating_Cost_by_Equipment_and_End_Use.png",
        dollar_axis=True,
        annotate_dollars=True,
    )

    # 6. Annual marginal operating emissions by equipment/end use
    plot_stacked_bar(
        tables["annual_emissions"],
        [
            "Heat_Pump_Annual_Emissions_lbs_CO2",
            "Furnace_Annual_Emissions_lbs_CO2",
            "AC_Cooling_Annual_Emissions_lbs_CO2",
            "HP_CS_Cooling_Annual_Emissions_lbs_CO2",
            "HP_HS_Cooling_Annual_Emissions_lbs_CO2",
            "ccASHP_Cooling_Annual_Emissions_lbs_CO2",
            "COPKing_Cooling_Annual_Emissions_lbs_CO2",
            "MildMaster_Cooling_Annual_Emissions_lbs_CO2",
        ],
        [
            "Heat Pump Annual Heating Emissions (lbs of CO2)",
            "Furnace Annual Heating Emissions (lbs of CO2)",
            "AC Cooling Annual Emissions (lbs of CO2)",
            "CS HP Cooling Annual Emissions (lbs of CO2)",
            "HS HP Cooling Annual Emissions (lbs of CO2)",
            "ccASHP Cooling Annual Emissions (lbs of CO2)",
            "COP King Cooling Annual Emissions (lbs of CO2)",
            "Mild Master Cooling Annual Emissions (lbs of CO2)",
        ],
        "Annual Marginal Operating Emissions (lbs of CO2/year)",
        "Annual Marginal Emissions (lbs of CO2)",
        output_dir / "Annual_Marginal_Operating_Emissions_by_Equipment.png",
    )

    # 7. Original combined annual cost + emissions difference plot
    plot_two_panel_bars(
        tables["annual_diff"],
        [
            (
                "Annual_Cost_Difference_vs_Baseline_USD",
                f"Annual Space Heating Cost Difference Relative to {baseline_system}",
                "Cost Difference ($/year)",
                True,
            ),
            (
                "Annual_Emissions_Difference_vs_Baseline_lbs_CO2",
                f"Annual Marginal Operating Emissions Difference Relative to {baseline_system}",
                "Emissions Difference (lbs CO2/year)",
                False,
            ),
        ],
        output_dir / f"Annual_Cost_and_Emissions_Difference_vs_{baseline_tag}.png",
    )

    # 8. Original combined incremental life-cycle cost + lifetime GHG plot
    plot_two_panel_bars(
        tables["annual_diff"],
        [
            (
                "Incremental_Life_Cycle_Cost_vs_Baseline_USD",
                f"Incremental Life-Cycle Cost Relative to {baseline_system}",
                "Incremental Life-Cycle Cost ($)",
                True,
            ),
            (
                "Incremental_Lifetime_Relative_GHG_vs_Baseline_ton_CO2",
                f"Incremental Lifetime Relative GHG Emissions Relative to {baseline_system}",
                "Incremental GHG Emissions (tons CO2)",
                False,
                1,
            ),
        ],
        output_dir / f"Incremental_Life_Cycle_Cost_and_GHG_vs_{baseline_tag}.png",
    )

    # 9. Life-cycle cost per ton of CO2 reduced
    plot_simple_bar(
        tables["annual_diff"],
        "Life_Cycle_Cost_per_Ton_CO2_Reduced_vs_Baseline_USD_per_ton",
        f"Life-Cycle Cost per Ton of CO2 Reduced Relative to {baseline_system}",
        "Life-Cycle Cost per Ton of CO2 Reduced ($/ton CO2)",
        output_dir / f"Life_Cycle_Cost_per_Ton_CO2_Reduced_vs_{baseline_tag}.png",
        dollar_axis=True,
    )

# =============================================================================
# Main site workflow
# =============================================================================
def calculate_heating_equipment(df: pd.DataFrame, sizing: Mapping[str, float]) -> pd.DataFrame:
    df = add_furnace_calculations(df, sizing["Furnace_sz"])
    df = add_cooling_sized_hp_heating(df, sizing["HP_CS_sz"])
    df = add_heating_sized_hp_heating(df, sizing["HP_HS_sz"])
    # ccASHP_sz is the nominal ccASHP size used by the heating-capacity curve.
    # The multiplier is currently 1.0, so no additional nominal-size scaling is applied.
    ccashp_heating_capacity_mbh = sizing["ccASHP_sz"] * CCASHP_HEATING_CAPACITY_MULTIPLIER
    df = add_ccashp_heating(df, ccashp_heating_capacity_mbh)

    for name, spec in VARIABLE_CAPACITY_HP_SPECS.items():
        df = add_variable_capacity_hp_heating(
            df,
            hp_size_mbh=sizing[str(spec["size_col"])],
            name=name,
            spec=spec,
        )

    return df


def build_summary_tables(
    df: pd.DataFrame,
    prefixes: Mapping[str, str],
    installed_costs: Mapping[str, float],
    baseline_system: str,
) -> Dict[str, pd.DataFrame]:
    annual_energy = summarize_annual_energy(df, prefixes)
    annual_electricity = summarize_annual_electricity(df, prefixes)
    peak_electricity = summarize_peak_demand(df, prefixes, fuel="electricity")
    peak_heating_electricity = summarize_peak_demand(df, prefixes, fuel="heating_electricity")
    peak_cooling_electricity = summarize_peak_demand(df, prefixes, fuel="cooling_electricity")
    peak_gas = summarize_peak_demand(df, prefixes, fuel="gas")
    annual_cost = summarize_annual_cost(df, prefixes)
    annual_emissions = summarize_annual_emissions(df, prefixes)
    annual_diff = summarize_baseline_differences(annual_cost, annual_emissions, installed_costs, baseline_system)
    annual_summary = summarize_all_annual_data(
        annual_energy,
        annual_electricity,
        annual_cost,
        annual_emissions,
        annual_diff,
        peak_heating_electricity,
        peak_cooling_electricity,
        peak_gas,
        peak_electricity,
    )

    return {
        "annual_energy": annual_energy,
        "annual_electricity": annual_electricity,
        "peak_electricity": peak_electricity,
        "peak_heating_electricity": peak_heating_electricity,
        "peak_cooling_electricity": peak_cooling_electricity,
        "peak_gas": peak_gas,
        "annual_cost": annual_cost,
        "annual_emissions": annual_emissions,
        "annual_diff": annual_diff,
        "annual_summary": annual_summary,
    }


def run_site(site: Mapping[str, object]) -> dict[str, object]:
    site_name = str(site["site_name"])
    cfg = get_baseline_config(BASELINE_AFUE)
    baseline_system = cfg.baseline_system
    prefixes = build_strategy_prefixes(cfg)
    sizing = site.get("sizing")
    if not isinstance(sizing, Mapping):
        raise KeyError(f"The site '{site_name}' is missing a valid 'sizing' dictionary.")

    equipment_installed_cost = site.get("equipment_installed_cost")
    if not isinstance(equipment_installed_cost, Mapping):
        raise KeyError(
            f"The site '{site_name}' is missing a valid 'equipment_installed_cost' dictionary."
        )
    installed_costs = build_total_installed_costs_by_strategy(
        equipment_installed_cost,
        cfg,
    )
    load_file, factor_file = derive_input_paths(site_name)
    output_dir = OUTPUT_ROOT / site_name
    output_dir.mkdir(parents=True, exist_ok=True)
    hourly_output_file = output_dir / f"{site_name}_Hourly_Results.csv"

    print(f"\n==================== Running site: {site_name} ====================")

    df = load_site_loads(load_file)
    hourly_factors = load_hourly_energy_factors(factor_file)
    df = df.merge(hourly_factors, on="Hour", how="left")

    df = calculate_heating_equipment(df, sizing)
    df = add_ac_cooling_calculations(df, sizing)
    df = add_hp_cs_cooling_calculations(df, sizing)
    df = add_hp_hs_cooling_calculations(df, sizing)
    df = add_ccashp_cooling_calculations(df, sizing)
    for name, spec in VARIABLE_CAPACITY_HP_SPECS.items():
        df = add_variable_capacity_hp_cooling(
            df,
            hp_size_mbh=sizing[str(spec["size_col"])],
            name=name,
            spec=spec,
        )
    df = add_equipment_costs_and_emissions(df)
    df = add_base_equipment_components(df)
    df = add_system_strategies(df, cfg, prefixes)
    df = add_strategy_energy_components(df, prefixes)

    summary_tables = build_summary_tables(df, prefixes, installed_costs, baseline_system)

    if SAVE_OUTPUTS:
        df.to_csv(hourly_output_file, index=False)
        save_summary_tables(output_dir, summary_tables, baseline_system)
        print(f"Hourly results saved to: {hourly_output_file}")

    if PLOT_OUTPUTS:
        plot_results(output_dir, summary_tables, baseline_system)
        plot_hourly_cooling_load_capacity_ratio(df, output_dir, site_name)

    return summarize_max_cooling_load_capacity_ratio(df, site_name)


def main() -> None:
    config_path = resolve_site_config_path(SITE_CONFIG_FILE)
    sites = load_site_configurations(config_path, active_only=RUN_ONLY_ACTIVE_SITES)
    cfg = get_baseline_config(BASELINE_AFUE)
    print(
        f"Loaded {len(sites)} site configuration(s) from {config_path} "
        f"(RUN_ONLY_ACTIVE_SITES={RUN_ONLY_ACTIVE_SITES})."
    )
    print(
        f"Selected hybrid/reference furnace: {cfg.baseline_system} "
        f"(BASELINE_AFUE={BASELINE_AFUE}); AFUE-80%, AFUE-90%, and AFUE-95% "
        "furnace-only cases are all retained in final comparisons."
    )

    max_cooling_ratio_rows = []

    for site in sites:
        max_cooling_ratio_rows.append(run_site(site))
    
    if max_cooling_ratio_rows:
        max_cooling_ratio_summary = pd.DataFrame(max_cooling_ratio_rows)
    
        if SAVE_OUTPUTS:
            MAX_COOLING_RATIO_SUMMARY_CSV.parent.mkdir(parents=True, exist_ok=True)
            max_cooling_ratio_summary.to_csv(MAX_COOLING_RATIO_SUMMARY_CSV, index=False)
            print(f"Max cooling load/capacity ratio summary saved to: {MAX_COOLING_RATIO_SUMMARY_CSV}")
    
        if PLOT_OUTPUTS:
            plot_max_cooling_load_capacity_ratio_summary(
                max_cooling_ratio_summary,
                MAX_COOLING_RATIO_SUMMARY_PNG,
            )
            print(f"Max cooling load/capacity ratio summary plot saved to: {MAX_COOLING_RATIO_SUMMARY_PNG}")
    
    print("\nAll sites completed successfully.")


if __name__ == "__main__":
    main()
