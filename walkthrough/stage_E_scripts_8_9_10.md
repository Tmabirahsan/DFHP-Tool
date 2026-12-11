# Stage E: Scripts 8, 9 and 10, traced with Chicago_IL_2022_1980_1800sqft

Reviewed on 2026-11-16. The source folder `R` was not changed. All checks were read-only Python run from `scratch\`.

`R = C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433`

Scratch scripts used, all read-only against `R`:
- `scratch\stageE_check_table3_chicago.py`: Table 3 rows, monotonic checks, comparison with Script 6, gas factor.
- `scratch\stageE_check_tables_and_validation.py`: Tables 1, 2 and 3 compared, plus a dump of the Tool validation CSV and xlsx files. Output is in `scratch\stageE_tables_validation_out.txt`.
- `scratch\stageE_check_cop_and_misc.py`: hours with low COP, stray rows in the validation CSV, the `.venv` setup.
- `scratch\stageE_run_script10_chicago.py`: loads Script 10 as a module and runs `lifecycle()` for Chicago. It writes only to `scratch\script10_chicago_out\`.

> Practical note: paths under `R` go past the Windows 260-character limit. Plain `open()` and PowerShell `Get-Content` gave "file not found" on `Script8_...\Chicago_IL_2022_1980_1800sqft\Table3_...csv`. The scratch scripts get around this by adding the `\\?\` prefix to the path. Also, `R\.venv` cannot run on this PC. Its `pyvenv.cfg` points to `C:\Users\MKong\AppData\Local\Python\pythoncore-3.14-64\python.exe`, which does not exist here. The venv has Python 3.14.3, pandas 3.0.2, numpy 2.4.4 and matplotlib 3.10.9. I used system Python 3.13 with pandas 3.0.3.

---

## 1. What each script does

### Script 8: `8_Smart_Emission_Decarbonization_Analysis_10062026.py` (Lookup Table 3)

**Inputs, with paths as coded.** All paths are relative to the working directory, so the script has to be run from `R`.
- `site_configurations_ph2.csv` (line 33). It provides `active`, `site_name`, equipment sizes and installed-cost columns (lines 282-292). Only active sites are used (line 301).
- `Batch_Results_Phase 2/<site>/<site>_Hourly_Results.csv` (lines 36, 393-412). This is **Script 6's hourly output, reused as-is**. Script 8 does not re-simulate any equipment. It only re-chooses, hour by hour, whether the HP or the furnace runs, using Script 6's precomputed HP and furnace energy columns.
- The required columns (lines 418-434) are `SH_MBH`, `SC_MBH`, `Hourly_MOER_lbs_per_MWh`, `Hourly_Gas_lbs_per_MMBtu`, `Furnace{80,90,95}_Furnace_Elec_kWh/_Gas_kBtu`, and for each HP its total heating kWh, cooling kWh, cooling delivered and an availability flag.
- Script 8 does **not** read `Updated_Input_Files/Energy_factor_*.csv` directly. The MOER and gas factors come in through Script 6's hourly file.
- Missing MOER values are set to **0** (lines 454-458). Missing gas factors are forward- and back-filled (lines 459-465).

**How decarbonization works**
- The multiplier is `(1 - rate)^(year-1)` (lines 240-250). Year 1 uses the 2022 grid as-is. There are 10 rates from 1% to 10% (lines 45-56) and 15 years (line 42). The table is written to `Decarbonization_Multipliers_15Year.csv` (lines 1963-1967). In that file, 1% gives 0.99 in year 2 and 0.9801 in year 3.
- The **whole hourly MOER curve is scaled by the same multiplier** (line 683). Only its level changes; the hour-to-hour shape stays the same.
- **The dispatch is re-chosen for every rate and every year** (loop at lines 680-703):
  - The HP runs only if it can carry the full load in that hour (`hp_available_heating`, line 678) **and** its hourly heating emissions are strictly lower than the furnace's (gas plus blower electricity) (lines 686-701).
  - A tie goes to the furnace.
  - Electric backup is never used (line 836).
  - Cooling always uses the selected HP (lines 723-728), so `AC_Installed_Cost_USD = 0` (line 776).
- **Gas factor:** `Hourly_Gas_lbs_per_MMBtu`, applied as `gas_kBtu * lbs/MMBtu / 1000` (lines 690-692 and 736-740). The units are right: kBtu divided by 1000 gives MMBtu. For Chicago the value is a constant **116.65 lb CO2/MMBtu**, which equals 11.67 lb/therm, 5.29 kg/therm, or 52.9 kg/MMBtu. That is in line with EPA's 53.06 kg/MMBtu for combustion CO2 only, with no upstream methane. The factor stays the same in every year: the gas side is never decarbonized.
- **Electric emissions:** `kWh * lb/MWh / 1000`. The units are right.

**Outputs.** All go under `Script8_Smart_Emission_Decarbonization/`.
- `<site>/Table3_Smart_Emission_Decarbonization_15Year_Lookup.csv` and `..._Summary.csv` (lines 1865-1883).
- `Table3_..._Lookup_All_Sites.csv` (91 MB) and `..._Summary_All_Sites.csv` (lines 2002-2012).
- `ElecShare_Median_Curves_By_Strategy_Furnace/*.png`. These are 15 PNGs (lines 1739 and 1851-1853). The other two kinds of plot are switched off (lines 66-68).
- **Lookup schema, one row per AFUE x HYB x rate x year:**
  - Identity: Site, Location, Vintage, Area, Furnace type/AFUE/size, Hybrid/HP type/size, Control_Type = "Smart Emission", rate (%), Year, Grid_MOER_Multiplier.
  - Costs: furnace, AC (0), HP and total installed cost.
  - Energy: annual HP-heating, furnace, cooling and total kWh; Gas_kBtu; total kBtu.
  - Emissions: electric, gas and total lb CO2.
  - Hours: HP hours, furnace hours, hours the HP was able to carry the full load.
  - Performance: seasonal heating site efficiency, seasonal cooling COP, peak total and heating kW, peak gas kBtu/h.
  - Derived: HP_Utilization_Fraction, Electricity_to_Gas_Energy_Ratio, Electricity_Share, and Cumulative emissions (lines 749-907).
- The summary adds 15-year totals, with efficiencies weighted by energy input (lines 912-1023).

### Script 9: `9_Plot_Real_HP_COP_vs_OAT_09282026.py` (QA plots)

**Inputs**
- `site_configurations_ph2.csv` and `Batch_Results_Phase 2/<site>/<site>_Hourly_Results.csv` (lines 20-21 and 179-204).

**What it does**
- For each of the 5 HPs it takes Script 6's **derated** heating COP (part-load and capacity effects included, defrost electricity not included), and the derated cooling COP (lines 59-95).
- For CS and HS it converts EER to COP with `EER/3.413` (lines 302-303).
- An hour is kept only if there is a load, COP > 0 and HP compressor kWh > 1e-8 (lines 253-260 and 312-319). This also drops hours when only the backup heater runs.
- There is no binning; every kept hour is one point.

**Outputs.** All go under `Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/`.
- `Heating_Cooling_Derated_HP_COP_Site_Summary.csv`, with min, median and max COP and the OAT range per site, HP and mode.
- `Hourly_..._All_Sites.csv` (440 MB).
- Three folders of PNGs: `By_Location/<HP>/`, `By_Vintage_and_Size/<HP>/` and `All_HPs_By_Site_Case/` (lines 435, 510 and 613).

### Script 10: `10_Final_validation.py` (15-year validation of the web tool's logic)

**Inputs** (lines 8-30). These are hard-coded and are paths relative to the script's own folder.
- `Script6_Table1_Fixed_Switchover/Table1_Fixed_Switchover_Lookup_All_Sites.csv`
- `Script7_Smart_Cost_Analysis/Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv`
- `Script8_.../Table3_..._Lookup_All_Sites.csv`

**Assumed user inputs** (the CONFIG block):
- Building: **Los Angeles CA, 1980, 2400 sqft**, baseline **AFUE-80**.
- Year-1 prices: $0.28/kWh and $1.38/therm.
- Escalation: electricity 3%/yr, gas 1%/yr.
- Grid decarbonization: 5%/yr.
- All HYB, AFUE and switchover options, and all furnace baselines.

**How it runs**
- **Cases** (lines 116-169):
  - Furnace+AC and HP-only come from Table 1 rows with Control_Type "Single Unit".
  - Fixed switchover comes from Table 1.
  - Smart Cost comes from Table 2.
  - Smart Emission comes from Table 3.
- **Each year** (lines 184-209):
  - Prices escalate by compounding: `p1*(1+e)^(y-1)`.
  - The grid multiplier is `(1-r)^(y-1)`, the same formula as Script 8.
  - Table 1 rows: electric emissions are multiplied by the grid multiplier. Dispatch is fixed.
  - Table 2 rows: values are **linearly interpolated at that year's escalated price ratio**, so the smart-cost dispatch follows the price ratio from year to year. Electric emissions are then scaled.
  - Table 3 rows: the row for that year is taken and interpolated at the decarbonization rate. It is "already decarbonized".
  - The price ratio is `e_price / (g_price/therm * 3.412141633/100)` (lines 50-51).
  - Peaks are interpolated linearly too.
- **Costs** (lines 211-214):
  - Electricity: kWh x $/kWh.
  - Gas: (kBtu/100) x $/therm.
- **"Lifecycle"** (lines 240-255):
  - Simple 15-year sums.
  - The total is `Total_15yr_Undiscounted_Cost_Including_Installed_USD = energy cost + installed cost`.
  - There is **no discount rate, no maintenance, no replacement and no salvage**, and the installed cost is the full cost, not the incremental cost.
  - Savings and emission reductions are measured against the single baseline Furnace+AC case.
- **Outputs:** `Tool validation/annual_results_all_strategies.csv` and `lifecycle_summary_all_strategies.csv` (lines 256-259).
- **The script does not compare anything with the web tool itself.** It only builds the numbers the tool should produce. The comparison was done by hand in `Validation summary*.xlsx` (see section 2.4).

---

## 2. Chicago 1980 1800 sqft trace

### 2.1 Table 3 rows: year 1 vs year 15, AFUE-95

The per-site file has 2,250 rows (3 AFUE x 5 HYB x 10 rates x 15 years), which is the expected count. The Chicago rows in `..._All_Sites.csv` are identical to the per-site file (largest difference = 0).

| HYB (HP) | Rate | Year | Mult. | Total kWh | Gas kBtu | Elec lb | Gas lb | **Total lb** | HP h / Furn h |
|---|---|---|---|---|---|---|---|---|---|
| HYB1 CS | any | 1 | 1.000 | 5,549 | 23,580 | 6,644 | 2,751 | **9,395** | 3868 / 1313 |
| HYB1 CS | 1% | 15 | 0.869 | 6,251 | 16,371 | 6,542 | 1,910 | 8,451 | 4497 / 684 |
| HYB1 CS | 5% | 15 | 0.488 | 6,267 | 16,214 | 3,683 | 1,891 | 5,574 | 4550 / 631 |
| HYB1 CS | 10% | 15 | 0.229 | 6,267 | 16,214 | 1,728 | 1,891 | 3,619 | 4550 / 631 |
| HYB2 HS | any | 1 | 1.000 | 3,508 | 53,455 | 4,116 | 6,236 | **10,351** | 891 / 4290 |
| HYB2 HS | 5% | 15 | 0.488 | 8,905 | 5,303 | 5,245 | 619 | 5,863 | 5004 / 177 |
| HYB3 ccASHP | any | 1 | 1.000 | 5,924 | 20,317 | 7,094 | 2,370 | **9,464** | 3421 / 1760 |
| HYB3 ccASHP | 5% | 15 | 0.488 | 8,160 | 736 | 4,819 | 86 | 4,905 | 4778 / 403 |
| HYB4 COP King | any | 1 | 1.000 | 5,809 | 5,684 | 7,001 | 663 | **7,665** | 3902 / 1279 |
| HYB4 COP King | 5% | 15 | 0.488 | 6,305 | 1,701 | 3,704 | 198 | 3,902 | 4626 / 555 |
| HYB5 Mild Master | any | 1 | 1.000 | 6,560 | 7,227 | 7,927 | 843 | **8,770** | 4051 / 1130 |
| HYB5 Mild Master | 5% | 15 | 0.488 | 7,104 | 2,308 | 4,192 | 269 | 4,461 | 4707 / 474 |

Installed totals (AFUE-95): HYB1 $10,410, HYB2 $12,044, HYB3 $15,298, HYB4 $17,431, HYB5 $15,853.

**How to read this.** In 2022 the Chicago grid averages a MOER of 1,204 lb/MWh. The HP has lower emissions than a 95% furnace only when

  COP > MOER x AFUE / (3.413 x 116.65) = 1204 x 0.95 / 398 ≈ **2.9**

- That is why HYB2 (HS HP, whose COP is about 1.8-2.4) runs only 891 HP hours in year 1.
- At 5%/yr the break-even COP falls to about 1.4 by year 15, and the HP takes over almost every hour it can carry. HYB1's energy use is identical at 5% and 10% in year 15 for this reason: the HP is already taking every hour it can, so faster decarbonization cannot add any more HP hours.

### 2.2 Consistency checks

| Check | Result |
|---|---|
| Year-1 Table 3 (AFUE-95) vs Script 6 `Annual_Marginal_Operating_Emissions_by_Equipment.csv`, "HYBx Smart Control-Emission" | **Exact match** for all 5 HYB (diff = 0.000 lb). |
| Year-1 Table 3 AFUE-80/90 vs Script 6 | Different, by +39 to +944 lb. This is expected: Script 6 only ran the hybrids with the site's AFUE-95 baseline furnace. |
| Table 1 vs Script 6 | Also matches. For example, HYB1 AFUE-95 Fixed 35°F is 4,919 + 4,787 = 9,706.2 lb in both; COP King HP-only is 8,088.7 lb in both. |
| Year-1 smart emission vs fixed switchover (Table 1, same equipment) | Smart emission is always lower. HYB1: 9,395 vs 9,706 at 35°F. HYB4: 7,665 vs 8,491 at 20°F. This makes sense. |
| Emissions fall monotonically with year at a fixed rate | 0 violations across all 2,250 rows. |
| Emissions fall monotonically with rate in a fixed year | 0 violations. |
| Installed costs, Tables 1/2/3 | Same across all 15 HYB x AFUE combinations. Table 1 is rounded to cents. |
| Gas factor units | lb/MMBtu, constant 116.65, applied as kBtu/1000. Correct. |
| MOER in the Chicago hourly file | 8,760 hours, 0 NaN; mean 1,204, min 42, max 1,436 lb/MWh. |

### 2.3 Timestamps

| Item | Script modified | Output written | Comment |
|---|---|---|---|
| Script 6 hourly (Chicago) | 9/28 23:02 | 9/29 11:34 | OK. `Data_Summary.csv` was rewritten later, on 10/22. |
| Script 8 / Table 3 | 10/6 15:07:03 | 10/6 15:07-15:09 | Written right after the script was saved. It uses the 9/29 Script 6 output. OK. |
| Table 1 (6A) | 10/6 13:31 | 10/23 12:38 | Re-run later with the same script. Its numbers match Table 3 and Script 6. |
| Table 2 (7) | 10/6 14:00 | 10/6 14:08 | OK. |
| **Script 9** | **10/27 16:33** | **9/29 13:02-13:07** | **The outputs are older than the code.** The current script has not been re-run. |
| Script 10 | 10/23 15:18:44 | lifecycle 10/23 15:18:46; **annual 10/25 22:53** | The annual CSV was edited by hand after the run (see finding V2). |

### 2.4 Tool validation for Chicago

- `annual_results_all_strategies.csv` and `lifecycle_summary_all_strategies.csv` are **for Los Angeles CA, 1980, 2400 sqft**, with the AFUE-80 baseline. **There are no Chicago rows.** The run is 94 cases x 15 years: 960 rows from Table 1, 225 from Table 2 and 225 from Table 3, all at the exact 5% rate. The annual and lifecycle files agree with each other to within 1e-6 USD.
- `Validation summary.xlsx` → `Overview` sheet:
  - Zip 60018 (Chicago) and Los Angeles were the locations used.
  - Price setting and emission setting were both "Original".
  - The baseline was 95% AFUE.
  - Tab 1 is marked "Yes"; tabs 2-5 are blank.
- The other sheets (`1 Setup` through `5 Lifecycle Analysis`) are **a list of qualitative comments and questions**. They contain no tool-vs-model numbers. Main points:
  - The tool's grid intensity is 1,217 lb/MWh, against 1,204 in the model. I confirmed 1,204 is the Chicago hourly MOER mean.
  - The tool's default prices differ from the model's.
  - "Data … a little different from my modelled data … since it use lookup table and interpolation". No numbers are given to back this up.
  - The energy-split method differs: the reviewer got 44% electricity for HYB1-cost+95 in Chicago.
  - Questions on incremental vs full installed cost, on the definition of cost per ton, and on whether market potential includes escalation and decarbonization.
- `Validation summary_Meng.xlsx` is the same file without the `Overview` sheet.
- **So the reported differences are described only in words, not measured.** There is no saved table of tool output next to model output for Chicago.

**To give a baseline for that comparison**, I ran Script 10's own `lifecycle()` for Chicago 1980 1800 sqft:
- Settings: baseline AFUE-95; Chicago model prices from `Energy_factor_Chicago_IL_2022.csv`, which are $0.13/kWh and $0.0064/kBtu = $0.64/therm (price ratio 5.95); the script's default escalation of 3% and 1%; 5% decarbonization.
- The run went to scratch only, in `scratch\script10_chicago_out\`.
- Selected 15-year results:

| Case | Installed $ | 15-yr energy $ | 15-yr lb CO2 | Savings vs AFUE-95 $ (undiscounted, incl. install) | lb reduced |
|---|---|---|---|---|---|
| Furnace+AC AFUE-95 (baseline) | 9,913 | 11,826 | 138,691 | 0 | 0 |
| HYB1 AFUE-95 Smart Emission | 10,410 | 16,748 | 109,365 | −5,419 | 29,325 |
| HYB4 AFUE-95 Smart Emission | 17,431 | 15,138 | 83,972 | −10,830 | 54,719 |
| HYB4 AFUE-95 Smart Cost | 17,431 | 11,666 | 137,302 | −7,358 | 1,389 |
| HP only COP King | 13,530 | 16,226 | 86,825 | −8,017 | 51,865 |

For HYB1 AFUE-95 Smart Emission, year 1 in Script 10 gives 9,395.03 lb, 5,549 kWh and 23,580 kBtu. That is exactly the Table 3 and Script 6 value. Over the years, the price ratio rises from 5.95 to 7.83 and the multiplier falls from 1.0 to 0.488.

---

## 3. Findings

| # | Sev. | Where | Finding |
|---|---|---|---|
| V1 | **High** | `10_Final_validation.py:8-30`; `Tool validation\*.xlsx` | **The validation has no numbers for the Chicago case.** Script 10 is hard-coded to LA/1980/2400/AFUE-80, and its CSVs are LA-only. The xlsx files are comment lists that say results are "a little different" without measuring by how much. The tool's results for a given case have never been put next to the model's in a table. There is also no record of the tool inputs that were used, such as the tool's 1,217 lb/MWh and its default prices. A proper check would need the tool's screen values saved next to `lifecycle()` output, using the same inputs. |
| V2 | Med | `Tool validation\annual_results_all_strategies.csv` (rows 1410-1413, modified 10/25 22:53) | **Hand calculations were saved into the script output.** Four rows have blank keys and loose numbers: 16,419.60; 1,988.60; 1,083.11; 37,101.39; 40,102.10; 2,473.43. These look like a manual check of LA HYB1 AFUE-80 Smart Emission against the baseline. Any code reading this CSV now gets 4 rows of NaN. The file needs to be regenerated, and the hand check should be kept somewhere else. |
| C1 | Med | `10_Final_validation.py:247-252` | **The "lifecycle" cost is undiscounted** and uses full installed cost. There is no discount rate, maintenance, replacement or salvage, and no incremental cost against the baseline. The column name does say "Undiscounted". If the web tool shows LCC or NPV, Script 10 cannot check it. The reviewer raised the same question about incremental cost (`5 Lifecycle Analysis` sheet). |
| C2 | Med | `8_...py:45-56` with `10_...py:94-101` | **Table 3 has no 0% decarbonization row.** Its rates run from 1% to 10%. A tool user who enters 0%, or anything outside 1-10%, gets an "outside available range" error from Script 10 for Smart Emission. Tables 1 and 2 accept any rate. Either add 0% to Table 3 or clamp the input in the tool. |
| C3 | Med | `8_...py:683, 730-734` | **Method assumption, not written down.** The *marginal* emission rate is scaled by the same factor every hour, so the hourly shape never changes and the gas factor stays at 116.65 lb/MMBtu, combustion CO2 only, with no upstream methane. These assumptions drive the whole HP-vs-furnace decision (break-even COP ≈ 2.9 now, 1.4 in year 15 at 5%). They belong in the tool's documentation. |
| C4 | Med | Script 6 output, shown by Script 9 (Chicago PNG; `scratch\stageE_check_cop_and_misc.py`) | **Some derated COP curves are physically doubtful.** ccASHP, COP King and Mild Master heating COP drops **below 1** at 55-59°F: 324, 501 and 420 hours in Chicago, down to about 0.2. Their cooling COP climbs from about 0 at 60°F to a peak at 85-90°F, the opposite of how steady-state cooling COP behaves with temperature. Both look like Script 6's part-load (cycling) derate applied with no lower limit at very low part-load ratios (heating load at ≥55°F is only 0.35-1.8 MBH). The energy involved is small (122-265 kWh/yr of heating), but a heating COP below 1 means the HP does worse than a resistance heater. CS and HS HP heating COPs (about 1.8-2.9) and CS/HS cooling COPs (2.2-3.4) look reasonable. Also, ccASHP heating COP jumps from about 3.25 to 2.85 at about 35-36°F. This should be raised with the Script 6 owner. |
| C5 | Med | `8_...py:454-458` | Missing MOER values are set to 0. That makes the HP look emission-free in those hours, so Smart Emission picks the HP there and the emissions come out too low. Chicago has no missing hours, so this does no harm today, but other sites or years could hit it. Forward-filling, or raising an error, would be safer. |
| R1 | Med | `R\.venv\pyvenv.cfg`; folder path length | You cannot simply re-run the scripts on this PC. The `.venv` points to the previous owner's Python (`C:\Users\MKong\...`), and full paths under `R` go past 260 characters, which breaks file access without the long-path setting. Scripts 8 and 9 also use relative paths, so they must be run from inside `R`, which would write into SharePoint. Run them from a local copy. |
| S1 | Low | Script 9 modified 10/27 16:33; outputs 9/29 | Script 9's outputs are older than its code. They still match the current Script 6 hourly files (9/29), but they were not produced by the current script. |
| S2 | Low | `8_...py:110` vs `120, 128, 137, 146` | The availability test is inconsistent between HPs: HYB1 uses `HP_CS_CanMeetLoad==1`, while the others use `*_Mode==1`. It is probably equivalent, but this should be confirmed against Script 6's definitions. |
| S3 | Low | `10_...py:32` vs `8_...py:80` | 3.412141633 kBtu/kWh in Script 10 vs 3.413 in Scripts 6-8. The price ratio is off by 0.03%, which barely moves the Table 2 interpolation. |
| S4 | Low | `8_...py:1087, 1221` | In the disabled ratio box-plot code, the filter uses `Electricity_Share...` and the scatter plots the share instead of the ratio. This is harmless while `SAVE_ELECTRICITY_GAS_RATIO_BOXPLOTS=False` (line 66). |
| S5 | Low | `10_...py:2, 113-114` | The header says "Based on 10_Final_validation.py", which is the script's own name, so the original JSON-driven version is not identified. `years` is fixed at 15. Peaks are linearly interpolated across price ratio and rate; that is acceptable for a lookup but not exact. |
| S6 | Info | Table 3, Chicago | Saturation is expected. For HYB1, the results at 5% and 10% in year 15 are identical because the HP already runs every hour it can carry. AFUE-80/90 year-1 results differ from Script 6 only because Script 6 ran the hybrids with AFUE-95 alone. |

**No unit errors were found in Scripts 8 or 10:**
- lb/MWh x kWh / 1000 gives lb.
- lb/MMBtu x kBtu / 1000 gives lb.
- kBtu / 100 gives therms.
- Escalation and decarbonization both compound from year 1, i.e. (y-1).

Table 3 is internally consistent and matches Scripts 6 and 6A for this site.
