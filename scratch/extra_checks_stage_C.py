"""Extra coordinator checks: low-COP hours, HP coverage at design, and cooling load at mild OAT."""
import pandas as pd

# Read only the needed columns from the original hourly results (read only)
HOURLY_FILE = (r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents"
               r"\General\Application Development\Phase 2\23433\Batch_Results_Phase 2\Chicago_IL_2022_1980_1800sqft"
               r"\Chicago_IL_2022_1980_1800sqft_Hourly_Results.csv")
columns = ["OAT_F", "SH_MBH", "SC_MBH", "ccASHP_COP", "ccASHP_PLR", "COPKing_Heating_COP", "COPKing_Heating_PLR",
           "MildMaster_Heating_COP", "AC_Cooling_Elec_kWh", "AC_Cooling_PLR", "AC_Cooling_EER_Adj", "AC_Cooling_EER_SS"]
df = pd.read_csv(HOURLY_FILE, usecols=columns)

# Describe the hours where each HP has COP below 1
for name, cop_col in [("ccASHP", "ccASHP_COP"), ("COPKing", "COPKing_Heating_COP"), ("MildMaster", "MildMaster_Heating_COP")]:
    low = df[(df["SH_MBH"] > 0) & (df[cop_col] < 1)]
    print(f"{name}: {len(low)} hrs COP<1, OAT {low['OAT_F'].min():.1f}-{low['OAT_F'].max():.1f} F, "
          f"SH {low['SH_MBH'].min():.3f}-{low['SH_MBH'].max():.3f} MBH, min COP {low[cop_col].min():.3f}")
low_cc = df[(df["SH_MBH"] > 0) & (df["ccASHP_COP"] < 1)]
print("ccASHP PLR range in COP<1 hours:", round(low_cc["ccASHP_PLR"].min(), 4), round(low_cc["ccASHP_PLR"].max(), 4))
low_ck = df[(df["SH_MBH"] > 0) & (df["COPKing_Heating_COP"] < 1)]
print("COPKing Load/CapMin range in COP<1 hours:", round(low_ck["COPKing_Heating_PLR"].min(), 4), round(low_ck["COPKing_Heating_PLR"].max(), 4))

# HP capacity at the -0.5 F design temperature (sizing log), compared with the 35.94 MBH design load
t = -0.5
hs_cap = (0.00327 * t ** 2 + 0.596 * t + 24.3) * 60 / 60
hs_defrost = (0.0019 * t ** 2 - 0.23 * t + 7.18) * 60 / 48
cc_cap = (0.34 * t + 28) * 60 / 48
print(f"At {t} F: HP_HS cap {hs_cap:.2f}, defrost loss {hs_defrost:.2f}, adjusted {hs_cap - hs_defrost:.2f} MBH "
      f"({(hs_cap - hs_defrost) / 35.94:.2f} of design); ccASHP cap {cc_cap:.2f} MBH ({cc_cap / 35.94:.2f} of design)")

# Cooling load and AC energy by OAT band
cooling = df[df["SC_MBH"] > 0]
total_sc = cooling["SC_MBH"].sum()
total_ac = cooling["AC_Cooling_Elec_kWh"].sum()
for low_t, high_t in [(60, 65), (65, 70), (70, 75), (75, 200)]:
    band = cooling[(cooling["OAT_F"] >= low_t) & (cooling["OAT_F"] < high_t)]
    print(f"OAT {low_t}-{high_t}: {len(band)} hrs, SC {band['SC_MBH'].sum():.0f} kBtu ({band['SC_MBH'].sum() / total_sc:.1%}), "
          f"AC {band['AC_Cooling_Elec_kWh'].sum():.0f} kWh ({band['AC_Cooling_Elec_kWh'].sum() / total_ac:.1%}), "
          f"mean PLR {band['AC_Cooling_PLR'].mean():.3f}, mean EER_adj {band['AC_Cooling_EER_Adj'].mean():.2f}")
print(f"Total SC {total_sc:.0f} kBtu, AC {total_ac:.0f} kWh, seasonal EER {total_sc / total_ac:.2f}")
