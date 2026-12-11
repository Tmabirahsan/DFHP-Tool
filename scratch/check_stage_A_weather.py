# Read-only checks of Chicago weather outputs from scripts 1 and 2 (Project 23433).
# This script only READS files from the SharePoint folder; it writes nothing there.

from pathlib import Path

import pandas as pd
import psychrolib

# Root of the handed-over project (read-only)
R = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
RAW_FILE = R / "Weather" / "Chicago_725300-94846-2022"
CLEANED_FILE = R / "Weather_Cleaned" / "Chicago_725300-94846-2022_cleaned.csv"
COMBINED_FILE = R / "Weather_Cleaned" / "all_locations_drybulb_dewpoint.csv"
RHWB_FILE = R / "Weather_Cleaned" / "all_locations_DB_DP_RH_WB.csv"


def read_raw_isd_lite(path):
    """Read a raw ISD-Lite file (12 whitespace-separated integer columns)."""
    names = ["year", "month", "day", "hour", "t10", "td10", "slp10",
             "wdir", "ws10", "sky", "p1", "p6"]
    df = pd.read_csv(path, sep=r"\s+", header=None, names=names)
    return df


def section(title):
    """Print a section header such as '== Raw file =='."""
    print("")
    print("== " + title + " ==")


# Step 1: raw file basics
section("Raw ISD-Lite Chicago")
raw = read_raw_isd_lite(RAW_FILE)
print("rows:", len(raw))
missing_t = (raw["t10"] == -9999).sum()
missing_td = (raw["td10"] == -9999).sum()
print("-9999 in temp:", missing_t, " in dewpoint:", missing_td)
print("raw temp C min/max:", raw["t10"].min() / 10.0, raw["t10"].max() / 10.0)

# Step 2: cleaned per-location file
section("Cleaned Chicago CSV")
cleaned = pd.read_csv(CLEANED_FILE)
print("rows:", len(cleaned))
print("columns:", list(cleaned.columns))
print("first datetime:", cleaned["datetime"].iloc[0], " last:", cleaned["datetime"].iloc[-1])
print("NaN total:", int(cleaned.isna().sum().sum()))
print("inserted rows:", int(cleaned["row_was_inserted"].sum()))
# Compare temperatures to raw row-by-row (raw has 8760 rows, no gaps for Chicago)
diff_t = (cleaned["air_temp_c_x10"].values != raw["t10"].values).sum()
diff_td = (cleaned["dew_point_c_x10"].values != raw["td10"].values).sum()
print("rows where cleaned temp != raw temp:", diff_t, " dewpoint:", diff_td)
# Any leftover -9999 codes in any column?
leftover = 0
for col in cleaned.columns:
    if cleaned[col].dtype != object:
        leftover = leftover + int((cleaned[col] == -9999).sum())
print("leftover -9999 codes:", leftover)
# Values like -1 (ISD trace code) in precip
trace_p1 = int((cleaned["precip_1hr_mm_x10"] == -1).sum())
trace_p6 = int((cleaned["precip_6hr_mm_x10"] == -1).sum())
print("precip trace (-1) codes 1hr/6hr:", trace_p1, trace_p6)

# Step 3: combined dry-bulb/dew-point file
section("all_locations_drybulb_dewpoint.csv")
comb = pd.read_csv(COMBINED_FILE)
print("shape:", comb.shape)
print("first/last datetime:", comb["datetime"].iloc[0], comb["datetime"].iloc[-1])
print("Chicago NaNs:", int(comb["Chicago_drybulb_c"].isna().sum()), int(comb["Chicago_dewpoint_c"].isna().sum()))
same_db = (abs(comb["Chicago_drybulb_c"].values - cleaned["air_temp_c_x10"].values / 10.0) > 1e-9).sum()
print("rows where combined Chicago DB != cleaned/10:", same_db)
# NaN count per column for all locations (shows blank columns)
na_per_col = comb.isna().sum()
for col in comb.columns:
    if na_per_col[col] > 0:
        print("  NaN in", col, ":", int(na_per_col[col]))

# Step 4: RH / wet-bulb output
section("all_locations_DB_DP_RH_WB.csv - Chicago")
rhwb = pd.read_csv(RHWB_FILE)
print("shape:", rhwb.shape)
chicago_cols = []
for col in rhwb.columns:
    if col.startswith("Chicago_"):
        chicago_cols.append(col)
for col in chicago_cols:
    series = rhwb[col]
    print(f"  {col:22s} min={series.min():9.3f} max={series.max():9.3f} mean={series.mean():8.3f} NaN={int(series.isna().sum())}")
# Count hours below key Fahrenheit thresholds
db_f = rhwb["Chicago_drybulb_f"]
print("hours DB < 0F:", int((db_f < 0).sum()), " < 17F:", int((db_f < 17).sum()), " < 47F:", int((db_f < 47).sum()))
print("annual HDD65 (F-day, from hourly):", round(((65 - db_f).clip(lower=0)).sum() / 24.0, 0))
# Check F = C*9/5+32 for DB
f_err = (rhwb["Chicago_drybulb_f"] - (rhwb["Chicago_drybulb_c"] * 9 / 5 + 32)).abs().max()
print("max |DB_F - (DB_C*9/5+32)|:", f_err)
# Wet-bulb must lie between dew point and dry bulb
wb_low = (rhwb["Chicago_wetbulb_c"] < rhwb["Chicago_dewpoint_c"] - 1e-6).sum()
wb_high = (rhwb["Chicago_wetbulb_c"] > rhwb["Chicago_drybulb_c"] + 1e-6).sum()
print("hours WB<DP:", int(wb_low), " hours WB>DB:", int(wb_high))

# Step 5: hand-recompute RH and WB for a few hours
section("Recompute RH/WB for sample hours")
psychrolib.SetUnitSystem(psychrolib.SI)
sample_rows = [0, 500, 2000, 4500, 8759]
pressure_std = 101325.0
# Chicago O'Hare elevation is about 205 m; station pressure from altitude
pressure_ohare = psychrolib.GetStandardAtmPressure(205.0)
print("std atm pressure at 205 m (Pa):", round(pressure_ohare, 0))
for i in sample_rows:
    row = rhwb.iloc[i]
    tdb = row["Chicago_drybulb_c"]
    tdp = row["Chicago_dewpoint_c"]
    rh_mine = psychrolib.GetRelHumFromTDewPoint(tdb, tdp) * 100
    wb_mine = psychrolib.GetTWetBulbFromTDewPoint(tdb, tdp, pressure_std)
    wb_alt = psychrolib.GetTWetBulbFromTDewPoint(tdb, tdp, pressure_ohare)
    print(f"  {row['datetime']}  DB={tdb:6.1f}C DP={tdp:6.1f}C | RH file={row['Chicago_RH_percent']:6.2f} mine={rh_mine:6.2f} | "
          f"WB file={row['Chicago_wetbulb_c']:7.3f} mine={wb_mine:7.3f} at205m={wb_alt:7.3f}")

# Step 6: timezone evidence - mean dry bulb by hour-of-day as labelled in the file
section("Mean Chicago DB (C) by file hour-of-day (ISD-Lite hours are UTC)")
rhwb["datetime"] = pd.to_datetime(rhwb["datetime"])
rhwb["hod"] = rhwb["datetime"].dt.hour
by_hour = rhwb.groupby("hod")["Chicago_drybulb_c"].mean()
for hod in range(24):
    print(f"  hour {hod:2d}: {by_hour[hod]:6.2f}")
coldest_hour = int(by_hour.idxmin())
warmest_hour = int(by_hour.idxmax())
print("coldest file hour:", coldest_hour, " warmest file hour:", warmest_hour,
      " (local CST would be", (coldest_hour - 6) % 24, "and", (warmest_hour - 6) % 24, ")")

# Step 7: first/last 3 rows in local time view
section("Year boundary in UTC vs CST")
print("File row 0 is 2022-01-01 00:00 UTC = 2021-12-31 18:00 CST")
print("File row 8759 is 2022-12-31 23:00 UTC = 2022-12-31 17:00 CST")
