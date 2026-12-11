"""Read-only cross-checks of Script 6A (Table 1) and Script 7 (Table 2) outputs for one site.

This script only READS files in the SharePoint source folder. Everything it
prints goes to the console (redirect to a file in the scratch folder).
"""

from pathlib import Path

import numpy as np
import pandas as pd

# Paths (read-only source)
SOURCE_DIR = Path(
    r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology"
    r"\23433 Res Space Heating Tool - Phase 2 - Documents\General"
    r"\Application Development\Phase 2\23433"
)
SITE = "Chicago_IL_2022_1980_1800sqft"
HOURLY_FILE = SOURCE_DIR / "Batch_Results_Phase 2" / SITE / f"{SITE}_Hourly_Results.csv"
T1_SITE_FILE = SOURCE_DIR / "Script6_Table1_Fixed_Switchover" / SITE / "Table1_Fixed_Switchover_Lookup.csv"
T1_ALL_FILE = SOURCE_DIR / "Script6_Table1_Fixed_Switchover" / "Table1_Fixed_Switchover_Lookup_All_Sites.csv"
T2_SITE_FILE = SOURCE_DIR / "Script7_Smart_Cost_Analysis" / SITE / "Table2_Smart_Cost_Price_Ratio_Lookup.csv"
T2_ALL_FILE = SOURCE_DIR / "Script7_Smart_Cost_Analysis" / "Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv"
SWITCH_FILE = SOURCE_DIR / "Script7_Smart_Cost_Analysis" / "Table2_All_Cases_EG_Switchover_Analysis.csv"
S6_ELEC_FILE = SOURCE_DIR / "Batch_Results_Phase 2" / SITE / "Annual_Electricity_Consumption_by_End_Use.csv"
S6_KBTU_FILE = SOURCE_DIR / "Batch_Results_Phase 2" / SITE / "Annual_HVAC_Energy_by_Fuel_and_End_Use_kBtu.csv"
S6_PEAK_FILE = SOURCE_DIR / "Batch_Results_Phase 2" / SITE / "Peak_Hourly_Heating_Electricity_Demand_by_Strategy.csv"
CONFIG_FILE = SOURCE_DIR / "site_configurations_ph2.csv"

KWH_TO_KBTU = 3.413

# HP name prefixes used in Script 6 hourly columns, keyed by hybrid label
HP_PREFIX = {
    "HYB1": "HP_CS",
    "HYB2": "HP_HS",
    "HYB3": "ccASHP",
    "HYB4": "COPKing",
    "HYB5": "MildMaster",
}

# Availability column per HP (as coded in 6A and 7)
AVAIL_COL = {
    "HYB1": "HP_CS_CanMeetLoad",
    "HYB2": "HP_HS_Mode",
    "HYB3": "ccASHP_Mode",
    "HYB4": "COPKing_Mode",
    "HYB5": "MildMaster_Mode",
}

# Switchover temperatures swept by 6A
SWITCH_TEMPS = {
    "HYB1": [35, 40, 45],
    "HYB2": [30, 35, 40, 45],
    "HYB3": [20, 30, 35, 40],
    "HYB4": [20, 30, 35, 40],
    "HYB5": [20, 30, 35, 40],
}

# Script 6 strategy names for standalone HPs
STANDALONE_NAME = {
    "HYB2": "9 HSPF ASHP",
    "HYB3": "10.5 HSPF ccASHP",
    "HYB4": "COP King",
    "HYB5": "Mild Master",
}


def section(title):
    """Print a visible section header."""
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def load_hourly():
    """Load only the hourly Script 6 columns needed for the checks."""
    # Read the header first to build the column list
    header = pd.read_csv(HOURLY_FILE, nrows=0).columns
    wanted = ["Hour", "OAT_F", "SH_MBH", "SC_MBH",
              "Hourly_MOER_lbs_per_MWh", "Hourly_Gas_lbs_per_MMBtu",
              "Hourly_Elec_Price_USD_per_kWh", "Hourly_Gas_Price_USD_per_kBtu",
              "AC_Cooling_Elec_kWh"]
    for afue in (80, 90, 95):
        wanted.append(f"Furnace{afue}_Furnace_Elec_kWh")
        wanted.append(f"Furnace{afue}_Furnace_Gas_kBtu")
        wanted.append(f"Furnace{afue}_Elec_kWh")
    for hyb in HP_PREFIX:
        prefix = HP_PREFIX[hyb]
        wanted.append(f"{prefix}_Elec_Total_kWh")
        wanted.append(f"{prefix}_Cooling_Elec_kWh")
        wanted.append(AVAIL_COL[hyb])
        wanted.append(f"{prefix}_HP_Backup_Elec_kWh")
    # Keep only columns that exist
    present = []
    for col in wanted:
        if col in header:
            present.append(col)
        else:
            print("  (column not in hourly file)", col)
    df = pd.read_csv(HOURLY_FILE, usecols=present)
    df = df.sort_values("Hour").reset_index(drop=True)
    return df


def recompute_table1_fixed(df, afue, hyb, temp_f):
    """Recompute one 6A fixed-switchover row's key totals from hourly data."""
    prefix = HP_PREFIX[hyb]
    heating = df["SH_MBH"].to_numpy() > 0
    avail = df[AVAIL_COL[hyb]].fillna(0).to_numpy() == 1
    oat = df["OAT_F"].to_numpy()
    # HP is used when heating, HP can meet full load and OAT is above switchover
    use_hp = heating & avail & (oat > temp_f)
    use_furn = heating & ~use_hp
    hp_kwh = np.where(use_hp, df[f"{prefix}_Elec_Total_kWh"].to_numpy(), 0.0).sum()
    furn_kwh = np.where(use_furn, df[f"Furnace{afue}_Furnace_Elec_kWh"].to_numpy(), 0.0).sum()
    gas = np.where(use_furn, df[f"Furnace{afue}_Furnace_Gas_kBtu"].to_numpy(), 0.0).sum()
    result = {"hp_kwh": hp_kwh, "furn_kwh": furn_kwh, "gas_kbtu": gas,
              "hp_hours": int(use_hp.sum())}
    return result


def recompute_table2(df, afue, hyb, ratio):
    """Recompute one Script 7 smart-cost row's key totals from hourly data."""
    prefix = HP_PREFIX[hyb]
    heating = df["SH_MBH"].to_numpy() > 0
    avail = df[AVAIL_COL[hyb]].fillna(0).to_numpy() == 1
    hp_elec = df[f"{prefix}_Elec_Total_kWh"].to_numpy()
    furn_elec = df[f"Furnace{afue}_Furnace_Elec_kWh"].to_numpy()
    gas = df[f"Furnace{afue}_Furnace_Gas_kBtu"].to_numpy()
    # Normalized prices: Pe = ratio, Pg = 1/3.413 (as in Script 7 line 322-332)
    pe = ratio
    pg = 1.0 / KWH_TO_KBTU
    hp_cost = hp_elec * pe
    furn_cost = furn_elec * pe + gas * pg
    use_hp = heating & avail & (hp_cost < furn_cost)
    use_furn = heating & ~use_hp
    result = {
        "hp_kwh": np.where(use_hp, hp_elec, 0.0).sum(),
        "furn_kwh": np.where(use_furn, furn_elec, 0.0).sum(),
        "gas_kbtu": np.where(use_furn, gas, 0.0).sum(),
        "hp_hours": int(use_hp.sum()),
    }
    return result


def main():
    """Run all cross-checks and print results."""
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_rows", 200)

    # ---- File timestamps
    section("1. File modification times")
    files = [SOURCE_DIR / "6_HybHP_Modeling_09282026.py",
             SOURCE_DIR / "6A_Generate_Table1_Fixed_Switchover_Lookup_10062026.py",
             SOURCE_DIR / "7_Smart_Cost_Price_Escalation_Analysis_10062026.py",
             CONFIG_FILE, HOURLY_FILE, T1_SITE_FILE, T1_ALL_FILE, T2_SITE_FILE,
             T2_ALL_FILE, SWITCH_FILE]
    for path in files:
        stamp = pd.Timestamp(path.stat().st_mtime, unit="s")
        print(f"  {stamp:%Y-%m-%d %H:%M}  {path.relative_to(SOURCE_DIR)}")

    # ---- Load data
    df = load_hourly()
    t1 = pd.read_csv(T1_SITE_FILE)
    t2 = pd.read_csv(T2_SITE_FILE)
    t1_all = pd.read_csv(T1_ALL_FILE)
    t2_all = pd.read_csv(T2_ALL_FILE)
    sw = pd.read_csv(SWITCH_FILE)
    s6_elec = pd.read_csv(S6_ELEC_FILE).set_index("Strategy")
    s6_kbtu = pd.read_csv(S6_KBTU_FILE).set_index("Strategy")

    section("2. Hourly data sanity")
    print("  rows:", len(df), " heating hours (SH_MBH>0):", int((df["SH_MBH"] > 0).sum()))
    print("  NaN MOER:", int(df["Hourly_MOER_lbs_per_MWh"].isna().sum()),
          " NaN gas factor:", int(df["Hourly_Gas_lbs_per_MMBtu"].isna().sum()))
    # Electricity/gas price ratio actually used by Script 6 (energy-equivalent)
    ratio_actual = df["Hourly_Elec_Price_USD_per_kWh"] / (df["Hourly_Gas_Price_USD_per_kBtu"] * KWH_TO_KBTU)
    print("  Script 6 actual E/G ratio (Pe/(Pg*3.413)): min %.2f median %.2f max %.2f"
          % (ratio_actual.min(), ratio_actual.median(), ratio_actual.max()))
    # HP electricity outside heating hours (would leak into standalone HP rows)
    non_heat = df["SH_MBH"] <= 0
    for hyb in HP_PREFIX:
        col = f"{HP_PREFIX[hyb]}_Elec_Total_kWh"
        leak = df.loc[non_heat, col].sum()
        print(f"  {col} summed over non-heating hours: {leak:.3f} kWh")
    # Backup electricity in hours flagged available (should be zero)
    for hyb in ("HYB2", "HYB3", "HYB4", "HYB5"):
        prefix = HP_PREFIX[hyb]
        avail = df[AVAIL_COL[hyb]] == 1
        backup_in_avail = df.loc[avail, f"{prefix}_HP_Backup_Elec_kWh"].sum()
        print(f"  {hyb} backup kWh in Mode==1 hours: {backup_in_avail:.4f}")

    section("3. Table 1 (6A) rows for this site")
    show_cols = ["Control_Type", "Furnace_AFUE_pct", "Hybrid_Type", "HP_Type", "Switchover_Temperature_F",
                 "Annual_HP_Heating_Electricity_kWh", "Annual_Furnace_Electricity_kWh",
                 "Annual_Cooling_Electricity_kWh", "Annual_Gas_kBtu", "Annual_Total_Energy_kBtu",
                 "Annual_Total_Emissions_lbs_CO2", "HP_Heating_Hours", "HP_Available_Full_Load_Heating_Hours",
                 "Seasonal_Heating_Site_Efficiency", "Peak_Hourly_Heating_Electricity_Demand_kW",
                 "Total_Installed_Cost_USD"]
    print("  row count:", len(t1))
    print(t1[show_cols].round(1).to_string(index=False))

    section("4. Table 1 vs independent recompute from hourly (fixed switchover)")
    max_diff = 0.0
    for idx in t1.index:
        row = t1.loc[idx]
        if row["Control_Type"] != "Fixed Switchover":
            continue
        rec = recompute_table1_fixed(df, int(row["Furnace_AFUE_pct"]), row["Hybrid_Type"],
                                     float(row["Switchover_Temperature_F"]))
        diff_hp = abs(rec["hp_kwh"] - row["Annual_HP_Heating_Electricity_kWh"])
        diff_gas = abs(rec["gas_kbtu"] - row["Annual_Gas_kBtu"])
        diff_furn = abs(rec["furn_kwh"] - row["Annual_Furnace_Electricity_kWh"])
        diff_hours = abs(rec["hp_hours"] - row["HP_Heating_Hours"])
        biggest = max(diff_hp, diff_gas, diff_furn, diff_hours)
        if biggest > max_diff:
            max_diff = biggest
    print("  max abs difference over all fixed-switchover rows:", max_diff)

    section("5. Table 1 (AFUE-95) vs Script 6 summary CSVs (BASELINE_AFUE=95)")
    rows_out = []
    t1_95 = t1[(t1["Furnace_AFUE_pct"] == 95) | (t1["Furnace_AFUE_pct"].isna())]
    for idx in t1_95.index:
        row = t1_95.loc[idx]
        if row["Control_Type"] == "Fixed Switchover":
            name = f"{row['Hybrid_Type']} Switchover-{int(row['Switchover_Temperature_F'])}°F"
        elif row["Hybrid_Type"] == "" or pd.isna(row["Hybrid_Type"]):
            if pd.notna(row["Furnace_AFUE_pct"]):
                name = f"AFUE-{int(row['Furnace_AFUE_pct'])}%"
            else:
                name = None
                for hyb in STANDALONE_NAME:
                    if HP_PREFIX[hyb] in ("HP_HS",) and row["HP_Type"] == "HS HP":
                        name = STANDALONE_NAME[hyb]
                    if hyb == "HYB3" and row["HP_Type"] == "ccASHP":
                        name = STANDALONE_NAME[hyb]
                    if hyb == "HYB4" and row["HP_Type"] == "COP King":
                        name = STANDALONE_NAME[hyb]
                    if hyb == "HYB5" and row["HP_Type"] == "Mild Master":
                        name = STANDALONE_NAME[hyb]
        else:
            name = None
        if name is None or name not in s6_elec.index:
            continue
        s6 = s6_elec.loc[name]
        s6_heat_kwh = s6["Annual_HP_Heating_kWh"] + s6["Annual_Backup_Heater_kWh"] + s6["Annual_Defrost_kWh"]
        s6_gas = s6_kbtu.loc[name, "Annual_Gas_kBtu"]
        rows_out.append({
            "Strategy": name,
            "T1_HP_heat_kWh": row["Annual_HP_Heating_Electricity_kWh"],
            "S6_HP_heat_kWh": s6_heat_kwh,
            "T1_furn_kWh": row["Annual_Furnace_Electricity_kWh"],
            "S6_furn_kWh": s6["Annual_Furnace_kWh"],
            "T1_cool_kWh": row["Annual_Cooling_Electricity_kWh"],
            "S6_cool_kWh": s6["Annual_Total_Electricity_kWh"] - s6_heat_kwh - s6["Annual_Furnace_kWh"],
            "T1_gas": row["Annual_Gas_kBtu"],
            "S6_gas": s6_gas,
            "T1_totElec": row["Annual_Total_Electricity_kWh"],
            "S6_totElec": s6["Annual_Total_Electricity_kWh"],
        })
    cmp = pd.DataFrame(rows_out)
    print(cmp.round(2).to_string(index=False))

    section("6. Fixed-switchover monotonicity (gas should rise, HP kWh fall, as switchover temp rises)")
    fixed = t1[t1["Control_Type"] == "Fixed Switchover"]
    for (afue, hyb), grp in fixed.groupby(["Furnace_AFUE_pct", "Hybrid_Type"]):
        grp = grp.sort_values("Switchover_Temperature_F")
        gas_ok = bool(np.all(np.diff(grp["Annual_Gas_kBtu"].to_numpy()) >= -1e-6))
        hp_ok = bool(np.all(np.diff(grp["Annual_HP_Heating_Electricity_kWh"].to_numpy()) <= 1e-6))
        print(f"  AFUE {int(afue)} {hyb}: gas non-decreasing={gas_ok}, HP kWh non-increasing={hp_ok}")

    section("7. Table 2 (Script 7) rows for this site, AFUE-95 only")
    show2 = ["Hybrid_Type", "Electricity_to_Gas_Price_Ratio", "Annual_HP_Heating_Electricity_kWh",
             "Annual_Furnace_Electricity_kWh", "Annual_Gas_kBtu", "Annual_Total_Emissions_lbs_CO2",
             "HP_Heating_Hours", "Furnace_Heating_Hours", "HP_Available_Full_Load_Heating_Hours",
             "Seasonal_Heating_Site_Efficiency", "Peak_Hourly_Heating_Electricity_Demand_kW"]
    print("  row count (all AFUE):", len(t2), " ratios:", sorted(t2["Electricity_to_Gas_Price_Ratio"].unique()))
    sel = t2[(t2["Furnace_AFUE_pct"] == 95) & (t2["Electricity_to_Gas_Price_Ratio"].isin([1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0, 10.0]))]
    print(sel[show2].round(1).to_string(index=False))

    section("8. Table 2 vs independent recompute")
    max_diff2 = 0.0
    for idx in t2.index:
        row = t2.loc[idx]
        rec = recompute_table2(df, int(row["Furnace_AFUE_pct"]), row["Hybrid_Type"],
                               float(row["Electricity_to_Gas_Price_Ratio"]))
        d1 = abs(rec["hp_kwh"] - row["Annual_HP_Heating_Electricity_kWh"])
        d2 = abs(rec["gas_kbtu"] - row["Annual_Gas_kBtu"])
        d3 = abs(rec["hp_hours"] - row["HP_Heating_Hours"])
        biggest = max(d1, d2, d3)
        if biggest > max_diff2:
            max_diff2 = biggest
    print("  max abs difference over all Table 2 rows:", max_diff2)

    section("9. Smart cost at high ratio vs furnace-only (Table 1 single-unit) and Script 6 'Smart Control-Cost'")
    for afue in (80, 90, 95):
        furn_row = t1[(t1["Control_Type"] == "Single Unit") & (t1["Furnace_AFUE_pct"] == afue)].iloc[0]
        for hyb in HP_PREFIX:
            hi = t2[(t2["Furnace_AFUE_pct"] == afue) & (t2["Hybrid_Type"] == hyb)]
            hi = hi.sort_values("Electricity_to_Gas_Price_Ratio").iloc[-1]
            print(f"  AFUE {afue} {hyb} @R={hi['Electricity_to_Gas_Price_Ratio']}: HP hrs={hi['HP_Heating_Hours']}, "
                  f"gas={hi['Annual_Gas_kBtu']:.1f} vs furnace-only gas={furn_row['Annual_Gas_kBtu']:.1f}; "
                  f"furn kWh {hi['Annual_Furnace_Electricity_kWh']:.1f} vs {furn_row['Annual_Furnace_Electricity_kWh']:.1f}")

    section("10. Breakeven price ratio per hour = gas_cost_equiv / (HP kWh - furnace kWh)")
    heating = df["SH_MBH"] > 0
    for hyb in HP_PREFIX:
        prefix = HP_PREFIX[hyb]
        avail = heating & (df[AVAIL_COL[hyb]] == 1)
        hp_elec = df.loc[avail, f"{prefix}_Elec_Total_kWh"]
        furn_elec = df.loc[avail, "Furnace95_Furnace_Elec_kWh"]
        gas = df.loc[avail, "Furnace95_Furnace_Gas_kBtu"]
        # HP cheaper when R*hp < R*furn + gas/3.413  ->  R < (gas/3.413)/(hp - furn)
        denom = hp_elec - furn_elec
        breakeven = (gas / KWH_TO_KBTU) / denom
        # Effective COP of HP = delivered kBtu / (kWh*3.413)
        cop = df.loc[avail, "SH_MBH"] / (hp_elec * KWH_TO_KBTU)
        print(f"  {hyb}: avail hrs={int(avail.sum())}, COP p5/p50/p95="
              f"{cop.quantile(0.05):.2f}/{cop.median():.2f}/{cop.quantile(0.95):.2f}, "
              f"breakeven R min/p50/max={breakeven.min():.2f}/{breakeven.median():.2f}/{breakeven.max():.2f}, "
              f"hours with denom<=0: {int((denom <= 0).sum())}")
        sw_row = sw[(sw["Site_Name"] == SITE) & (sw["Furnace_AFUE_pct"] == 95) & (sw["Hybrid_Type"] == hyb)]
        if len(sw_row) == 1:
            print(f"        switchover summary: Last_Ratio_Max_HP_Hours={sw_row['Last_Ratio_Max_HP_Hours'].iloc[0]}, "
                  f"First_Ratio_Furnace_Only={sw_row['First_Ratio_Furnace_Only'].iloc[0]}, "
                  f"nonincreasing={sw_row['HP_Hours_Nonincreasing_with_EG_Ratio'].iloc[0]}")

    section("11. Combined All_Sites files vs per-site files")
    t1_all_site = t1_all[t1_all["Site_Name"] == SITE].reset_index(drop=True)
    t2_all_site = t2_all[t2_all["Site_Name"] == SITE].reset_index(drop=True)
    print("  Table1 combined rows:", len(t1_all), " sites:", t1_all["Site_Name"].nunique(),
          " this-site rows:", len(t1_all_site))
    print("  Table2 combined rows:", len(t2_all), " sites:", t2_all["Site_Name"].nunique(),
          " this-site rows:", len(t2_all_site))
    num_cols = t1.select_dtypes("number").columns
    if len(t1_all_site) == len(t1):
        rel = ((t1_all_site[num_cols] - t1[num_cols]).abs() / (t1[num_cols].abs() + 1e-9)).max().max()
        print("  Table1 combined vs per-site max relative diff:", rel)
    num_cols2 = t2.select_dtypes("number").columns
    if len(t2_all_site) == len(t2):
        rel2 = ((t2_all_site[num_cols2] - t2[num_cols2]).abs() / (t2[num_cols2].abs() + 1e-9)).max().max()
        print("  Table2 combined vs per-site max relative diff:", rel2)
    # Compare columns
    print("  Table1 combined columns == per-site:", list(t1_all.columns) == list(t1.columns))
    # Site lists in tables vs active config
    cfg = pd.read_csv(CONFIG_FILE)
    active_sites = set(cfg.loc[cfg["active"] == 1, "site_name"])
    print("  active sites in config:", len(active_sites))
    print("  sites in T1 combined not active:", sorted(set(t1_all["Site_Name"]) - active_sites)[:10])
    print("  active sites missing from T1 combined:", sorted(active_sites - set(t1_all["Site_Name"]))[:10])
    print("  active sites missing from T2 combined:", sorted(active_sites - set(t2_all["Site_Name"]))[:10])

    section("12. Switchover summary for this site (all AFUE)")
    print(sw[sw["Site_Name"] == SITE][["Furnace_AFUE_pct", "Hybrid_Type", "Last_Ratio_Max_HP_Hours",
                                        "First_Ratio_Furnace_Only", "HP_Available_Full_Load_Heating_Hours",
                                        "HP_Heating_Hours_at_Min_Ratio", "HP_Hours_Nonincreasing_with_EG_Ratio"]].to_string(index=False))
    print("  all-sites: cases not reaching furnace-only on grid:",
          int((~sw["Reached_Furnace_Only_on_Grid"]).sum()), "of", len(sw))
    print("  all-sites: cases with NaN Last_Ratio_Max_HP_Hours:", int(sw["Last_Ratio_Max_HP_Hours"].isna().sum()))
    print("  all-sites: non-monotonic cases:", int((~sw["HP_Hours_Nonincreasing_with_EG_Ratio"]).sum()))


if __name__ == "__main__":
    main()
