"""Look at hours where a heat pump flagged as able to meet full load has effective COP below 1 (read-only)."""
from pathlib import Path
import pandas as pd

# Source hourly file (read-only)
SITE = "Chicago_IL_2022_1980_1800sqft"
HOURLY = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433\Batch_Results_Phase 2") / SITE / f"{SITE}_Hourly_Results.csv"
KWH_TO_KBTU = 3.413

# Read needed columns
cols = ["Hour", "OAT_F", "SH_MBH", "Furnace95_Furnace_Gas_kBtu", "Furnace95_Furnace_Elec_kWh"]
for name in ("ccASHP", "COPKing", "MildMaster"):
    cols.append(f"{name}_Mode")
    cols.append(f"{name}_Elec_Total_kWh")
    cols.append(f"{name}_Elec_Defrost_kWh")
df = pd.read_csv(HOURLY, usecols=cols)

# Effective furnace efficiency (delivered / gas input) over heating hours
heating = df["SH_MBH"] > 0
delivered = df.loc[heating, "SH_MBH"].sum()
gas = df.loc[heating, "Furnace95_Furnace_Gas_kBtu"].sum()
print("Annual SH delivered kBtu:", round(delivered, 1), " AFUE95 gas kBtu:", round(gas, 1),
      " delivered/gas:", round(delivered / gas, 3))

# Low-COP hours per HP
for name in ("ccASHP", "COPKing", "MildMaster"):
    avail = heating & (df[f"{name}_Mode"] == 1)
    cop = df["SH_MBH"] / (df[f"{name}_Elec_Total_kWh"] * KWH_TO_KBTU)
    low = avail & (cop < 1.0)
    sub = df.loc[low]
    print(f"{name}: available hrs={int(avail.sum())}, COP<1 hrs={int(low.sum())}")
    if len(sub) > 0:
        print("   SH_MBH min/median/max:", round(sub['SH_MBH'].min(), 2), round(sub['SH_MBH'].median(), 2), round(sub['SH_MBH'].max(), 2))
        print("   OAT_F  min/median/max:", round(sub['OAT_F'].min(), 1), round(sub['OAT_F'].median(), 1), round(sub['OAT_F'].max(), 1))
        defrost_share = sub[f"{name}_Elec_Defrost_kWh"].sum() / sub[f"{name}_Elec_Total_kWh"].sum()
        print("   defrost share of HP kWh in those hours:", round(defrost_share, 3))
