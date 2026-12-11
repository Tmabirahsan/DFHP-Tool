"""Rebuild every heat pump power calculation from script 6, one hour at a time.

Each function below copies one model from 6_HybHP_Modeling_09282026.py:
    Heating: CS HP, HS HP, ccASHP, COP King, Mild Master
    Cooling: CS HP, HS HP, ccASHP, COP King, Mild Master
(The central AC and the furnaces are not heat pumps, so they are left out.)

Every function works on ONE hour and returns a dictionary whose keys are the
same column names that script 6 writes, so the two can be compared directly.

The script then reads script 6's hourly results for one house, runs these
functions on the same OAT / load / RH, and compares every column.

Reads only. Writes two CSV files into the "my_checks" folder next to this script.
"""
import math
from pathlib import Path

import pandas as pd


# -----------------------------------------------------------------------------
# Settings
# -----------------------------------------------------------------------------
SCRIPT_FOLDER = Path(__file__).resolve().parent
SITE_NAME = "Chicago_IL_2022_1980_1800sqft"
HOURLY_RESULTS_PATH = SCRIPT_FOLDER / "Batch_Results_Phase 2" / SITE_NAME / (SITE_NAME + "_Hourly_Results.csv")
OUTPUT_FOLDER = SCRIPT_FOLDER / "my_checks"

# Unit sizes (MBH) that script 6 used for this house.
# These are the sizes in the reference hourly results (checked: 36 / 60 / 60 / 60 / 60).
SIZE_CS_HP = 36.0
SIZE_HS_HP = 60.0
SIZE_CCASHP = 60.0
SIZE_COPKING = 60.0
SIZE_MILDMASTER = 60.0

# Same constant as script 6
KWH_TO_KBTU = 3.413

# COP King / Mild Master data, copied from script 6 lines 215-243
HEATING_COP_TABLE_OAT_F = [-25.0, -10.0, -3.0, 5.0, 17.0, 34.0, 47.0, 54.0]
COOLING_COP_TABLE_OAT_F = [77.0, 82.0, 95.0, 104.0, 113.0]

COPKING_SPEC = {
    "heating_max_capacity_coeffs": [-0.000021525, 0.013373, 0.50922],
    "heating_min_capacity_coeffs": [0.00001207, 0.0040049, 0.16342],
    "cooling_max_capacity_coeffs": [-0.00030096, 0.045853, -0.63028],
    "cooling_min_capacity_coeffs": [-0.00014127, 0.022768, -0.55235],
    "heating_cop_at_max_capacity": [1.00, 1.52, 2.25, 2.52, 2.80, 3.24, 3.53, 3.53],
    "heating_cop_at_min_capacity": [1.00, 1.48, 2.16, 3.00, 3.27, 4.55, 5.41, 5.41],
    "cooling_cop_at_max_capacity": [5.36, 4.84, 3.88, 3.14, 1.50],
    "cooling_cop_at_min_capacity": [7.39, 6.79, 5.43, 4.75, 1.50],
}

MILDMASTER_SPEC = {
    "heating_max_capacity_coeffs": [-0.00010239, 0.014795, 0.44288],
    "heating_min_capacity_coeffs": [0.0000068591, -0.00061856, 0.010978, 0.42279],
    "cooling_max_capacity_coeffs": [-0.00047633, 0.079069, -2.1828],
    "cooling_min_capacity_coeffs": [-0.000059456, 0.0055512, 0.32913],
    "heating_cop_at_max_capacity": [1.00, 1.00, 1.77, 2.10, 2.64, 3.26, 3.67, 3.67],
    "heating_cop_at_min_capacity": [1.00, 1.00, 1.74, 2.33, 3.22, 4.29, 5.00, 5.00],
    "cooling_cop_at_max_capacity": [4.46, 3.98, 3.09, 2.41, 1.50],
    "cooling_cop_at_min_capacity": [6.38, 5.41, 3.61, 2.22, 1.50],
}


# =============================================================================
# Small shared helpers
# =============================================================================
def single_stage_plf(runtime, slope, intercept):
    """Cycling factor for the single-stage HPs, e.g. runtime 0.3 -> about 0.89.
    Below 50% runtime a cubic curve is used; at or above 50% a straight line
    (slope * runtime + intercept). Script 6 uses slope/intercept 0.0844/0.8732
    for CS HP heating and all cooling, and 0.084/0.87 for HS HP heating.
    """
    if runtime < 0.5:
        cubic_part = 1.81 * runtime ** 3
        square_part = -3.59 * runtime ** 2
        linear_part = 2.37 * runtime
        plf = cubic_part + square_part + linear_part + 0.406
    else:
        plf = slope * runtime + intercept
    return plf


def polynomial_value(coefficients, x):
    """Evaluate a polynomial with coefficients highest power first, e.g. [a, b, c] -> a*x^2 + b*x + c."""
    highest_power = len(coefficients) - 1
    total = 0.0
    position = 0
    for coefficient in coefficients:
        power = highest_power - position
        total = total + coefficient * x ** power
        position = position + 1
    return total


def interpolate_clamped(x, x_points, y_points):
    """Straight-line interpolation in a table; outside the table, hold the end value (like np.interp)."""
    # Below the first table point: use the first value
    if x <= x_points[0]:
        return y_points[0]
    # Above the last table point: use the last value
    last_index = len(x_points) - 1
    if x >= x_points[last_index]:
        return y_points[last_index]
    # Find the two table points that x sits between
    index = 0
    while index < last_index:
        left_x = x_points[index]
        right_x = x_points[index + 1]
        if left_x <= x <= right_x:
            fraction = (x - left_x) / (right_x - left_x)
            left_y = y_points[index]
            right_y = y_points[index + 1]
            return left_y + fraction * (right_y - left_y)
        index = index + 1
    return y_points[last_index]


def ccashp_low_load_derate(part_load):
    """ccASHP COP derate below 20% load (cubic), else the log curve. E.g. 0.2 -> 0.855."""
    if part_load < 0.2:
        value = 43.92 * part_load ** 3 - 36.78 * part_load ** 2 + 9.82 * part_load + 0.011
    else:
        value = 0.0613 * math.log(part_load) + 0.9728
    return value


def variable_hp_cycling_derate(load_to_min_capacity):
    """COP derate for COP King / Mild Master below minimum capacity; equals 1.0 at Load = CapMin."""
    # Keep the ratio between 0 and 1
    ratio = min(max(load_to_min_capacity, 0.0), 1.0)
    # Map the ratio onto the ccASHP 0-0.2 low-load region
    equivalent_plr = 0.2 * ratio
    raw_derate = 43.92 * equivalent_plr ** 3 - 36.78 * equivalent_plr ** 2 + 9.82 * equivalent_plr + 0.011
    # Value of the same curve at 0.2, used so the derate is exactly 1.0 at Load = CapMin
    value_at_02 = 43.92 * 0.2 ** 3 - 36.78 * 0.2 ** 2 + 9.82 * 0.2 + 0.011
    derate = raw_derate / value_at_02
    return min(max(derate, 0.0), 1.0)


def clean_rh(rh):
    """Turn a missing RH into 0 and keep RH between 0 and 100, as script 6 does."""
    if rh is None or math.isnan(rh):
        return 0.0
    return min(max(rh, 0.0), 100.0)


def frost_risk_defrost_for_year(oat_list, rh_list, runtime_list, active_list):
    """Defrost kWh for every hour of the year using the frost-risk counter (ccASHP, COP King, Mild Master).

    The counter carries over from one hour to the next, so it must run over the
    whole year in order. When the counter reaches 1, one defrost happens and
    uses (0.0026 * RH - 0.0651) kWh.
    """
    defrost_kwh_list = []
    risk_level = 0.0
    hour_count = len(oat_list)
    for i in range(hour_count):
        oat = oat_list[i]
        rh = clean_rh(rh_list[i])
        runtime = min(max(runtime_list[i], 0.0), 1.0)
        active = active_list[i]

        # Step B: defrost is only possible below 40 F while the unit is heating
        defrost_possible = (oat < 40) and active

        # Step C: how fast frost builds up this hour
        if not defrost_possible:
            risk_rate = 0.0
        elif rh < 80.0:
            risk_rate = 1.0 / 2.5
        else:
            minutes_to_frost = max(-8.3333 * rh + 810.0, 60.0)
            risk_rate = 1.0 / (minutes_to_frost / 60.0)

        # Step E: frost level after this hour's running time
        risk_before_defrost = risk_level + runtime * risk_rate

        # Steps F-H: defrost if the level reaches 1
        if risk_before_defrost >= 1.0:
            risk_level = max(0.0, risk_before_defrost - 1.0)
            defrost_kwh = max(0.0, 0.0026 * rh - 0.0651)
        else:
            risk_level = risk_before_defrost
            defrost_kwh = 0.0

        defrost_kwh_list.append(defrost_kwh)
    return defrost_kwh_list


# =============================================================================
# Heating models (one hour each)
# =============================================================================
def cs_hp_heating(oat, load, size):
    """CS HP heating for one hour (script 6 lines 806-851). Returns script 6 column values."""
    heating = load > 0

    # Step 1: capacity from OAT (curve fitted on an 18 MBH unit)
    real_cap = 0.0
    if heating:
        real_cap = (0.000998 * oat ** 2 + 0.181 * oat + 7.15) * size / 18

    # Step 2: capacity lost to defrost below 40 F (curve fitted on a 48 MBH unit)
    defrost_cap = 0.0
    if oat < 40:
        defrost_cap = (0.0019 * oat ** 2 - 0.2303 * oat + 7.184) * size / 48

    # Step 3: capacity left after defrost
    adjusted_cap = real_cap - defrost_cap

    # Step 4: steady-state COP from OAT
    cop_ss = 0.0
    if heating:
        cop_ss = 0.000119 * oat ** 2 + 0.0417 * oat + 1.75

    # Step 5: can it meet the load? (uses capacity AFTER defrost)
    can_meet = 0
    if heating and adjusted_cap > load:
        can_meet = 1

    # Step 6: runtime (uses capacity BEFORE defrost)
    runtime = 0.0
    if can_meet == 1:
        runtime = load / real_cap

    # Step 7: cycling factor, set to 0 when the unit cannot meet the load
    plf = single_stage_plf(runtime, 0.0844, 0.8732) * can_meet

    # Step 8: COP after cycling
    cop_adj = cop_ss * can_meet * plf

    # Step 9: heating electricity
    heating_kwh = 0.0
    if can_meet > 0:
        heating_kwh = load / cop_adj / KWH_TO_KBTU

    # Step 10: fixed defrost electricity below 40 F while running
    defrost_kwh = 0.0
    if can_meet == 1 and oat < 40:
        defrost_kwh = (0.000127 * oat ** 2 - 0.0158 * oat + 0.514) * size / 48

    total_kwh = heating_kwh + defrost_kwh

    result = {
        "HP_CS_RealHeatCap": real_cap,
        "HP_CS_DefrostCap": defrost_cap,
        "HP_CS_AdjustedHeatCap": adjusted_cap,
        "HP_CS_COP_SS": cop_ss,
        "HP_CS_CanMeetLoad": can_meet,
        "HP_CS_Runtime": runtime,
        "HP_CS_PLF": plf,
        "HP_CS_COP_Adj": cop_adj,
        "HP_CS_Elec_Heating_kWh": heating_kwh,
        "HP_CS_Elec_Defrost_kWh": defrost_kwh,
        "HP_CS_Elec_Total_kWh": total_kwh,
    }
    return result


def hs_hp_heating(oat, load, size):
    """HS HP heating for one hour (script 6 lines 854-925). Returns script 6 column values."""
    heating = load > 0

    # Step 1: capacity from OAT (curve fitted on a 60 MBH unit)
    real_cap = 0.0
    if heating:
        real_cap = (0.00327 * oat ** 2 + 0.596 * oat + 24.3) * size / 60

    # Step 2: capacity lost to defrost below 40 F
    defrost_cap = 0.0
    if oat < 40:
        defrost_cap = (0.0019 * oat ** 2 - 0.23 * oat + 7.18) * size / 48

    # Step 3: capacity left after defrost
    adjusted_cap = real_cap - defrost_cap

    # Step 4: steady-state COP from OAT
    cop_ss = 0.0
    if heating:
        cop_ss = 0.0000838 * oat ** 2 + 0.0371 * oat + 1.69

    # Step 5: mode 1 = HP runs, mode 2 = HP too small (uses capacity AFTER defrost)
    mode = 0
    if heating:
        if adjusted_cap < load:
            mode = 2
        else:
            mode = 1

    # Step 6: runtime (uses capacity BEFORE defrost); mode 2 counts as full runtime
    runtime = 0.0
    if mode == 1:
        runtime = load / real_cap
    elif mode == 2:
        runtime = 1.0

    # Step 7: cycling factor
    plf = 0.0
    if mode == 2:
        plf = 1.0
    elif mode == 1:
        plf = single_stage_plf(runtime, 0.084, 0.87)

    # Step 8: COP after cycling (calculated for mode 2 too, but not used there)
    if mode == 2:
        cop_adj = cop_ss
    else:
        cop_adj = cop_ss * mode * plf

    # Step 9: HP electricity only in mode 1
    heating_kwh = 0.0
    if mode == 1:
        heating_kwh = load / cop_adj / KWH_TO_KBTU

    # Step 10: in mode 2 the HP is OFF and resistance covers the whole load (finding F10)
    backup_kwh = 0.0
    if mode == 2:
        backup_kwh = load / KWH_TO_KBTU

    # Step 11: fixed defrost electricity below 40 F, only in mode 1
    defrost_kwh = 0.0
    if mode == 1 and oat < 40:
        defrost_kwh = (0.000127 * oat ** 2 - 0.0158 * oat + 0.51) * size / 48

    total_kwh = heating_kwh + backup_kwh + defrost_kwh

    result = {
        "HP_HS_RealHeatCap": real_cap,
        "HP_HS_DefrostCap": defrost_cap,
        "HP_HS_AdjustedHeatCap": adjusted_cap,
        "HP_HS_COP_SS": cop_ss,
        "HP_HS_Mode": mode,
        "HP_HS_Runtime": runtime,
        "HP_HS_PLF": plf,
        "HP_HS_COP_Adj": cop_adj,
        "HP_HS_Elec_Heating_kWh": heating_kwh,
        "HP_HS_Elec_Backup_kWh": backup_kwh,
        "HP_HS_Elec_Defrost_kWh": defrost_kwh,
        "HP_HS_Elec_Total_kWh": total_kwh,
    }
    return result


def ccashp_heating_without_defrost(oat, load, size):
    """ccASHP heating for one hour, before defrost (script 6 lines 928-978).
    Defrost kWh needs the whole year (the frost counter carries over), so it is
    added later by frost_risk_defrost_for_year and ccashp_heating_total_kwh.
    """
    heating = load > 0

    # Step 1: capacity from OAT (straight line fitted on a 48 MBH unit). No defrost capacity loss.
    real_cap = 0.0
    if heating:
        real_cap = (0.34 * oat + 28) * size / 48

    # Step 2: mode 1 = HP covers the load, mode 2 = HP too small
    mode = 0
    if heating:
        if real_cap < load:
            mode = 2
        else:
            mode = 1

    # Step 3: compressor speed (VRF); never below 20%
    if mode == 1:
        vrf = max(load / real_cap, 0.2)
    elif load > real_cap:
        vrf = 1.0
    else:
        vrf = 0.0

    # Step 4: part load. Only below 20% speed is it load/capacity; otherwise 1.0
    plr = 0.0
    if heating:
        if vrf == 0.2:
            plr = load / real_cap
        else:
            plr = 1.0

    # Step 5: base COP from OAT
    base_cop = -0.00000736 * oat ** 3 + 0.000827 * oat ** 2 + 0.0237 * oat + 1.73

    # Step 6: low-load derate
    plf = 0.0
    if heating:
        plf = ccashp_low_load_derate(plr)

    # Step 7: COP (derated only when running at the 20% floor)
    cop = 0.0
    if heating:
        if vrf <= 0.2:
            cop = base_cop * plf
        else:
            cop = base_cop

    # Step 8: resistance covers ONLY the shortfall
    backup_mbh = 0.0
    if mode == 2:
        backup_mbh = load - real_cap

    result = {
        "ccASHP_RealHeatCap": real_cap,
        "ccASHP_Mode": mode,
        "ccASHP_VRF": vrf,
        "ccASHP_PLR": plr,
        "ccASHP_PLF": plf,
        "ccASHP_COP": cop,
        "ccASHP_BackupHeat_MBH": backup_mbh,
    }
    return result


def ccashp_heating_total_kwh(load, cop, backup_mbh, defrost_kwh):
    """ccASHP total heating electricity: HP part + defrost + resistance for the shortfall."""
    if load <= 0:
        return 0.0
    hp_kwh = ((load - backup_mbh) / KWH_TO_KBTU) / cop
    backup_kwh = backup_mbh / KWH_TO_KBTU
    return hp_kwh + defrost_kwh + backup_kwh


def variable_hp_operation(oat, load, size, spec, mode_name):
    """Shared COP King / Mild Master logic for one hour (script 6 lines 1731-1823, 1863-1949).
    mode_name is "heating" or "cooling". Returns capacities, COP, delivered heat
    or cooling, shortfall, runtime factor and HP electricity.
    """
    active = load > 0

    # Pick the heating or cooling curves and COP tables
    max_coeffs = spec[mode_name + "_max_capacity_coeffs"]
    min_coeffs = spec[mode_name + "_min_capacity_coeffs"]
    cop_max_table = spec[mode_name + "_cop_at_max_capacity"]
    cop_min_table = spec[mode_name + "_cop_at_min_capacity"]
    if mode_name == "heating":
        table_oat = HEATING_COP_TABLE_OAT_F
    else:
        table_oat = COOLING_COP_TABLE_OAT_F

    # Step 1: max and min capacity (fraction of size from a polynomial; never negative)
    cap_max = max(polynomial_value(max_coeffs, oat) * size, 0.0)
    cap_min_raw = max(polynomial_value(min_coeffs, oat) * size, 0.0)
    # Minimum capacity cannot be above maximum capacity
    cap_min = min(cap_min_raw, cap_max)

    # Step 2: COP at max and at min capacity from the tables
    cop_at_max = interpolate_clamped(oat, table_oat, cop_max_table)
    cop_at_min = interpolate_clamped(oat, table_oat, cop_min_table)

    # Step 3: load relative to minimum capacity
    plr = 0.0
    if active and cap_min > 0:
        plr = load / cap_min
    elif active:
        plr = math.inf

    # Step 4: which region the hour is in
    cycling = active and cap_min > 0 and load < cap_min
    within_capacity = active and cap_max > 0 and cap_min <= load <= cap_max
    above_max = active and (cap_max <= 0 or load > cap_max)

    # Step 5: cycling derate (only below minimum capacity)
    plf = 1.0
    if cycling:
        plf = variable_hp_cycling_derate(plr)

    # Step 6: runtime factor used for frost build-up
    rtf = 0.0
    if cycling and cap_max > 0:
        rtf = load / cap_max
    if within_capacity or (above_max and cap_max > 0):
        rtf = 1.0
    rtf = min(max(rtf, 0.0), 1.0)

    # Step 7: COP for the region
    cop = 0.0
    if cycling:
        cop = plf * cop_at_min
    if within_capacity:
        span = cap_max - cap_min
        fraction = 1.0
        if span > 0:
            fraction = (load - cap_min) / span
        fraction = min(max(fraction, 0.0), 1.0)
        cop = cop_at_min + fraction * (cop_at_max - cop_at_min)
    if above_max and cap_max > 0:
        cop = cop_at_max

    # Step 8: what the HP delivers and what is left over
    provided = 0.0
    shortfall = 0.0
    if active:
        provided = max(min(load, cap_max), 0.0)
        shortfall = max(load - cap_max, 0.0)

    # Step 9: HP electricity
    hp_kwh = 0.0
    if active and provided > 0 and cop > 0:
        hp_kwh = (provided / KWH_TO_KBTU) / cop

    # Script 6 reports capacities and PLF as 0 in hours with no load; do the same
    if not active:
        cap_max = 0.0
        cap_min = 0.0
        plf = 0.0

    result = {
        "cap_max": cap_max,
        "cap_min": cap_min,
        "plr": plr,
        "plf": plf,
        "rtf": rtf,
        "cop": cop,
        "provided": provided,
        "shortfall": shortfall,
        "hp_kwh": hp_kwh,
        "active": active,
    }
    return result


def variable_hp_heating_without_defrost(oat, load, size, spec, name):
    """COP King or Mild Master heating for one hour, before defrost. Resistance covers only the shortfall."""
    op = variable_hp_operation(oat, load, size, spec, "heating")

    # Resistance heat for the part the HP cannot cover
    backup_kwh = op["shortfall"] / KWH_TO_KBTU

    # Mode 1 = HP covers the load, 2 = HP at max plus resistance
    mode = 0
    if op["active"]:
        if load <= op["cap_max"] and op["cap_max"] > 0:
            mode = 1
        else:
            mode = 2

    result = {
        name + "_Heating_CapMax_MBH": op["cap_max"],
        name + "_Heating_CapMin_MBH": op["cap_min"],
        name + "_Heating_PLF": op["plf"],
        name + "_Heating_RTF": op["rtf"],
        name + "_Heating_COP": op["cop"],
        name + "_Heating_Provided_MBH": op["provided"],
        name + "_BackupHeat_MBH": op["shortfall"],
        name + "_Elec_Heating_kWh": op["hp_kwh"],
        name + "_Elec_Backup_kWh": backup_kwh,
        name + "_Mode": mode,
    }
    return result


# =============================================================================
# Cooling models (one hour each)
# =============================================================================
def single_stage_hp_cooling(oat, load, size, prefix):
    """CS HP or HS HP cooling for one hour (script 6 lines 1292-1506; both use the same curves).

    prefix is "HP_CS" or "HP_HS".
    """
    cooling = load > 0

    # Step A: total cooling capacity from OAT
    total_cap = 0.0
    if cooling:
        total_cap = (-0.000026 * oat ** 2 - 0.00004 * oat + 1.181909) * size

    # Step C: power draw at full capacity, kW (curve fitted on a 48 MBH unit)
    power_kw = 0.0
    if cooling:
        power_kw = (0.000336 * oat ** 2 - 0.018857 * oat + 2.757321) * size / 48

    # Step D: steady-state EER (MBH per kW)
    eer_ss = 0.0
    if cooling and power_kw > 0:
        eer_ss = total_cap / power_kw

    # Step F: part-load ratio, at most 1
    plr = 0.0
    if cooling and total_cap > 0:
        plr = min(1.0, load / total_cap)

    # Step G: cycling factor
    derate = 0.0
    if cooling:
        derate = single_stage_plf(plr, 0.0844, 0.8732)

    # Step H: EER after cycling
    eer_adj = 0.0
    if cooling:
        eer_adj = eer_ss * derate

    # Step I: cooling delivered (capacity if overloaded, otherwise the load)
    provided = 0.0
    if cooling:
        if plr >= 1.0:
            provided = total_cap
        else:
            provided = load

    # Step J: electricity, kWh = MBH / (MBH per kW) for a one-hour step
    cooling_kwh = 0.0
    if cooling and eer_adj > 0:
        cooling_kwh = provided / eer_adj

    result = {
        prefix + "_Cooling_TotalCap_MBH": total_cap,
        prefix + "_Cooling_PowerRate_kW": power_kw,
        prefix + "_Cooling_EER_SS": eer_ss,
        prefix + "_Cooling_PLR": plr,
        prefix + "_Cooling_DerateFactor": derate,
        prefix + "_Cooling_EER_Adj": eer_adj,
        prefix + "_Cooling_TotalCoolingProvided_MBH": provided,
        prefix + "_Cooling_Elec_kWh": cooling_kwh,
    }
    return result


def ccashp_cooling(oat, load, size):
    """ccASHP cooling for one hour (script 6 lines 1508-1612)."""
    cooling = load > 0

    # Step A: total cooling capacity from OAT
    total_cap = 0.0
    if cooling:
        total_cap = (-0.0000246 * oat ** 2 + 0.000846 * oat + 1.0) * size

    # Load as a fraction of capacity
    ratio = 0.0
    if cooling and total_cap > 0:
        ratio = load / total_cap

    # Step C: compressor speed (VRF), never below 20%
    vrf = 0.0
    if cooling and load < total_cap and total_cap > 0:
        vrf = max(ratio, 0.2)
    if cooling and load >= total_cap:
        vrf = 1.0

    # Step D: part load. Only at the 20% floor is it load/capacity; otherwise 1.0
    pl = 0.0
    if cooling:
        pl = 1.0
        if math.isclose(vrf, 0.2) and total_cap > 0:
            pl = load / total_cap

    # Step E: low-load derate
    derate = 0.0
    if cooling and pl > 0:
        derate = ccashp_low_load_derate(pl)

    # Step F: COP (straight line in OAT), derated only at the 20% floor
    base_cop = -0.0404 * oat + 7.3654
    cop = 0.0
    if cooling:
        if vrf <= 0.2:
            cop = base_cop * derate
        else:
            cop = base_cop

    # Step G: cooling delivered
    provided = 0.0
    if cooling:
        provided = min(load, total_cap)

    # Step H: electricity
    cooling_kwh = 0.0
    if cooling and cop > 0:
        cooling_kwh = (provided / KWH_TO_KBTU) / cop

    result = {
        "ccASHP_Cooling_TotalCap_MBH": total_cap,
        "ccASHP_Cooling_VRF": vrf,
        "ccASHP_Cooling_PL": pl,
        "ccASHP_Cooling_DerateFactor": derate,
        "ccASHP_Cooling_COP": cop,
        "ccASHP_Cooling_TotalCoolingProvided_MBH": provided,
        "ccASHP_Cooling_Elec_kWh": cooling_kwh,
    }
    return result


def variable_hp_cooling(oat, load, size, spec, name):
    """COP King or Mild Master cooling for one hour (script 6 lines 1863-1967)."""
    op = variable_hp_operation(oat, load, size, spec, "cooling")

    result = {
        name + "_Cooling_CapMax_MBH": op["cap_max"],
        name + "_Cooling_CapMin_MBH": op["cap_min"],
        name + "_Cooling_PLF": op["plf"],
        name + "_Cooling_COP": op["cop"],
        name + "_Cooling_TotalCoolingProvided_MBH": op["provided"],
        name + "_Cooling_UnmetLoad_MBH": op["shortfall"],
        name + "_Cooling_Elec_kWh": op["hp_kwh"],
    }
    return result


# =============================================================================
# Run every model on one house and compare with script 6
# =============================================================================
def run_all_models(oat_list, sh_list, sc_list, rh_list):
    """Run every heat pump model for all hours. Returns a dict of column name -> list of values."""
    my_columns = {}
    hour_count = len(oat_list)

    # Lists needed later for the year-long defrost counters
    ccashp_runtime = []
    ccashp_active = []
    ccashp_cop = []
    ccashp_backup = []
    copking_runtime = []
    copking_active = []
    mildmaster_runtime = []
    mildmaster_active = []

    for i in range(hour_count):
        oat = oat_list[i]
        sh = sh_list[i]
        sc = sc_list[i]

        # Run every one-hour model
        hour_results = []
        hour_results.append(cs_hp_heating(oat, sh, SIZE_CS_HP))
        hour_results.append(hs_hp_heating(oat, sh, SIZE_HS_HP))
        cc_heat = ccashp_heating_without_defrost(oat, sh, SIZE_CCASHP)
        hour_results.append(cc_heat)
        ck_heat = variable_hp_heating_without_defrost(oat, sh, SIZE_COPKING, COPKING_SPEC, "COPKing")
        hour_results.append(ck_heat)
        mm_heat = variable_hp_heating_without_defrost(oat, sh, SIZE_MILDMASTER, MILDMASTER_SPEC, "MildMaster")
        hour_results.append(mm_heat)
        hour_results.append(single_stage_hp_cooling(oat, sc, SIZE_CS_HP, "HP_CS"))
        hour_results.append(single_stage_hp_cooling(oat, sc, SIZE_HS_HP, "HP_HS"))
        hour_results.append(ccashp_cooling(oat, sc, SIZE_CCASHP))
        hour_results.append(variable_hp_cooling(oat, sc, SIZE_COPKING, COPKING_SPEC, "COPKing"))
        hour_results.append(variable_hp_cooling(oat, sc, SIZE_MILDMASTER, MILDMASTER_SPEC, "MildMaster"))

        # Store each value under its column name
        for result in hour_results:
            for column_name in result:
                if column_name not in my_columns:
                    my_columns[column_name] = []
                my_columns[column_name].append(result[column_name])

        # Remember what the defrost counters need
        ccashp_runtime.append(cc_heat["ccASHP_PLR"])
        ccashp_active.append(sh > 0)
        ccashp_cop.append(cc_heat["ccASHP_COP"])
        ccashp_backup.append(cc_heat["ccASHP_BackupHeat_MBH"])
        copking_runtime.append(ck_heat["COPKing_Heating_RTF"])
        copking_active.append(sh > 0 and ck_heat["COPKing_Heating_Provided_MBH"] > 0)
        mildmaster_runtime.append(mm_heat["MildMaster_Heating_RTF"])
        mildmaster_active.append(sh > 0 and mm_heat["MildMaster_Heating_Provided_MBH"] > 0)

    # ccASHP: defrost over the year, then total electricity
    cc_defrost = frost_risk_defrost_for_year(oat_list, rh_list, ccashp_runtime, ccashp_active)
    cc_total = []
    for i in range(hour_count):
        total = ccashp_heating_total_kwh(sh_list[i], ccashp_cop[i], ccashp_backup[i], cc_defrost[i])
        cc_total.append(total)
    my_columns["ccASHP_Elec_Defrost_kWh"] = cc_defrost
    my_columns["ccASHP_Elec_Total_kWh"] = cc_total

    # COP King and Mild Master: defrost over the year, then total electricity
    variable_units = [
        ("COPKing", copking_runtime, copking_active),
        ("MildMaster", mildmaster_runtime, mildmaster_active),
    ]
    for name, runtime_list, active_list in variable_units:
        defrost_list = frost_risk_defrost_for_year(oat_list, rh_list, runtime_list, active_list)
        total_list = []
        for i in range(hour_count):
            heating_kwh = my_columns[name + "_Elec_Heating_kWh"][i]
            backup_kwh = my_columns[name + "_Elec_Backup_kWh"][i]
            total_list.append(heating_kwh + backup_kwh + defrost_list[i])
        my_columns[name + "_Elec_Defrost_kWh"] = defrost_list
        my_columns[name + "_Elec_Total_kWh"] = total_list

    return my_columns


def main():
    """Read script 6 hourly results, rerun all heat pump models, and compare column by column."""
    # 1. Find which script 6 columns we rebuild, by running one dummy hour
    print("Reading", HOURLY_RESULTS_PATH.name)
    header = pd.read_csv(HOURLY_RESULTS_PATH, nrows=0)
    available_columns = list(header.columns)

    # 2. Read only the inputs plus the columns we compare
    input_columns = ["Hour", "OAT_F", "SH_MBH", "SC_MBH", "RH"]
    dummy_results = run_all_models([30.0], [10.0], [0.0], [70.0])
    compare_columns = []
    for column_name in dummy_results:
        if column_name in available_columns:
            compare_columns.append(column_name)
        else:
            print("  (not in script 6 output, skipped):", column_name)
    columns_to_read = input_columns + compare_columns
    script6 = pd.read_csv(HOURLY_RESULTS_PATH, usecols=columns_to_read)
    print("  Hours:", len(script6))

    # 3. Rerun every model on the same inputs
    oat_list = script6["OAT_F"].astype(float).tolist()
    sh_list = script6["SH_MBH"].astype(float).tolist()
    sc_list = script6["SC_MBH"].astype(float).tolist()
    rh_list = script6["RH"].astype(float).tolist()
    my_columns = run_all_models(oat_list, sh_list, sc_list, rh_list)

    # 4. Compare each column: annual sum and the largest hourly difference
    summary_rows = []
    # Collect the side-by-side columns in a plain dict first, then make one table at the end
    side_by_side_data = {}
    side_by_side_data["Hour"] = script6["Hour"]
    side_by_side_data["OAT_F"] = script6["OAT_F"]
    side_by_side_data["SH_MBH"] = script6["SH_MBH"]
    side_by_side_data["SC_MBH"] = script6["SC_MBH"]
    side_by_side_data["RH"] = script6["RH"]
    for column_name in compare_columns:
        mine = pd.Series(my_columns[column_name], dtype=float)
        theirs = script6[column_name].astype(float).reset_index(drop=True)
        difference = (mine - theirs).abs()
        summary_rows.append({
            "Column": column_name,
            "Annual_sum_mine": mine.sum(),
            "Annual_sum_script6": theirs.sum(),
            "Max_hourly_difference": difference.max(),
            "Hour_of_max_difference": int(script6["Hour"].iloc[int(difference.idxmax())]),
        })
        side_by_side_data["mine_" + column_name] = mine
        side_by_side_data["script6_" + column_name] = theirs

    summary = pd.DataFrame(summary_rows)
    side_by_side = pd.DataFrame(side_by_side_data)

    # 5. Save and print
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    summary_path = OUTPUT_FOLDER / (SITE_NAME + "_heat_pump_power_summary.csv")
    hourly_path = OUTPUT_FOLDER / (SITE_NAME + "_heat_pump_power_hourly.csv")
    summary.to_csv(summary_path, index=False)
    side_by_side.to_csv(hourly_path, index=False)

    pd.set_option("display.width", 200)
    pd.set_option("display.max_rows", 200)
    print("")
    # "{:,.4f}".format is a ready-made function that prints numbers with 4 decimals
    print(summary.to_string(index=False, float_format="{:,.4f}".format))
    print("")
    print("Saved:", summary_path)
    print("Saved:", hourly_path)


# =============================================================================
# Run the HP models straight from the Chicago load file (script 4 output)
# =============================================================================
LOAD_FILE_PATH = SCRIPT_FOLDER / "Updated_Input_Files" / "1800sqft" / (SITE_NAME + ".csv")

# Temperature bands (F) used to summarise defrost
DEFROST_BANDS_F = [(-10, 0), (0, 10), (10, 15), (15, 20), (20, 25), (25, 30), (30, 35), (35, 40)]


def read_load_file(load_file_path):
    """Read the script 4 hourly load file and return lists of OAT, SH, SC and RH."""
    load_table = pd.read_csv(load_file_path)
    oat_list = load_table["OAT, F"].astype(float).tolist()
    sh_list = load_table["SH, MBH"].astype(float).tolist()
    sc_list = load_table["SC, MBH"].astype(float).tolist()
    rh_list = load_table["RH"].astype(float).tolist()
    return oat_list, sh_list, sc_list, rh_list


def analyze_defrost_from_load_file(load_file_path=LOAD_FILE_PATH):
    """Run every HP model on the load file and summarise defrost kWh by temperature band.
    For CS HP and HS HP it also shows how long the unit runs, both with the
    capacity before defrost (what script 6 uses) and after defrost.
    Saves an hourly table and a band summary into the my_checks folder.
    """
    # 1. Read the load file and run all models
    print("")
    print("Reading load file:", load_file_path.name)
    oat_list, sh_list, sc_list, rh_list = read_load_file(load_file_path)
    my_columns = run_all_models(oat_list, sh_list, sc_list, rh_list)
    hour_count = len(oat_list)

    # 2. Hourly table with the defrost-related columns
    hourly_data = {}
    hourly_data["OAT_F"] = oat_list
    hourly_data["SH_MBH"] = sh_list
    hourly_data["RH"] = rh_list
    for prefix in ["HP_CS", "HP_HS"]:
        # Runtime after defrost = load / capacity left after defrost (only when the HP runs)
        runtime_after_defrost = []
        for i in range(hour_count):
            runtime_before = my_columns[prefix + "_Runtime"][i]
            adjusted_cap = my_columns[prefix + "_AdjustedHeatCap"][i]
            heating_kwh = my_columns[prefix + "_Elec_Heating_kWh"][i]
            if heating_kwh > 0 and adjusted_cap > 0:
                runtime_after_defrost.append(sh_list[i] / adjusted_cap)
            else:
                runtime_after_defrost.append(0.0)
        hourly_data[prefix + "_RealHeatCap"] = my_columns[prefix + "_RealHeatCap"]
        hourly_data[prefix + "_DefrostCap"] = my_columns[prefix + "_DefrostCap"]
        hourly_data[prefix + "_AdjustedHeatCap"] = my_columns[prefix + "_AdjustedHeatCap"]
        hourly_data[prefix + "_Runtime_before_defrost"] = my_columns[prefix + "_Runtime"]
        hourly_data[prefix + "_Runtime_after_defrost"] = runtime_after_defrost
        hourly_data[prefix + "_Elec_Heating_kWh"] = my_columns[prefix + "_Elec_Heating_kWh"]
        hourly_data[prefix + "_Elec_Defrost_kWh"] = my_columns[prefix + "_Elec_Defrost_kWh"]
    for name in ["ccASHP", "COPKing", "MildMaster"]:
        hourly_data[name + "_Elec_Defrost_kWh"] = my_columns[name + "_Elec_Defrost_kWh"]
    hourly_table = pd.DataFrame(hourly_data)

    # 3. Band summary
    summary_rows = []
    for band in DEFROST_BANDS_F:
        low = band[0]
        high = band[1]
        row = {"OAT_band_F": str(low) + " to " + str(high)}

        # Hours in this band with a heating load
        heating_hours = 0
        for i in range(hour_count):
            if low <= oat_list[i] < high and sh_list[i] > 0:
                heating_hours = heating_hours + 1
        row["Heating_hours"] = heating_hours

        # Single-stage HPs: hours running, average runtime before/after defrost, defrost kWh
        for prefix in ["HP_CS", "HP_HS"]:
            running_hours = 0
            runtime_before_total = 0.0
            runtime_after_total = 0.0
            defrost_total = 0.0
            for i in range(hour_count):
                in_band = low <= oat_list[i] < high
                running = hourly_table[prefix + "_Elec_Heating_kWh"].iloc[i] > 0
                if in_band and running:
                    running_hours = running_hours + 1
                    runtime_before_total = runtime_before_total + hourly_table[prefix + "_Runtime_before_defrost"].iloc[i]
                    runtime_after_total = runtime_after_total + hourly_table[prefix + "_Runtime_after_defrost"].iloc[i]
                    defrost_total = defrost_total + hourly_table[prefix + "_Elec_Defrost_kWh"].iloc[i]
            average_before = 0.0
            average_after = 0.0
            if running_hours > 0:
                average_before = runtime_before_total / running_hours
                average_after = runtime_after_total / running_hours
            row[prefix + "_hours_running"] = running_hours
            row[prefix + "_avg_runtime_before_defrost"] = round(average_before, 2)
            row[prefix + "_avg_runtime_after_defrost"] = round(average_after, 2)
            row[prefix + "_defrost_kWh"] = round(defrost_total, 1)

        # Frost-counter HPs: defrost kWh only
        for name in ["ccASHP", "COPKing", "MildMaster"]:
            defrost_total = 0.0
            for i in range(hour_count):
                if low <= oat_list[i] < high:
                    defrost_total = defrost_total + hourly_table[name + "_Elec_Defrost_kWh"].iloc[i]
            row[name + "_defrost_kWh"] = round(defrost_total, 1)

        summary_rows.append(row)

    band_summary = pd.DataFrame(summary_rows)

    # 4. Save and print
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    hourly_path = OUTPUT_FOLDER / (SITE_NAME + "_defrost_hourly_from_load_file.csv")
    summary_path = OUTPUT_FOLDER / (SITE_NAME + "_defrost_by_OAT_band.csv")
    hourly_table.to_csv(hourly_path, index=False)
    band_summary.to_csv(summary_path, index=False)

    print("")
    print("Defrost by OAT band (" + SITE_NAME + ")")
    print(band_summary.to_string(index=False))
    print("")
    print("Annual defrost kWh:")
    for name in ["HP_CS", "HP_HS", "ccASHP", "COPKing", "MildMaster"]:
        annual = sum(my_columns[name + "_Elec_Defrost_kWh"])
        print("  " + name + ":", round(annual, 1))
    print("Saved:", hourly_path)
    print("Saved:", summary_path)
    return band_summary


# ---------------------------------------------------------------------------
# Example plot: same defrost kWh at every runtime, at one fixed OAT
# Holds OAT fixed and changes only the load, so only runtime changes.
# Heating kWh rises with runtime; defrost kWh stays flat.
# ---------------------------------------------------------------------------

# Temperature used for the example (must be below 40 F so defrost applies)
EXAMPLE_OAT_F = 30.0


def plot_defrost_vs_runtime_example(oat=EXAMPLE_OAT_F):
    """Plot heating and defrost kWh against runtime for CS and HS HPs at one OAT, e.g. 30 F."""
    # matplotlib is only needed for this plot, so import it here
    import matplotlib.pyplot as plt

    # The two single-stage models, their sizes and column prefixes
    units = [
        ("HP_CS", "CS HP", cs_hp_heating, SIZE_CS_HP),
        ("HP_HS", "HS HP", hs_hp_heating, SIZE_HS_HP),
    ]

    # Colors (blue = heating, orange = defrost) and text colors
    heating_color = "#2a78d6"
    defrost_color = "#eb6834"
    text_color = "#3d3d3a"
    grid_color = "#e6e5e0"

    # One panel per unit, sharing the same kWh axis
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)

    for panel_index in range(len(units)):
        prefix = units[panel_index][0]
        label = units[panel_index][1]
        model = units[panel_index][2]
        size = units[panel_index][3]
        axis = axes[panel_index]

        # Run once with a tiny load to read the capacities at this OAT
        probe = model(oat, 0.001, size)
        real_cap = probe[prefix + "_RealHeatCap"]
        adjusted_cap = probe[prefix + "_AdjustedHeatCap"]

        # Highest runtime the HP can reach (load just under capacity after defrost)
        max_runtime = adjusted_cap / real_cap * 0.999

        # Step through runtimes from 5% up to that maximum
        runtime_list = []
        heating_list = []
        defrost_list = []
        steps = 60
        for step in range(steps + 1):
            runtime = 0.05 + (max_runtime - 0.05) * step / steps
            # Load that gives this runtime (script 6 runtime = load / real capacity)
            load = runtime * real_cap
            result = model(oat, load, size)
            runtime_list.append(runtime)
            heating_list.append(result[prefix + "_Elec_Heating_kWh"])
            defrost_list.append(result[prefix + "_Elec_Defrost_kWh"])

        # Draw the two lines
        axis.plot(runtime_list, heating_list, color=heating_color, linewidth=2, label="Heating kWh")
        axis.plot(runtime_list, defrost_list, color=defrost_color, linewidth=2, label="Defrost kWh")

        # Label the ends of the lines directly
        last = len(runtime_list) - 1
        axis.annotate("Heating {:.2f}".format(heating_list[last]),
                      (runtime_list[last], heating_list[last]),
                      xytext=(-6, 8), textcoords="offset points", ha="right",
                      fontsize=9, color=text_color)
        axis.annotate("Defrost {:.3f} (flat)".format(defrost_list[last]),
                      (runtime_list[last], defrost_list[last]),
                      xytext=(-6, 8), textcoords="offset points", ha="right",
                      fontsize=9, color=text_color)
        axis.annotate("Defrost {:.3f}".format(defrost_list[0]),
                      (runtime_list[0], defrost_list[0]),
                      xytext=(4, 8), textcoords="offset points", ha="left",
                      fontsize=9, color=text_color)

        # Titles, axes and a light grid
        axis.set_title(label + " (" + str(int(size)) + " MBH) at " + str(oat) + " F",
                       fontsize=11, color=text_color, loc="left")
        axis.set_xlabel("Runtime (fraction of the hour)", color=text_color)
        axis.set_xlim(0, 1)
        axis.grid(True, color=grid_color, linewidth=0.8)
        axis.set_axisbelow(True)
        for side in ["top", "right"]:
            axis.spines[side].set_visible(False)
        for side in ["left", "bottom"]:
            axis.spines[side].set_color("#b5b4ad")
        axis.tick_params(colors=text_color)

    # Shared y label and legend
    axes[0].set_ylabel("Electricity in the hour (kWh)", color=text_color)
    axes[0].set_ylim(bottom=0)
    axes[1].legend(loc="upper left", frameon=False)
    figure.suptitle("Same OAT, different runtime: heating kWh rises, defrost kWh does not change",
                    fontsize=12, color=text_color, x=0.01, ha="left")
    figure.tight_layout()

    # Save the plot
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    out_path = OUTPUT_FOLDER / (SITE_NAME + "_defrost_vs_runtime_example_" + str(int(oat)) + "F.png")
    figure.savefig(out_path, dpi=150)
    plt.close(figure)
    print("Saved:", out_path)
    return out_path


if __name__ == "__main__":
    main()
    analyze_defrost_from_load_file(LOAD_FILE_PATH)
    plot_defrost_vs_runtime_example(EXAMPLE_OAT_F)
