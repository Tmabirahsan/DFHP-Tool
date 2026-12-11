"""Hand-verify selected Chicago hours and run energy-balance / annual-sum checks on Script 6 outputs."""
from pathlib import Path

import numpy as np
import pandas as pd

# Paths (all read only)
SOURCE_DIR = Path(
    r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents"
    r"\General\Application Development\Phase 2\23433"
)
SITE_NAME = "Chicago_IL_2022_1980_1800sqft"
OUT_DIR = SOURCE_DIR / "Batch_Results_Phase 2" / SITE_NAME
HOURLY_FILE = OUT_DIR / f"{SITE_NAME}_Hourly_Results.csv"
SUMMARY_FILE = OUT_DIR / "Data_Summary.csv"

# Chicago sizing from site_configurations_ph2.csv (site_id 1), MBH
FURNACE_SZ = 55.0
HP_CS_SZ = 36.0
HP_HS_SZ = 60.0
CCASHP_SZ = 60.0
AC_SZ = 36.0
COPKING_SZ = 60.0
KWH_TO_KBTU = 3.413


def plf_cubic(x):
    """Part-load factor curve used for single-speed HP heating and AC/HP cooling, e.g. plf_cubic(0.3)."""
    if x < 0.5:
        result = 1.81 * x ** 3 - 3.59 * x ** 2 + 2.37 * x + 0.406
    else:
        result = 0.0844 * x + 0.8732
    return result


def check_furnace95(row):
    """Recompute AFUE-95 furnace gas (kBtu) and fan electricity (kWh) for one hour."""
    sh = row["SH_MBH"]
    # Part load as coded: load / size * AFUE
    pl = sh / FURNACE_SZ * 0.95
    # Part-load efficiency curve, normalised so PL=1 gives the AFUE
    eff = (-0.07713 * pl ** 2 + 0.23495 * pl + 0.7922) * 0.95 / 0.95
    # Gas input = delivered heat / efficiency
    gas = sh / eff
    # Fan electricity as a fraction of gas input
    elec = gas * (-0.013 * pl + 0.0386) / KWH_TO_KBTU
    return {"F95_PL": pl, "F95_Eff": eff, "F95_Gas_kBtu": gas, "F95_Elec_kWh": elec}


def check_hp_cs(row):
    """Recompute the cooling-sized HP heating capacity, COP and electricity for one hour."""
    t = row["OAT_F"]
    sh = row["SH_MBH"]
    # Capacity curve (normalised to an 18 MBH reference unit) times size
    cap = (0.000998 * t ** 2 + 0.181 * t + 7.15) * HP_CS_SZ / 18
    # Defrost capacity loss only below 40 F
    if t < 40:
        defrost_cap = (0.0019 * t ** 2 - 0.2303 * t + 7.184) * HP_CS_SZ / 48
    else:
        defrost_cap = 0.0
    adj_cap = cap - defrost_cap
    # Steady-state COP curve
    cop_ss = 0.000119 * t ** 2 + 0.0417 * t + 1.75
    # Can it meet the full load?
    can_meet = 1 if adj_cap > sh else 0
    elec_total = 0.0
    cop_adj = 0.0
    if can_meet == 1:
        runtime = sh / cap
        plf = plf_cubic(runtime)
        cop_adj = cop_ss * plf
        elec_heat = sh / cop_adj / KWH_TO_KBTU
        if t < 40:
            elec_defrost = (0.000127 * t ** 2 - 0.0158 * t + 0.514) * HP_CS_SZ / 48
        else:
            elec_defrost = 0.0
        elec_total = elec_heat + elec_defrost
    return {"CS_Cap": cap, "CS_AdjCap": adj_cap, "CS_COP_SS": cop_ss, "CS_CanMeet": can_meet,
            "CS_COP_Adj": cop_adj, "CS_Elec_Total": elec_total}


def check_hp_hs(row):
    """Recompute the heating-sized HP capacity, mode, and electricity for one hour."""
    t = row["OAT_F"]
    sh = row["SH_MBH"]
    cap = (0.00327 * t ** 2 + 0.596 * t + 24.3) * HP_HS_SZ / 60
    if t < 40:
        defrost_cap = (0.0019 * t ** 2 - 0.23 * t + 7.18) * HP_HS_SZ / 48
    else:
        defrost_cap = 0.0
    adj_cap = cap - defrost_cap
    cop_ss = 0.0000838 * t ** 2 + 0.0371 * t + 1.69
    # Mode 2 = HP cannot meet load -> HP off, resistance backup serves whole load
    if adj_cap < sh:
        mode = 2
        elec_total = sh / KWH_TO_KBTU
    else:
        mode = 1
        runtime = sh / cap
        if runtime < 0.5:
            plf = 1.81 * runtime ** 3 - 3.59 * runtime ** 2 + 2.37 * runtime + 0.406
        else:
            plf = 0.084 * runtime + 0.87
        elec_heat = sh / (cop_ss * plf) / KWH_TO_KBTU
        if t < 40:
            elec_defrost = (0.000127 * t ** 2 - 0.0158 * t + 0.51) * HP_HS_SZ / 48
        else:
            elec_defrost = 0.0
        elec_total = elec_heat + elec_defrost
    return {"HS_Cap": cap, "HS_AdjCap": adj_cap, "HS_Mode": mode, "HS_Elec_Total": elec_total}


def check_ccashp(row):
    """Recompute ccASHP capacity, COP, backup (defrost taken from the file because it is path dependent)."""
    t = row["OAT_F"]
    sh = row["SH_MBH"]
    cap = (0.34 * t + 28) * CCASHP_SZ / 48
    base_cop = -0.00000736 * t ** 3 + 0.000827 * t ** 2 + 0.0237 * t + 1.73
    if sh > cap:
        backup = sh - cap
        cop = base_cop
    else:
        backup = 0.0
        ratio = sh / cap
        if ratio <= 0.2:
            plf = 43.92 * ratio ** 3 - 36.78 * ratio ** 2 + 9.82 * ratio + 0.011
            cop = base_cop * plf
        else:
            cop = base_cop
    hp_elec = (sh - backup) / KWH_TO_KBTU / cop
    elec_total = hp_elec + backup / KWH_TO_KBTU + row["ccASHP_Elec_Defrost_kWh"]
    return {"CC_Cap": cap, "CC_COP": cop, "CC_Backup_MBH": backup, "CC_Elec_Total": elec_total}


def check_ac(row):
    """Recompute the OEM-method AC cooling electricity for one hour."""
    t = row["OAT_F"]
    sc = row["SC_MBH"]
    cap = (-0.000026 * t ** 2 + 0.000027 * t + 1.157872) * AC_SZ
    power = (0.000268 * t ** 2 - 0.014029 * t + 2.486161) * AC_SZ / 48
    eer = cap / power
    plr = min(1.0, sc / cap)
    eer_adj = eer * plf_cubic(plr)
    if plr >= 1.0:
        provided = cap
    else:
        provided = sc
    elec = provided / eer_adj
    return {"AC_Cap": cap, "AC_EER_SS": eer, "AC_PLR": plr, "AC_Elec": elec}


def check_hp_cs_cooling(row):
    """Recompute HP_CS cooling electricity for one hour."""
    t = row["OAT_F"]
    sc = row["SC_MBH"]
    cap = (-0.000026 * t ** 2 - 0.00004 * t + 1.181909) * HP_CS_SZ
    power = (0.000336 * t ** 2 - 0.018857 * t + 2.757321) * HP_CS_SZ / 48
    eer = cap / power
    plr = min(1.0, sc / cap)
    eer_adj = eer * plf_cubic(plr)
    if plr >= 1.0:
        provided = cap
    else:
        provided = sc
    elec = provided / eer_adj
    return {"CSc_Cap": cap, "CSc_EER_SS": eer, "CSc_Elec": elec}


def compare(label, mine, file_value):
    """Print my value next to the file value and the relative difference."""
    if abs(file_value) > 1e-12:
        rel = (mine - file_value) / file_value
    else:
        rel = mine - file_value
    print(f"    {label:28s} hand={mine:12.5f}  file={file_value:12.5f}  diff={rel:+.2e}")


def main():
    """Pick sample hours, recompute them by hand, and run whole-year checks."""
    # Load only the base (non-strategy) columns plus a few strategy columns
    header = pd.read_csv(HOURLY_FILE, nrows=0).columns
    keep_cols = []
    for column in header:
        if not column.startswith("Sys"):
            keep_cols.append(column)
        elif column.endswith("_Mode") or column.endswith("_Total_Elec_kWh") or column.endswith("_Total_Gas_kBtu") \
                or column.endswith("_Cost_USD") or column.endswith("_GHG_lbs") or column.endswith("_Total_Elec_Demand_kW") \
                or column.endswith("_Heating_Elec_Demand_kW") or column.endswith("_HP_Backup_Elec_kWh"):
            keep_cols.append(column)
    df = pd.read_csv(HOURLY_FILE, usecols=keep_cols, low_memory=False)
    print("Hourly rows:", len(df), " columns kept:", len(keep_cols), " of", len(header))

    # ---- Pick sample hours ----
    heating = df[df["SH_MBH"] > 0]
    coldest_idx = heating["OAT_F"].idxmin()
    near30_idx = (heating["OAT_F"] - 30).abs().idxmin()
    near50_idx = (heating["OAT_F"] - 50).abs().idxmin()
    hottest_idx = df["SC_MBH"].idxmax()
    sample = {"coldest": coldest_idx, "~30F": near30_idx, "~50F": near50_idx, "peak cooling": hottest_idx}

    for name, idx in sample.items():
        row = df.loc[idx]
        print(f"\n=== {name}: Hour {row['Hour']} {row['Time']}  OAT={row['OAT_F']:.2f} F  RH={row['RH']:.1f}  "
              f"SH={row['SH_MBH']:.3f}  SC={row['SC_MBH']:.3f} MBH  MOER={row['Hourly_MOER_lbs_per_MWh']}")
        if row["SH_MBH"] > 0:
            f = check_furnace95(row)
            compare("Furnace95_Eff", f["F95_Eff"], row["Furnace95_Eff"])
            compare("Furnace95_Gas kBtu", f["F95_Gas_kBtu"], row["Furnace95_Gas"])
            compare("Furnace95_Elec kWh", f["F95_Elec_kWh"], row["Furnace95_Elec_kWh"])
            cs = check_hp_cs(row)
            compare("HP_CS AdjCap MBH", cs["CS_AdjCap"], row["HP_CS_AdjustedHeatCap"])
            compare("HP_CS COP_SS", cs["CS_COP_SS"], row["HP_CS_COP_SS"])
            compare("HP_CS CanMeet", cs["CS_CanMeet"], row["HP_CS_CanMeetLoad"])
            compare("HP_CS Elec_Total kWh", cs["CS_Elec_Total"], row["HP_CS_Elec_Total_kWh"])
            hs = check_hp_hs(row)
            compare("HP_HS AdjCap MBH", hs["HS_AdjCap"], row["HP_HS_AdjustedHeatCap"])
            compare("HP_HS Mode", hs["HS_Mode"], row["HP_HS_Mode"])
            compare("HP_HS Elec_Total kWh", hs["HS_Elec_Total"], row["HP_HS_Elec_Total_kWh"])
            cc = check_ccashp(row)
            compare("ccASHP Cap MBH", cc["CC_Cap"], row["ccASHP_RealHeatCap"])
            compare("ccASHP COP", cc["CC_COP"], row["ccASHP_COP"])
            compare("ccASHP Backup MBH", cc["CC_Backup_MBH"], row["ccASHP_BackupHeat_MBH"])
            compare("ccASHP Elec_Total kWh", cc["CC_Elec_Total"], row["ccASHP_Elec_Total_kWh"])
            print(f"    COPKing: CapMax={row['COPKing_Heating_CapMax_MBH']:.2f} CapMin={row['COPKing_Heating_CapMin_MBH']:.2f} "
                  f"COP={row['COPKing_Heating_COP']:.3f} Backup={row['COPKing_BackupHeat_MBH']:.2f} MBH Elec={row['COPKing_Elec_Total_kWh']:.3f}")
            # Strategy picks for a few hybrids
            for prefix in ["Sys07_HYB2_CostDriven", "Sys10_HYB2_35F", "Sys12_HYB3_EmissionDriven", "Sys14_HYB3_30F", "Sys29_ASHP"]:
                print(f"    {prefix:28s} mode={row[prefix + '_Mode']:10s} elec={row[prefix + '_Total_Elec_kWh']:.3f} kWh "
                      f"gas={row[prefix + '_Total_Gas_kBtu']:.3f} kBtu cost=${row[prefix + '_Cost_USD']:.4f}")
            # Price-ratio check: HP cost vs furnace cost
            print(f"    hourly cost: F95=${row['Furnace95_Total_Cost_USD']:.4f}  HP_HS=${row['HP_HS_Total_Cost_USD']:.4f}  "
                  f"ccASHP=${row['ccASHP_Total_Cost_USD']:.4f}  COPKing=${row['COPKing_Total_Cost_USD']:.4f}")
        if row["SC_MBH"] > 0:
            ac = check_ac(row)
            compare("AC Cap MBH", ac["AC_Cap"], row["AC_Cooling_TotalCap_MBH"])
            compare("AC EER_SS", ac["AC_EER_SS"], row["AC_Cooling_EER_SS"])
            compare("AC Elec kWh", ac["AC_Elec"], row["AC_Cooling_Elec_kWh"])
            csc = check_hp_cs_cooling(row)
            compare("HP_CS cool Elec kWh", csc["CSc_Elec"], row["HP_CS_Cooling_Elec_kWh"])
            print(f"    ccASHP cooling COP={row['ccASHP_Cooling_COP']:.3f}  elec={row['ccASHP_Cooling_Elec_kWh']:.3f}; "
                  f"COPKing cooling COP={row['COPKing_Cooling_COP']:.3f} unmet={row['COPKing_Cooling_UnmetLoad_MBH']:.2f}")

    # ---- Whole-year checks ----
    print("\n=== Whole-year checks ===")
    print("OAT range (F):", df["OAT_F"].min(), "to", df["OAT_F"].max())
    print("Heating hours:", int((df["SH_MBH"] > 0).sum()), " cooling hours:", int((df["SC_MBH"] > 0).sum()))
    print("Annual SH load kBtu:", round(df["SH_MBH"].sum(), 1), " (therms:", round(df["SH_MBH"].sum() / 100, 1), ")")
    print("Annual SC load kBtu:", round(df["SC_MBH"].sum(), 1))
    print("Peak SH MBH:", round(df["SH_MBH"].max(), 2), " furnace output capacity 55*0.95 =", 55 * 0.95)

    # Furnace seasonal efficiency
    for afue in (80, 90, 95):
        gas = df[f"Furnace{afue}_Gas"].sum()
        print(f"Furnace{afue}: annual gas {gas:.0f} kBtu, seasonal eff = {df['SH_MBH'].sum() / gas:.3f}, "
              f"mean PL (heating hrs) = {df.loc[df['SH_MBH'] > 0, f'Furnace{afue}_PL'].mean():.3f}")

    # Unmet / capacity-limited hours per equipment
    print("HP_CS cannot meet load (heating hrs):", int(((df["SH_MBH"] > 0) & (df["HP_CS_CanMeetLoad"] == 0)).sum()))
    print("HP_HS mode 2 (backup only) hours:", int((df["HP_HS_Mode"] == 2).sum()))
    print("ccASHP mode 2 (partial backup) hours:", int((df["ccASHP_Mode"] == 2).sum()))
    print("COPKing heating mode 2 hours:", int((df["COPKing_Mode"] == 2).sum()),
          " MildMaster mode 2 hours:", int((df["MildMaster_Mode"] == 2).sum()))
    print("ccASHP hours at VRF<=0.2 (cycling):", int(((df["ccASHP_Mode"] == 1) & (df["ccASHP_VRF"] <= 0.2)).sum()))
    print("COPKing heating cycling hours (load<CapMin):",
          int(((df["SH_MBH"] > 0) & (df["SH_MBH"] < df["COPKing_Heating_CapMin_MBH"])).sum()))
    print("Max ccASHP COP:", round(df["ccASHP_COP"].max(), 3), " min (heating):",
          round(df.loc[df["SH_MBH"] > 0, "ccASHP_COP"].min(), 3))

    # Energy balance: ccASHP delivered heat = HP part + backup = load
    cc_delivered = (df["SH_MBH"] - df["ccASHP_BackupHeat_MBH"]) + df["ccASHP_BackupHeat_MBH"]
    print("ccASHP balance max |delivered-load|:", float((cc_delivered - df["SH_MBH"]).abs().max()))
    ck_delivered = df["COPKing_Heating_Provided_MBH"] + df["COPKing_BackupHeat_MBH"]
    print("COPKing balance max |delivered-load|:", float((ck_delivered - df["SH_MBH"]).abs().max()))

    # Cooling unmet hours (load above capacity) for each cooling device
    ac_short = (df["SC_MBH"] > df["AC_Cooling_TotalCap_MBH"]) & (df["SC_MBH"] > 0)
    print("AC unmet cooling hours:", int(ac_short.sum()), " unmet kBtu:",
          round((df["SC_MBH"] - df["AC_Cooling_TotalCoolingProvided_MBH"]).clip(lower=0).sum(), 2))
    csc_short = (df["SC_MBH"] > df["HP_CS_Cooling_TotalCap_MBH"]) & (df["SC_MBH"] > 0)
    print("HP_CS unmet cooling hours:", int(csc_short.sum()))
    print("ccASHP unmet cooling hours:", int(((df["SC_MBH"] > df["ccASHP_Cooling_TotalCap_MBH"]) & (df["SC_MBH"] > 0)).sum()))
    print("COPKing unmet cooling hrs:", int((df["COPKing_Cooling_UnmetLoad_MBH"] > 0).sum()),
          " kBtu:", round(df["COPKing_Cooling_UnmetLoad_MBH"].sum(), 1))
    print("MildMaster unmet cooling hrs:", int((df["MildMaster_Cooling_UnmetLoad_MBH"] > 0).sum()),
          " kBtu:", round(df["MildMaster_Cooling_UnmetLoad_MBH"].sum(), 1),
          " min OAT with SC>0:", df.loc[df["SC_MBH"] > 0, "OAT_F"].min())
    print("Max AC sensible-capacity shortfall vs SC (no latent split in input):",
          round((df["SC_MBH"] - df["AC_Cooling_SensibleCap_MBH"]).max(), 2))

    # Annual sums from hourly vs Data_Summary
    summary = pd.read_csv(SUMMARY_FILE)
    prefixes = {"AFUE-95%": "Sys01_Baseline_Furnace95", "HYB2 Switchover-35°F": "Sys10_HYB2_35F",
                "HYB3 Smart Control-Emission": "Sys12_HYB3_EmissionDriven", "9 HSPF ASHP": "Sys29_ASHP",
                "COP King": "Sys31_COPKing"}
    print("\nAnnual sums: hourly vs Data_Summary")
    for strategy, prefix in prefixes.items():
        hourly_elec = df[prefix + "_Total_Elec_kWh"].sum()
        hourly_gas = df[prefix + "_Total_Gas_kBtu"].sum()
        # Find the strategy row by prefix match (degree sign can be mis-encoded)
        match = None
        for i in range(len(summary)):
            text = str(summary.loc[i, "Strategy"])
            if text.replace("\ufffd", "°") == strategy or text == strategy:
                match = summary.loc[i]
        if match is None:
            print("  missing", strategy)
            continue
        print(f"  {strategy:30s} elec {hourly_elec:10.1f} vs {match['Annual_Total_Electricity_kWh']:10.1f} kWh | "
              f"gas {hourly_gas:9.1f} vs {match['Annual_Gas_kBtu']:9.1f} kBtu | "
              f"peak kW {df[prefix + '_Total_Elec_Demand_kW'].max():.2f} vs {match['Annual_Peak_Total_Electricity_Demand_kW']:.2f}")

    # Energy-factor alignment check: hour 1 of loads should use factor hour 0 (first 5-min block)
    factor = pd.read_csv(SOURCE_DIR / "Updated_Input_Files" / "Energy_factor_Chicago_IL_2022.csv")
    first_hour_moer = factor.loc[factor["Hour"] < 1, "MOER (lbs/MW-h)"].mean()
    second_hour_moer = factor.loc[(factor["Hour"] >= 1) & (factor["Hour"] < 2), "MOER (lbs/MW-h)"].mean()
    print(f"\nMOER alignment: factor hour 0 mean={first_hour_moer:.1f}, factor hour 1 mean={second_hour_moer:.1f}, "
          f"value used for load Hour 1 = {df.loc[0, 'Hourly_MOER_lbs_per_MWh']:.1f}")

    # Effective price ratio
    elec_price = df["Hourly_Elec_Price_USD_per_kWh"].mean()
    gas_price = df["Hourly_Gas_Price_USD_per_kBtu"].mean()
    breakeven_cop = (elec_price / KWH_TO_KBTU) / (gas_price / 0.95)
    print(f"Elec ${elec_price}/kWh, gas ${gas_price}/kBtu = ${gas_price * 100:.2f}/therm; "
          f"break-even HP COP vs 95% furnace = {breakeven_cop:.2f}")


if __name__ == "__main__":
    main()
