# Stage D: Script 6A (Table 1, fixed switchover) and Script 7 (Table 2, Smart Cost)

Case followed: `Chicago_IL_2022_1980_1800sqft` (Chicago IL, 2022 weather, 1980 vintage, 1800 sqft). Script 6 ran with `BASELINE_AFUE = 95` (`6_HybHP_Modeling_09282026.py:193`).

Source folder (read-only, nothing was written there):
`R = ...\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433`

Scratch code and output, all read-only against R:
- `scratch\check_stage_D_6A_7.py` re-implements both scripts from the hourly file and cross-checks them. Its output is in `scratch\stage_D_out.txt`.
- `scratch\check_stage_D_lowcop.py` looks at low-COP hours and the effective furnace efficiency.
- `scratch\peek_crosswalk_stage_D.py` dumps the Data Schema workbook. Its output is in `scratch\crosswalk_stage_D.txt`.

Note: `R\.venv\Scripts\python.exe` does not work on this machine. It points to `C:\Users\MKong\AppData\Local\Python\pythoncore-3.14-64\python.exe`, so I used system Python (pandas 3.0.3).

---

## 1. What the two scripts do, in plain words

### 1.1 Data flow

```
site_configurations_ph2.csv  (sizes + installed costs, active flag)
            |
Script 6 -> Batch_Results_Phase 2/<site>/<site>_Hourly_Results.csv   (8760 rows, all equipment simulated every hour)
            |                                   |
     Script 6A (post-processor)          Script 7 (post-processor)
            |                                   |
Script6_Table1_Fixed_Switchover/         Script7_Smart_Cost_Analysis/
  <site>/Table1_Fixed_Switchover_Lookup.csv   <site>/Table2_Smart_Cost_Price_Ratio_Lookup.csv
  Table1_Fixed_Switchover_Lookup_All_Sites.csv <site>/Smart_Cost_EG_Response_Plots/*.png (15 per site)
                                              Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv
                                              Table2_All_Cases_EG_Switchover_Analysis.csv
                                              Smart_Cost_Switchover_Summary_Plots/*.png (2)
            \___________________________________/
                              |
   10_Final_validation.py (web-tool emulator: escalates prices by year, recomputes the E/G ratio,
                           interpolates Table 2, applies grid decarbonization)
```

### 1.2 Inputs, exactly as coded

| Item | Script 6A | Script 7 |
|---|---|---|
| Site list | `Path("site_configurations_ph2.csv")` (6A:24). Keeps rows with `active` truthy (6A:262-263) and collapses legacy `_HYB80/90/95` names (6A:165-175, 268-342). | Same file (7:27). Same logic (7:339-423). |
| Hourly results | `Path("Batch_Results_Phase 2")/<site>/<site>_Hourly_Results.csv`. Falls back to legacy paths and `_HYB80/90/95` names (6A:27, 349-402). | `Batch_Results_Phase 2/<site>/<site>_Hourly_Results.csv` only (7:28, 426-452). |
| Columns read | `Hour, OAT_F, SH_MBH, SC_MBH, AC_Cooling_*, Hourly_MOER_lbs_per_MWh, Hourly_Gas_lbs_per_MMBtu`, `Furnace{80,90,95}_Furnace_Elec_kWh/_Gas_kBtu`, and per HP `*_Elec_Total_kWh`, `*_Cooling_Elec_kWh`, `*_Cooling_TotalCoolingProvided_MBH`, the availability flag and the backup column (6A:405-429) | Same set without the AC and backup columns (7:460-477) |
| Paths | All relative to the current working directory, so running either script in place writes into R. | Same |

- **Does 6A re-run the engine?** No. It imports only numpy and pandas (6A:9-17) and reads the Script 6 hourly CSV. It rebuilds all 3 AFUE choices from the equipment-level hourly columns, even though Script 6 itself only paired the hybrids with AFUE-95 (docstring 6A:591-599).
- **Does 7 import from Script 6?** No. There is no `import` of script 6 (7:8-20). It also only reads the hourly CSV. Constants and helper functions are copy-pasted between 6A and 7 (6A:497-585 is the same as 7:528-616).

### 1.3 Equipment and the switchover / ratio grids

| Hybrid | HP | Availability test ("HP can meet the full hourly load") | 6A switchover temperatures, °F |
|---|---|---|---|
| HYB1 | CS HP (cooling-sized, no backup) | `HP_CS_CanMeetLoad == 1` | 35, 40, 45 (6A:76) |
| HYB2 | HS HP (heating-sized) | `HP_HS_Mode == 1` | 30, 35, 40, 45 (6A:87) |
| HYB3 | ccASHP | `ccASHP_Mode == 1` | 20, 30, 35, 40 (6A:98) |
| HYB4 | COP King | `COPKing_Mode == 1` | 20, 30, 35, 40 (6A:109) |
| HYB5 | Mild Master | `MildMaster_Mode == 1` | 20, 30, 35, 40 (6A:120) |

These temperatures match Script 6 exactly (`6_HybHP_Modeling_09282026.py:2112-2137`).

Furnace options are AFUE 80, 90 and 95 (6A:34, 7:36).

**Script 7 E/G ratio grid** (7:42-48, 248-319) has 24 points:
- 1.5
- 2.0 to 5.0 in steps of 0.25
- 5.5 to 10.0 in steps of 0.5

### 1.4 Script 6A dispatch (Table 1)

- **Furnace + AC, "Single Unit"** (6A:653-734): 3 rows, one per AFUE. Furnace gas and electricity come from the hourly columns and cooling from the AC. Installed cost = furnace + AC.
- **HP only, "Single Unit"** (6A:739-829): 4 rows (HYB2-5; the CS HP is excluded at 6A:126-128). These use the full `*_Elec_Total_kWh`, which already includes backup resistance and defrost. Installed cost = HP only.
- **Fixed Switchover** (6A:834-1025): rows for 3 AFUE × 19 (HP, temperature) pairs. In each heating hour:
  `use_hp = heating_needed & hp_available & (OAT_F > T_switch)` and `use_furnace = heating_needed & ~use_hp` (6A:891-897).
  - The HP therefore never runs on electric backup in a hybrid.
  - Cooling always comes from the paired HP, and AC cost is 0 (6A:918-923, 966).
- **Total for this site**: 3 + 4 + 57 = **64 rows** (6A:1051-1061).

### 1.5 Script 7 Smart Cost dispatch rule (Table 2)

Prices are normalised from the ratio R (7:322-332): `Pe = R` and `Pg = 1/3.413`. So R is the **energy-equivalent price ratio**, `R = Pe[$/kWh] / (Pg[$/kBtu] × 3.413)`. This is the same definition as the crosswalk (L1-08) and `10_Final_validation.py:47-48`.

For each heating hour (7:692-710):

```
hp_cost      = HP_Elec_Total_kWh × Pe
furnace_cost = Furnace_Elec_kWh × Pe + Furnace_Gas_kBtu × Pg
use_hp = heating_needed & hp_available & (hp_cost < furnace_cost)     # ties go to the furnace
```

How this compares with the textbook rule:
- It is the textbook "elec price / COP vs gas price / AFUE" rule, but built from the actual modeled hourly energies rather than nominal COP and AFUE.
- It includes defrost electricity on the HP side and furnace blower electricity on the gas side.
- So the HP wins when, roughly, `COP > R × η_furnace × (1 − fan share)`.

Other points:
- Cooling is not part of the decision and always comes from the paired HP (7:692-694, 728-732).
- **Total for this site**: 3 AFUE × 5 HP × 24 ratios = **360 rows** (7:833-837).

### 1.6 "Escalation" handling

**Script 7 does not escalate anything**, despite its file name. The only time-related field is the label `Analysis_Period_Years = 15` (7:76; 6A:40).

Escalation happens downstream, in `10_Final_validation.py:183-188`. For each year it:
1. escalates electricity and gas prices (for example +3 %/yr and +1 %/yr),
2. recomputes R,
3. linearly interpolates Table 2 at that R (`interp`, 10_Final:94-104). If R falls outside [1.5, 10] it raises an error.

### 1.7 Output schema (both tables share 33 of 34 columns)

**Identification columns**
- `Site_Name, Location, Vintage_Year, Floor_Area_sqft`
- `Furnace_Type, Furnace_AFUE_pct, Furnace_Size_MBH`
- `Hybrid_Type, HP_Type, HP_Size_MBH`
- `Control_Type` ("Single Unit" / "Fixed Switchover" in T1, "Smart Cost" in T2)
- Then **T1:** `Switchover_Temperature_F`, or **T2:** `Electricity_to_Gas_Price_Ratio`

**Cost columns:** `Analysis_Period_Years, Furnace_Installed_Cost_USD, AC_Installed_Cost_USD, HP_Installed_Cost_USD, Total_Installed_Cost_USD`

**Energy columns:** `Annual_HP_Heating_Electricity_kWh` (includes defrost and any backup), `Annual_Furnace_Electricity_kWh, Annual_Cooling_Electricity_kWh, Annual_Total_Electricity_kWh, Annual_Gas_kBtu, Annual_Total_Energy_kBtu` (site energy = kWh × 3.413 + gas)

**Emissions columns:** `Annual_Electric_/Gas_/Total_Emissions_lbs_CO2`
- Electric = kWh × MOER lb/MWh / 1000.
- Gas = kBtu × lb/MMBtu / 1000. Both units are correct.

**Operating-hour columns:** `HP_Heating_Hours, Furnace_Heating_Hours, HP_Available_Full_Load_Heating_Hours`

**Seasonal-metric columns** (6A:517-585; 7:548-616):
- `Seasonal_Heating_Site_Efficiency` = ΣSH_MBH / (gas + 3.413 × heating kWh)
- `Seasonal_Cooling_COP`
- `Peak_Hourly_Total_Electricity_Demand_kW`, `Peak_Hourly_Heating_Electricity_Demand_kW`: backup resistance is staged in 5 kW steps up to 20 kW, as in Script 6
- `Peak_Hourly_Total_Gas_Demand_kBtuh`

**Extra Script 7 output** `Table2_All_Cases_EG_Switchover_Analysis.csv` (7:917-1073), one row per site × AFUE × HP:
- `Last_Ratio_Max_HP_Hours`: the highest grid R at which the HP serves every hour it is able to.
- `First_Ratio_Furnace_Only`: the lowest grid R with zero HP hours.
- A monotonicity QA flag.

---

## 2. Chicago 1980 1800 sqft trace

Site configuration row:
- Furnace 55 MBH, HP_CS 36, HP_HS 60, ccASHP 60, COP King 60, Mild Master 60.
- Installed costs: Furnace80 $3,252.50, Furnace95 $3,901.25, AC $6,011.28, HP_CS $6,508.63, and so on.

There are 8,760 hourly rows, 5,181 of them heating hours. There are no NaN emission factors. Script 6's own prices are flat, at R = **5.95** in every hour.

### 2.1 File timestamps (local time)

| File | Modified |
|---|---|
| `6_HybHP_Modeling_09282026.py` | 2026-09-28 14:24 |
| `site_configurations_ph2.csv`, `<site>_Hourly_Results.csv` | 2026-09-29 11:34 |
| `6A_..._10062026.py` / `Table1_..._Lookup.csv` (site) | 2026-10-06 13:31 / 13:31 |
| `7_..._10062026.py` / `Table2_..._Lookup.csv` (site) | 2026-10-06 14:00 / 14:00 |
| `Table2_*_All_Sites.csv`, `Table2_All_Cases_EG_Switchover_Analysis.csv` | 2026-10-06 14:08 |
| `Table1_Fixed_Switchover_Lookup_All_Sites.csv` | **2026-10-23 12:38** (see finding D-7) |

Every output is newer than its input. Each per-site table carries the same minute as its script, so the script was saved and then run (or run and then saved) within that minute. My independent re-implementation reproduces both tables to about 1e-11, which confirms the outputs match the current code.

### 2.2 Table 1 rows: single-unit and AFUE-95 fixed switchover

| Control | AFUE | Hybrid / HP | T_sw °F | HP heat kWh | Furn kWh | Cool kWh | Gas kBtu | Total CO2 lb | HP hrs / avail | Seas. heat eff | Peak heat kW |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Single | 80 | Furnace+AC | – | 0 | 776.0 | 1628.6 | 73,775 | 11,651 | 0 | 0.70 | 0.42 |
| Single | 90 | Furnace+AC | – | 0 | 679.4 | 1628.6 | 65,190 | 10,535 | 0 | 0.78 | 0.36 |
| Single | 95 | Furnace+AC | – | 0 | 638.7 | 1628.6 | 61,581 | 10,066 | 0 | 0.82 | 0.33 |
| Single | – | HS HP | – | 8205.6 | 0 | 2022.1 | 0 | 12,413 | 5181 / 5004 | 1.9 | 10.0 |
| Single | – | ccASHP | – | 6342.8 | 0 | 2011.5 | 0 | 10,118 | 5181 / 5173 | 2.4 | 10.9 |
| Single | – | COP King | – | 5148.9 | 0 | 1562.0 | 0 | 8,089 | 5181 / 5154 | 3.0 | 9.2 |
| Single | – | Mild Master | – | 5473.9 | 0 | 2105.3 | 0 | 9,185 | 5181 / 5127 | 2.8 | 9.7 |
| Fixed | 95 | HYB1 CS HP | 35 / 40 / 45 | 1849 / 950 / 534 | 416 / 523 / 577 | 1770.8 | 41,039 / 51,065 / 55,968 | 9,706 / 9,984 / 10,137 | 3066 / 2162 / 1566 of 4550 | 1.1 / 0.9 / 0.9 | 1.12 / 0.77 / 0.58 |
| Fixed | 95 | HYB2 HS HP | 30 / 35 / 40 / 45 | 3290 / 2351 / 1195 / 663 | 330 / 416 / 523 / 577 | 2022.1 | 32,871 / 41,039 / 51,065 / 55,968 | 10,654 / 10,607 / 10,594 / 10,614 | 3650 / 3066 / 2162 / 1566 of 5004 | | 1.75 / 1.42 / 0.99 / 0.74 |
| Fixed | 95 | HYB3 ccASHP | 20 / 30 / 35 / 40 | 3932 / 2710 / 2035 / 1185 | 196 / 330 / 416 / 523 | 2011.5 | 19,853 / 32,871 / 41,039 / 51,065 | 9,729 / 9,935 / 10,196 / 10,529 | 4377 / 3650 / 3066 / 2162 of 5173 | 1.5 / 1.2 / 1.1 / 0.9 | 2.16 / 1.40 / 1.19 / 0.78 |
| Fixed | 95 | HYB4 COP King | 20 / 30 / 35 / 40 | 3386 / 2516 / 1998 / 1307 | 196 / 330 / 416 / 523 | 1562.0 | same gas as HYB3 | 8,491 / 9,121 / 9,566 / 10,079 | same hours as HYB3, of 5154 | 1.6 / 1.2 / 1.1 / 0.9 | 1.59 / 1.11 / 0.97 / 0.69 |
| Fixed | 95 | HYB5 Mild Master | 20 / 30 / 35 / 40 | 3475 / 2458 / 1860 / 1129 | 196 / 330 / 416 / 523 | 2105.3 | same gas as HYB3 | 9,296 / 9,749 / 10,101 / 10,568 | of 5127 | 1.6 / 1.2 / 1.1 / 0.9 | 1.79 / 1.27 / 1.05 / 0.68 |

The AFUE-80 and AFUE-90 rows behave the same way. For example, HYB1 at 35 °F uses 49,257 kBtu of gas with AFUE-80 and 43,471 kBtu with AFUE-90. The full listing is in `scratch\stage_D_out.txt`, section 3.

### 2.3 Table 2 rows: AFUE-95, selected ratios

| Hybrid | R | HP heat kWh | Furn kWh | Gas kBtu | Total CO2 lb | HP hrs | Avail hrs | Seas. heat eff | Peak heat kW |
|---|---|---|---|---|---|---|---|---|---|
| HYB1 | 1.5 to 2.5 | 4337.7 | 159.0 | 16,214 | 9,443 | 4550 | 4550 | 1.6 | 2.39 |
| HYB1 | 3.0 / 3.5 / 4.0 | 3737 / 2371 / 97 | 214 / 355 / 626 | 21,639 / 35,135 / 60,417 | 9,466 / 9,566 / 10,217 | 3979 / 2683 / 126 | 4550 | | |
| HYB1 | ≥ 4.25 | 0 | 638.7 | 61,581 | 10,252 | 0 | 4550 | 0.8 | 0.33 |
| HYB2 | 1.5 / 2.0 / 2.5 / 3.0 | 6832 / 6832 / 5065 / 242 | 51 / 51 / 179 / 614 | 5,303 / 5,303 / 18,103 / 59,325 | 11,374 / 11,374 / 10,863 / 10,574 | 5004 / 5004 / 4151 / 252 | 5004 | | 4.0 / 4.0 / 2.6 / 1.0 |
| HYB2 | ≥ 3.25 | 0 | 638.7 | 61,581 | 10,581 | 0 | | | |
| HYB3 | 1.5 / 2.5 / 3.5 / 4.0 | 6131 / 5163 / 2578 / 494 | 8 / 75 / 319 / 573 | 760 / 7,538 / 31,426 / 55,324 | 9,971 / 9,651 / 9,643 / 10,298 | 4752 / 4157 / 2555 / 458 | 5173 | 2.4 / 2.0 / 1.3 / 0.9 | 5.8 / 3.3 / 1.7 / 1.2 |
| HYB4 | 1.5 / 3.0 / 4.0 / 5.0 / 5.5 | 4678 / 4192 / 2972 / 1496 / 687 | | 1,890 / 5,500 / 18,956 / 38,408 / 50,648 | 7,778 / 7,679 / 7,933 / 8,705 / – | 4543 / 3880 / 2948 / 1639 / 748 | 5154 | | |
| HYB4 | ≥ 6.0 | 0 | 638.7 | 61,581 | 9,942 | 0 | | | |
| HYB5 | 1.5 / 3.0 / 4.0 | 4976 / 4536 / 2921 | | 2,280 / 5,639 / 23,004 | 8,874 / 8,788 / 9,062 | 4706 / 4107 / 2984 | 5127 | | |
| HYB5 | ≥ 5.0 | 0 | 638.7 | 61,581 | 10,634 | 0 | | | |

Switchover summary for this site (AFUE 80 / 90 / 95):

| Hybrid | `Last_Ratio_Max_HP_Hours` | `First_Ratio_Furnace_Only` |
|---|---|---|
| HYB1 | 3.25 / 2.75 / 2.5 | 5.0 / 4.5 / 4.25 |
| HYB2 | 2.5 / 2.0 / 2.0 | 3.75 / 3.25 / 3.25 |
| HYB3 | NaN (all AFUEs) | 6.0 / 5.0 / 4.75 |
| HYB4 | NaN (all AFUEs) | 7.5 / 6.5 / 6.0 |
| HYB5 | NaN (all AFUEs) | 6.0 / 5.5 / 5.0 |

### 2.4 Consistency checks

| # | Check | Result |
|---|---|---|
| C1 | Independent re-computation of every T1 fixed-switchover row and every T2 row from the hourly CSV | Max absolute difference 7e-12. **Pass.** |
| C2 | T1 AFUE-95 rows against Script 6 `Annual_Electricity_Consumption_by_End_Use.csv` and `Annual_HVAC_Energy_by_Fuel_and_End_Use_kBtu.csv`: HP heating (HP + backup + defrost), furnace kWh, cooling kWh, gas and total kWh, for all 19 switchover strategies, AFUE-95 furnace-only and the 4 HP-only cases | Exact match. **Pass.** |
| C3 | T1 peak heating and total kW against Script 6 `Peak_Hourly_*_by_Strategy.csv` (for example HYB1 35 °F 1.1178 kW, HS HP 10.0 kW, ccASHP 10.94 kW; T2 HYB1 at R = 1.5 gives 2.392 kW, equal to Script 6 "HYB1 Smart Control-Emission") | Match. **Pass.** |
| C4 | Monotonic in switchover temperature: gas does not decrease and HP kWh does not increase as T_sw rises, for all 15 AFUE × HYB groups | **Pass.** |
| C5 | Gas always cheaper: at R = 10, all 15 AFUE × HYB combinations have 0 HP hours, and gas plus furnace kWh exactly equal the T1 furnace-only row of the same AFUE | **Pass.** |
| C6 | Script 6's own "HYBx Smart Control-Cost" at Chicago's flat R = 5.95 is furnace-only for all 5 hybrids. The hourly breakeven maximum is 5.64 (HYB4), so Table 2 recomputed exactly at 5.95 also gives 0 HP hours | Consistent. The web tool interpolates between 5.5 and 6.0 instead (see D-6). |
| C7 | T2 HP hours do not increase with R (all sites, 1,170 cases, 0 violations); availability is constant across R | **Pass.** |
| C8 | Breakeven against COP (AFUE-95, hourly R* = (gas/3.413)/(HP kWh − furnace kWh)), compared with grid thresholds | **Pass.** See the table below. |
| C9 | Combined `*_All_Sites.csv` files against per-site files: 78 active sites in config, 78 in each table, none missing. T2 is bit-identical. T1 has max relative difference 1e-9 (rounding, see D-7) | Content OK. |

C8 detail, HP COP percentiles against hourly breakeven R*:

| Hybrid | COP p5 / p50 / p95 | R* min / median / max | Grid thresholds | Agrees? |
|---|---|---|---|---|
| HYB1 | 2.10 / 2.62 / 2.85 | 2.74 / 3.59 / 4.02 | Last max-HP 2.5, first furnace-only 4.25 | Yes, they bracket R* correctly |
| HYB2 | 1.77 / 2.09 / 2.23 | 2.10 / 2.77 / 3.05 | 2.0, 3.25 | Yes |
| HYB3 | 0.77 / 2.56 / 3.09 | 0.38 / 3.45 / 4.57 | NaN, 4.75 | Yes (low-COP hours explain the NaN) |
| HYB4 | 0.56 / 3.12 / 3.94 | 0.30 / 4.35 / 5.64 | NaN, 6.0 | Yes |
| HYB5 | 0.69 / 3.05 / 3.40 | 0.34 / 4.19 / 4.81 | NaN, 5.0 | Yes |

The median R* is about 1.2 to 1.4 × (COP × AFUE). The gap comes from furnace blower electricity, about 0.0104 kWh per kBtu of gas, which is credited to the HP. It is also inflated by the median of a ratio. This is physically sensible.

---

## 3. Validation findings

| ID | Severity | Finding | Where |
|---|---|---|---|
| D-1 | **Med** | **Smart Cost sends mild, low-load hours to the furnace even at R = 1.5.** For HYB3/4/5, 324 / 501 / 420 hours flagged "available" have an effective HP COP below 1. These are all very small loads (0.35–1.8 kBtu/h) at OAT 55–59 °F, with zero defrost. The cause is the Script 6 variable-speed part-load derate, not 6A or 7. The result is that `Last_Ratio_Max_HP_Hours` is NaN for 698 of 1,170 cases across all sites, and the tables show a hybrid burning gas at 58 °F. Ask the Script 6 owner whether a COP below 1 at the minimum-capacity cycling point is intended. | Origin `6_HybHP_Modeling_09282026.py` (variable HP model, about lines 1830-1860); seen in 7:705-709 |
| D-2 | **Med** | **The Data Schema crosswalk does not describe Table 1 or Table 2.** `Phase2_Wireframe_Crosswalk_Draft_mk.xlsx` keys everything to `Result_Data_Summary_Example.csv` "Strategy" strings (for example L2-03 "row ending Smart Control-Cost", L2-05 "Switchover-N°F"). Specific gaps: (a) Table 2 needs a ratio lookup or interpolation that the crosswalk never mentions; (b) peak field names differ (`Annual_Peak_Heating_Electricity_Demand_kW` vs `Peak_Hourly_Heating_Electricity_Demand_kW`), and no cooling-peak column exists in T1 or T2; (c) `Total_Annual_Cost_USD` and per-equipment cost and emission columns do not exist in T1 or T2, so the web tool must reprice them (as 10_Final does); (d) the "cost crossover temperature" (L2-14) is not produced, since T2 gives ratio thresholds, not temperatures; (e) there are no COP King or Mild Master fields. The crosswalk needs a Table 1 / 2 / 3 version with the composite key (`Location, Vintage_Year, Floor_Area_sqft, Control_Type, Furnace_AFUE_pct, Hybrid_Type, HP_Type, Switchover_Temperature_F or Electricity_to_Gas_Price_Ratio`). | `Data Schema\Phase2_Wireframe_Crosswalk_Draft_mk.xlsx` |
| D-3 | **Med** | **The script name promises price escalation, but Script 7 has none.** It is a static R sweep, and `Analysis_Period_Years = 15` is only a label. Escalation lives in `10_Final_validation.py:183-188` (yearly R, then interpolation). A web developer reading the handover doc could assume T2 is already escalated. Document this, or rename the script. | 7:1-6, 76; 10_Final:183-188 |
| D-4 | Low-Med | **The R grid limits [1.5, 10] are hard errors downstream.** `interp` raises an error outside the grid (10_Final:97-99). Some real inputs exceed 10, for example $0.40/kWh with $1.00/therm gives R = 11.7, and escalating at +3 %/yr against +1 %/yr pushes R up about 30 % over 15 years. Above `First_Ratio_Furnace_Only` the results are flat, so clamping at R = 10 would be exact. Below 1.5 it would not. | 7:42-48; 10_Final:94-104 |
| D-5 | Low | **Units constant differs.** 6A and 7 use `KWH_TO_KBTU = 3.413` (6A:36, 7:71), the crosswalk says 3.412 (L1-08), and 10_Final uses 3.412141633 (10_Final:33). This shifts R by 0.03 %, which is negligible, but all three should share one value. | as cited |
| D-6 | Low | **Grid resolution misses some transitions.** The fine 0.25 step only covers 2–5, but HYB4/5 and AFUE-80 transitions sit at 5–7.5. Example: HYB4 AFUE-95 has 748 HP hours at R = 5.5 and 0 at R = 6.0. At Chicago's 5.95, the exact HP use is 0 kWh, but linear interpolation gives 69 kWh and 1.8 % less gas. Peak demand is also interpolated linearly, though it is not a linear quantity. | 7:46-48; 10_Final:102 |
| D-7 | Low | **Combined Table 1 file has unclear provenance.** `Table1_Fixed_Switchover_Lookup_All_Sites.csv` was modified 2026-10-23 12:38, 17 days after the 6A run. Its numbers are rounded to about 10 significant figures and `Furnace_AFUE_pct` is written as `80` instead of `80.0`. 6A cannot produce this format, because NaN in the HP-only rows forces floats. Something re-saved it, probably Excel. The content still matches the per-site file (max relative difference 1e-9), so the risk is provenance only. Regenerate it from 6A before release. | `Script6_Table1_Fixed_Switchover\` |
| D-8 | Low | **Script 7 QA is weaker than 6A.** `validate_table2` does not check that the emissions components sum to the total, or that HP hours stay within available hours. 6A checks both (6A:1152-1190). | 7:830-910 |
| D-9 | Low | **Emission-factor gap handling is inconsistent.** 6A forward- and back-fills missing gas emission factors (6A:462-468). Script 7 sets them to 0 (7:517-524). There are no NaNs for Chicago, so this has no effect today, but a site with gaps would get different gas CO2 in T1 and T2. | as cited |
| D-10 | Low | **Lookup keys have inconsistent types and blanks.** HP-only T1 rows have blank `Hybrid_Type` and `Furnace_Type` and NaN AFUE, which makes T1's `Furnace_AFUE_pct` a float (`80.0`) while T2's is an int (`80`). The web-tool join must normalise both. 10_Final handles it with `is_blank` and `int()`. | 6A:784-787; 7:745 |
| D-11 | Low | **Logic is duplicated and hard-coded.** HP specs, switchover temperatures, AFUE list, backup staging (5 kW / 20 kW), the 15-year period and the cost column names are re-typed in 6, 6A and 7. The helper functions are copy-pasted (6A:497-585 = 7:528-616). They agree today, but each future edit risks drift. 6A's comment "Match current Script 6 exactly" (6A:886) is the only safeguard. | as cited |
| D-12 | Info | **Furnace effective efficiency is below AFUE.** For AFUE-95, 51,996 kBtu delivered comes from 61,581 kBtu of gas, a ratio of 0.844, and `Seasonal_Heating_Site_Efficiency` is 0.82. This comes from Script 6's furnace model, which 6A and 7 just pass through. Confirm with the Script 6 reviewer that a part-load or other penalty this large is intended. | Script 6 furnace model |
| D-13 | Info | **`R\.venv` is not portable.** It points to the original author's Python install, so it fails on this machine. | `R\.venv\pyvenv.cfg` |
| D-14 | Info | **Table 2 has no baselines.** It contains no furnace-only or HP-only rows, so the tool must take baselines from Table 1. The cost columns differ between the tables: hybrid rows carry AC cost 0, while the furnace baseline includes the AC. This is correct by design, but it should be documented for the developer. | 7:761; 6A:700-707 |

**Bottom line:**
- For this case, 6A and 7 do exactly what their code says, and the code faithfully reproduces Script 6. Every annual energy, peak and hour count reconciles exactly, and the dispatch behaves monotonically and sensibly against price ratio and COP.
- The real issues are documentation and integration: crosswalk out of date, escalation handled elsewhere, grid edges, and file provenance.
- One upstream modeling question remains: variable-HP COP below 1 at very low part load.
