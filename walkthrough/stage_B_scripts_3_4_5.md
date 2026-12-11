# Stage B walkthrough: scripts 3, 4, 5 (load fitting, hourly input files, equipment sizing)

**Case followed:** `Chicago_IL_2022_1980_1800sqft` (Chicago IL, 2022 weather, 1980 vintage, 1800 sqft, baseline AFUE-95%)
**Source folder (read-only):** `R = ...\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433`
**Review date:** 2026-11-16. No file in R was created, changed or run. All checks were done by an independent, read-only re-implementation:
- `scratch\check_stage_b_peek.py` prints file headers and the Chicago rows.
- `scratch\check_stage_b_chicago.py` refits the curves, rebuilds the hourly load and redoes the sizing by hand.
- `scratch\chicago_check_out.txt` holds the full printed output.

Note: `R\.venv` is broken on this PC because it points at `C:\Users\MKong\...\python.exe`. The system Python 3.13 (pandas 3.0.3, numpy 2.4.6) was used instead.

---

## 0. Data flow for the Chicago case (one picture)

```
Energy Simulation\1800sqft\Chicago,IL-1800sqft_1980 RD.xlsx  (BEopt hourly, sheet "Plot Data", 8760 h)
        |                                              Design_conditions.csv  ("Chicago, IL": -0.5 F / 91.2 F)
        v                                                        |
[Script 3] 3_Load_fitting_and_design_selection_09292026.py <-----+
        |-- Energy Simulation\1800sqft\Load_Fit_Results\Chicago,IL-1800sqft_1980 RD_{with_load_profiles,fit_summary,design_condition_selection}.csv + 3 PNGs
        |-- Energy Simulation\1800sqft\Load_Fit_Results\all_files_{fit_summary,design_condition_selection}.csv
        '-- Energy Simulation\Load_Fit_Results_All_Sizes\all_files_{fit_summary,design_condition_selection}.csv   <- used downstream
                 |                                                  |
                 v                                                  v
[Script 4] 4_Update_input_files_09292026.py              [Script 5] 5_HP_auto_sizing_09242026.py
  + Site_Input\Chicago_IL_2022_1980.csv (template)          + site_configurations_ph2_original.csv (template)
  + Weather_Cleaned\all_locations_DB_DP_RH_WB.csv           -> site_configurations_ph2.csv
  -> Updated_Input_Files\1800sqft\Chicago_IL_2022_1980_1800sqft.csv   -> site_configurations_ph2_sizing_log.csv
  -> Updated_Input_Files\1800sqft\update_input_files_summary.csv      -> site_configurations_ph2_sizing_summary.png
  -> Updated_Input_Files\update_input_files_summary_all_sizes.csv
                 \__________________________  ____________________________/
                                            \/
                                    Script 6 (reads both)
```

Run order, from timestamps:
- Script 3 `.py` was saved 9/28 23:02. Its outputs were written 9/28 23:03 to 23:06.
- Script 4 `.py` was saved 9/29 11:32:15. Its outputs were written 9/29 11:32:17 to 11:32:19.
- Script 5 `.py` was saved 9/24. Its outputs were written 9/29 11:34:10.
- All BEopt `.xlsx` inputs are older than the script 3 run. The newest is 9/28 17:51.

**The outputs on disk are consistent with the current code.** Each output is newer than both its script and its inputs.

---

## 1. Script 3: `3_Load_fitting_and_design_selection_09292026.py`

### Purpose
For each BEopt hourly result file, script 3 does two jobs:
- **(a)** It fits a "load vs outdoor temperature" curve that script 4 later applies to the 2022 weather.
- **(b)** It picks design heating and cooling loads at the ASHRAE design OATs, which script 5 uses for sizing.

### Inputs (as coded, relative to R)
- `Energy Simulation\1800sqft\*.xlsx|*.xls|*.csv`, plus the `2400sqft` and `3000sqft` folders (lines 73-80, 119).
  - The script reads sheet `"Plot Data"`, or the first sheet that has the required columns (lines 87, 152-183).
  - Columns used: `My Design - Weather: Outdoor Drybulb (F)`, `Heating Delivered (main) (Btu)`, and `Cooling Delivered (total/sensible/latent) (Btu)` (lines 96-100).
  - Chicago file: `Energy Simulation\1800sqft\Chicago,IL-1800sqft_1980 RD.xlsx` (modified 8/2/2026).
- `Design_conditions.csv` (line 89).
  - Rows are matched by normalized keyword, with the longest key tried first: "Chicago, IL" becomes `chicagoil`, which is found inside `chicagoil1800sqft1980rd` (lines 264-301).
  - All 13 locations matched (12 rows each across 3 sizes x 2 vintages x 2 selection types).

### Outputs (Chicago 1980 1800)
- Per-size folder `Energy Simulation\1800sqft\Load_Fit_Results\` (line 1408):
  - `Chicago,IL-1800sqft_1980 RD_with_load_profiles.csv`: hourly data plus derived columns.
  - `..._fit_summary.csv`: 6 rows, made up of the diagnostic all-season fit, the selected two-piece fit, the two branch fits and the two envelope lines.
  - `..._design_condition_selection.csv`: 2 rows, heating and cooling.
  - `..._combined_load_fit.png`, `..._total_heating_load_fit.png`, `..._total_cooling_load_fit.png`
  - `all_files_fit_summary.csv`, `all_files_design_condition_selection.csv` for this size.
- `Energy Simulation\Load_Fit_Results_All_Sizes\all_files_fit_summary.csv` and `all_files_design_condition_selection.csv` (lines 82-84, 1530-1579). **Scripts 4 and 5 read these files.**
- `Energy Simulation\Load_Fit_Results\` (dated 8/2/2026) is **not written by the current code**. It is a leftover from the single-size version.

### Key logic and constants
| Item | As coded |
|---|---|
| Unit conversion | Btu per hour-step / 1000 -> kBtu (= MBh for a 1-h step) (line 103) |
| Balance / split temperature | `BALANCE_TEMP_F = 60` (line 102). OAT < 60 is heating, OAT > 60 is cooling, 60 F gives 0 |
| Combined-load fit (selected for **all** cases) | Two-piece fit, forced on by `USE_TWO_PIECE_FIT_FOR_ALL_CASES = True` (lines 116, 1087-1092). **Heating branch:** 3rd-order polynomial on hours with heating > 0 and OAT < 60. **Cooling branch:** 2nd-order polynomial on hours with total cooling > 0 and OAT > 60. Both branches are constrained to equal 0 at 60 F (centred basis u = OAT - 60 with no constant term, lines 361-444). The QA check raises an error if \|Q(60)\| > 1e-8 (lines 1134-1162). |
| R2 threshold | `COMBINED_FIT_R2_THRESHOLD = 0.70` (line 104). It is now **only reported**: `fit_is_below_r2_threshold` (line 530) is never called. The old all-season 3rd-order fit is kept as a "diagnostic" row only. |
| Design-load method | Upper-envelope line `y = m*OAT + b` with `b = max(y_i - m*x_i)`, so every point sits on or below the line. The slope `m` minimizes the mean squared gap, found by golden-section search over OLS slope +/- 20 x scale (lines 451-528). It is fitted separately to all hours with heating > 0 and all hours with total cooling > 0, at any OAT. Design load = line evaluated at the design OAT, clipped at >= 0 (lines 846-847, 898-899). |
| Sensible/latent design split | Taken from the actual hour "closest" to (design OAT, design load) in normalized 2-D distance (lines 784-818, 901-935). It is diagnostic only. |
| Vintage / size | There is no matching here. Size comes from the folder (lines 76-80) and vintage stays inside the file name (`_1980` / `_IECC2006`). |

### Chicago numbers (all reproduced independently; differences are 0 to machine precision)
| Quantity | Value |
|---|---|
| BEopt hourly rows / OAT range | 8760 / -8.55 to 94.51 F (mean 49.98 F) |
| BEopt annual heating delivered | 52,828 kBtu; peak 38.76 kBtu/h at -5.98 F; 4,912 heating hours |
| BEopt annual total cooling delivered | 13,192 kBtu (sensible 10,176); peak 18.29 kBtu/h at 85.9 F; 2,192 cooling hours |
| Heating branch, OAT < 60 | `Q = 1.4876913e-05*T^3 + 3.8638052e-04*T^2 - 0.55365723*T + 28.615051`, R2 = **0.892** |
| Cooling branch, OAT > 60 | `Q = 0.0098284757*T^2 - 0.94722859*T + 21.451203`, R2 = **0.644** (below the 0.70 threshold, but accepted) |
| Diagnostic all-season 3rd-order fit | R2 = 0.869 (not used) |
| Heating envelope | `-0.5148513*T + 35.680589`. The only point touching it is the hour at -5.98 F (38.76 kBtu/h). |
| Cooling envelope | `0.48715506*T - 22.286236`. The points touching it are at 73.0 F and 80.5 F. |
| **Design heating load @ -0.5 F** | **35.938 kBtu/h** (MBh) |
| **Design cooling load @ 91.2 F** | **22.142 kBtu/h** |
| "Design" sensible/latent (closest hour, 89.96 F) | 12.95 / 5.33, which sums to 18.28, **not** 22.14 |
| For comparison | Heating branch at -0.5 F = 28.89. Cooling branch at 91.2 F = 16.81. 99th-percentile hourly heating = 30.7 |
| Fit applied to the BEopt OAT itself | Heating sum +2.2 % vs BEopt; **cooling sum +16.5 %** vs BEopt |

---

## 2. Script 4: `4_Update_input_files_09292026.py`

### Purpose
Script 4 builds the hourly input file for each location, vintage and size that script 6 simulates:
- It swaps in the cleaned 2022 dry-bulb, wet-bulb and RH data.
- It replaces the load with the script 3 two-piece fit evaluated at the 2022 OAT.
- It splits that load into `SH, MBH` and `SC, MBH` at 60 F.

### Inputs (as coded)
- `Site_Input\*.csv` that contain the token `1980` or `2006`. This skips `Energy_factor_*` (lines 43, 112-136). Chicago: `Site_Input\Chicago_IL_2022_1980.csv` (8760 rows; columns Hour, Time, OAT, Load, SH, SC, SH.1, SC.1). This 1800-sqft file is used as the **template for all three sizes**. Only Hour and Time actually survive from it.
- `Weather_Cleaned\all_locations_DB_DP_RH_WB.csv` (line 50): columns `Chicago_drybulb_f`, `Chicago_wetbulb_f`, `Chicago_RH_percent`. The location prefix is matched by the longest substring (lines 148-165).
- `Energy Simulation\Load_Fit_Results_All_Sizes\all_files_fit_summary.csv` (lines 51-55). The script picks the single row whose "Fit" contains "combined load" **and** whose `Selected for Combined Load Update` is True, matched on location, vintage and size (lines 198-340).

### Outputs
- `Updated_Input_Files\1800sqft\Chicago_IL_2022_1980_1800sqft.csv`, written 9/29 11:32:18 (lines 600-607). The 2400sqft and 3000sqft folders hold the matching files.
- `Updated_Input_Files\{size}sqft\update_input_files_summary.csv` and `Updated_Input_Files\update_input_files_summary_all_sizes.csv` (lines 738-747).
- The root-level `Updated_Input_Files\Chicago_IL_2022_1980.csv` and `update_input_files_summary.csv` (7/16/2026) are **stale outputs from the July version**. Script 6 reads the `1800sqft\` subfolder (script 6 line 617).

### Key logic
- `Load, MBH` is the heating branch for OAT < 60, the cooling branch for OAT > 60, and 0 at 60 (lines 444-477). The script re-checks that both branches are 0 at 60 F (lines 412-424).
- `SH = Load if OAT < 60 else 0`; `SC = Load if OAT > 60 else 0` (lines 583, 590).
- It adds `Building Size (sqft)`, drops the duplicate columns `SH, MBH.1` / `SC, MBH.1`, and reorders the columns (lines 168-180, 494-509, 594-598).
- The only alignment check between the template and the weather data is the row count (lines 544-548).

### Chicago numbers (`Updated_Input_Files\1800sqft\Chicago_IL_2022_1980_1800sqft.csv`)
| Quantity | Value |
|---|---|
| Rows / columns | 8760 / Hour, Time, Building Size (sqft), OAT F, OATwb F, RH, Load MBH, SH MBH, SC MBH |
| OAT range | -7.96 to 98.06 F. The OAT and OATwb columns are **identical** to the weather file columns. |
| Annual heating (sum SH) | **51,996 MBh-h** (0.984 x BEopt 52,828) |
| Annual cooling (sum SC) | **18,888 MBh-h** (**1.43 x BEopt 13,192**) |
| Peak SH | **33.04 MBh** at -7.96 F (BEopt peak 38.76) |
| Peak SC | 23.07 MBh at 98.06 F. This is extrapolated beyond the BEopt maximum OAT of 94.5 F. |
| Negative loads | None (min 0.019). Every hour of the year carries a non-zero load. |
| **Load equals fit(OAT)?** | **Yes.** max \|Load - two-piece fit(2022 OAT)\| = 3.6e-15 |
| QA summary row | Status OK, 8760 rows, branch coefficients equal to script 3, "Selected Combined Load Fit R2" = 0.8686 (see finding B-L4) |
| Old July file (root) | Annual SH 50,918, peak 29.46. The difference comes from the earlier fit. |

**BEopt weather is not 2022 weather.** The hourly correlation between the BEopt OAT and the 2022 OAT is 0.745, and the maximum difference is 56 F. HDD65 is 6,493 for BEopt vs 6,227 for 2022. BEopt therefore ran on a typical-year (TMY-type) file. The fit transfers a TMY load-vs-OAT relationship onto 2022 actual weather. This is the intended design, but it is a modelling assumption worth stating.

---

## 3. Script 5: `5_HP_auto_sizing_09242026.py`

### Purpose
Script 5 expands the 1800-sqft site-configuration template to 1800, 2400 and 3000 sqft. It then sizes every piece of equipment from the script 3 design loads, applies hard-coded overrides, and adds installed-cost columns.

### Inputs (as coded; CLI defaults, lines 85-91, 1947-2020)
- `site_configurations_ph2_original.csv` (8/4/2026; 52 rows, with HYB95/HYB80 duplicates. Chicago 1980 HYB95: Furnace 50, CS 24, HS 60, ccASHP 54, AC 24).
- `Energy Simulation\Load_Fit_Results_All_Sizes\all_files_design_condition_selection.csv`

### Outputs
- `site_configurations_ph2.csv`: 78 rows (13 locations x 2 vintages x 3 sizes), one row per site after the HYB95/HYB80 collapse.
- `site_configurations_ph2_sizing_log.csv`: 78 rows x 134 columns.
- `site_configurations_ph2_sizing_summary.png`
- All written 9/29 11:34:10.

### Matching
- `site_name` such as `Chicago_IL_2022_1980_1800sqft` gives the key `('chicago', 1980, 1800)`. The location key is the city text before `_`, `,` or `-` (lines 344-392, 525-557).
- The design file `Chicago,IL-1800sqft_1980 RD.xlsx` gives the same key. Floor area comes from the "Building Size (sqft)" column.
- All 78 rows have status OK.

### Sizing rules as coded (Q in MBh, T in F)
| Equipment | Rule | Lines |
|---|---|---|
| Furnace | `ceil(1.40*Q_heat / 5)*5`, min 40, max 120. Capacity is taken as equal to `Furnace_sz`. | 114-118, 1661-1692 |
| AC | `ceil(1.15*Q_cool / f_AC(T_cool) / 6)*6`, with `f_AC = -0.000026T^2 + 0.000027T + 1.157872` | 602-604, 858-864, 1713-1722 |
| CS HP | Same as AC, with `f_CS = -0.000026T^2 - 0.00004T + 1.181909` | 867-873, 1737-1746 |
| HS HP | `ceil(1.15*Q_heat / f_HS(T_heat) / 6)*6`, **capped at 60**, with `f_HS = (0.00327T^2 + 0.596T + 24.3)/60` | 189-192, 890-897, 1766-1782 |
| ccASHP | Heating-based, factor >= 1.00: `ceil(Q_heat / ((0.34T+28)/48) / 6)*6`, **capped at 60**. Switches to cooling-based (1.15 x Q_cool / f_cool) only when Q_heat < Q_cool. | 194-202, 876-887, 946-1009 |
| COP King | Same logic as ccASHP. `f_heat = -0.000021525T^2 + 0.013373T + 0.50922`; `f_cool = -0.00030096T^2 + 0.045853T - 0.63028` | 900-915 |
| Mild Master | Same logic as ccASHP. `f_heat = -0.00010239T^2 + 0.014795T + 0.44288`; `f_cool = -0.00047633T^2 + 0.079069T - 2.1828` | 918-933 |
| Manual overrides | `MANUAL_FINAL_SIZE_OVERRIDES_MBH_BY_SITE_KEY`: 22 site keys. Chicago 1980: 1800 sets AC 36 / CS 36, 2400 sets 42 / 42, 3000 sets 48 / 42. Applied **after** auto-sizing. | 260-310, 1874-1881 |
| HS >= CS floor | If HP_HS < HP_CS after overrides, HP_HS is set to HP_CS (applies to 5 of 78 rows) | 1011-1045, 1886-1890 |

### Cost formulas (USD, computed from the final sizes, lines 120-188, 683-856)
| Item | Formula |
|---|---|
| Furnace | `6.45*size + 43.25*AFUE% - 2780 + 2217.753` (AFUE = 80, 90 or 95) |
| AC (SEER 14) | `492.415238*tons + 14.210476*14 + 2025.375721 + 2309.712963` |
| CS / HS HP (SEER 15) | `817.051429*tons + 402.025714*15 - 1972.905453` |
| ccASHP family | `(1440 + 800 + Equip + Permit + 200) / (1 - 0.35)` <br>Equip: ccASHP = 37.667*MBh + 2708; COP King = 40*MBh + 3545; Mild Master = 37.667*MBh + 2708 <br>Permit: 0 for ccASHP; 5 % of (labor + parts + equipment) for COP King and Mild Master |

### Chicago 1980 1800sqft hand-check (site_id 1)
Inputs: Q_heat = 35.938, Q_cool = 22.142, T_heat = -0.5, T_cool = 91.2.

| Equipment | Required (unrounded) | Rounded | Cap / override | **Final on disk** | Capacity / design load | Passes? |
|---|---|---|---|---|---|---|
| Furnace | 1.4 x 35.938 = 50.31 | 55 | none | **55** | 1.53 | yes |
| AC | 22.142 x 1.15 / 0.9441 = 26.97 | 30 | **override -> 36** | **36** | 1.53 | yes |
| CS HP | 22.142 x 1.15 / 0.9620 = 26.47 | 30 | **override -> 36** | **36** | 1.56 | yes |
| HS HP | 35.938 x 1.15 / 0.4000 = 103.3 | 108 | **cap 60** | **60** | **0.67** | **no** |
| ccASHP | 35.938 / 0.5798 = 61.98 | 66 | **cap 60** | **60** | **0.97** | **no** |
| COP King | 35.938 / 0.5025 = 71.51 | 72 | **cap 60** | **60** | **0.84** | **no** |
| Mild Master | 35.938 / 0.4355 = 82.53 | 84 | **cap 60** | **60** | **0.73** | **no** |

Costs check exactly:
- Furnace 95: 3,901.25 (Furnace 80: 3,252.50; Furnace 90: 3,685.00)
- AC 36: 6,011.28
- CS HP 36: 6,508.63
- HS HP 60: 8,142.74
- ccASHP 60: 11,396.95
- COP King 60: 13,529.62
- Mild Master 60: 11,951.42

**Every size and cost in `site_configurations_ph2.csv` row 1 follows from the design loads plus the coded rules.** The two exceptions are AC and CS HP: auto-sizing gives 30, and the final value of 36 comes from a hard-coded override.

Other context:
- With the 60-MBh HS HP, capacity meets the fitted hourly heating load only for OAT >= 3.8 F.
- Fleet-wide, HS HP fails its 1.15 heating target in 59 of 78 rows, ccASHP fails its 1.00 target in 40, COP King in 45 and Mild Master in 51.

---

## 4. Validation findings

Ratings: **H** = can change results materially or is a correctness bug. **M** = questionable assumption or risk. **L** = clarity or hygiene.

### Load fitting / hourly loads (scripts 3-4)
| # | Rating | Finding | Where |
|---|---|---|---|
| B-H1 | **H** | **The cooling load is biased high in the hourly file.** The cooling branch is fitted only to hours with cooling > 0. In Chicago, 1,077 hours above 60 F have zero cooling, yet in the input file every hour above 60 F gets a positive fitted cooling load. On the BEopt OAT the fit already over-predicts annual cooling by +16.5 %. On 2022 weather (hotter, max 98 F, quadratic extrapolated beyond the 94.5 F BEopt maximum) annual SC = 18,888 vs BEopt 13,192, **+43 %**. The cooling-branch R2 of 0.64 is below the project's own 0.70 threshold but is accepted because the two-piece fit is forced on. This affects the HP/AC cooling energy and cost results in script 6. The heating bias is small (+2.2 % on BEopt OAT, -1.6 % on 2022). | S3 1060-1064, 1126-1132; S4 461-475, 590 |
| B-M1 | M | **Load is modelled as a pure function of OAT.** Solar gains, time of day, thermostat setbacks and humidity all drop out. As a result, hourly peaks are smoothed: the peak SH is 33.0 vs the BEopt peak of 38.8, and hourly variation at a given OAT disappears. This is likely to understate HP capacity shortfall hours and furnace backup in script 6. The coefficients also come from a TMY-type BEopt run (hourly correlation with 2022 OAT is only 0.745) and are applied to 2022 actual weather. Both points should be stated as assumptions. | S3 1007-1011; S4 569-570 |
| B-M2 | M | **There is a hard 60 F heating/cooling switch with no deadband.** There are no zero-load hours (min load 0.019 MBh), so the heating season includes every hour below 60 F. 654 Chicago hours below 60 F had zero BEopt heating. Their fitted heating is small, so the energy impact is limited (34 kBtu of BEopt heating at >= 60 F was dropped). However, run-hours and cycling counts in script 6 will be inflated. | S3 102; S4 67, 583, 590 |
| B-M3 | M | **The design heating load depends on one hour.** The heating envelope touches only the single hour at -5.98 F with 38.76 kBtu/h. Design load = 35.94, which is 1.24 x the mean fit at -0.5 F (28.9) and above the 99th-percentile hourly load (30.7). The design load is therefore set by the most extreme simulated hour, not by a Manual-J-style steady-state load. Script 5 then adds 1.40 (furnace) or 1.15 (HS HP) on top. | S3 451-528, 846 |
| B-M4 | M | **The design cooling load is extrapolated from mild hours.** The cooling envelope touches hours at 73 F and 80.5 F, likely solar or latent driven. Extending the line to 91.2 F gives 22.14, which is **21 % above the maximum simulated hourly total cooling** (18.29). The reported design sensible + latent (12.95 + 5.33 = 18.28, taken from the "closest hour" at 89.96 F) does not add up to the design total of 22.14. | S3 898-935 |
| B-L1 | L | The 0.70 R2 threshold is dead logic. `COMBINED_FIT_R2_THRESHOLD` is only reported, `fit_is_below_r2_threshold` is never called, and the header (lines 21-30, 40-43) still describes the old R2-triggered fallback. | S3 104, 530-535 |
| B-L2 | L | The upper-envelope rows store a negative "R2" (-0.095 heating, -2.29 cooling) in the same `R2` column as the real fits. This is expected for an envelope line but easy to misread. | S3 512, 1245-1263 |
| B-L3 | L | `Combined Load (kBtu)` uses `>= 60` for cooling (line 1007), while the branches and script 4 use `> 60` and set 0 at 60. The header (lines 2-4) still says cooling *sensible*. These are cosmetic only, because the column is diagnostic. | S3 2-4, 1007-1020 |
| B-L4 | L | The script 4 QA summary column "Selected Combined Load Fit R2" reports the **diagnostic** all-season R2 (0.869), not a two-piece metric. Separately, a stale header (lines 16-18) points to `Energy Simulation/Load_Fit_Results/...`, and a stale docstring mentions `Sensible_Cooling_Branch_Coefficient_power_`. | S4 16-18, 257, 432 |
| B-L5 | L | Script 4 aligns the template, weather and fit rows only by count (8760). It does not check datetime, time zone or DST. For Chicago, the template OAT equals the 2022 weather OAT exactly, so the alignment is fine today. | S4 544-548 |
| B-L6 | L | Errors are swallowed per file. If script 3 fails on a file, it is silently missing from the summaries (only a printed message). Script 4 then writes a FAILED row, and script 5 keeps the **template sizes** and still computes costs, with only `status != OK` in the log. Today all 78 rows are OK. | S3 1465-1470; S4 701-732; S5 1636-1638, 1908-1911 |

### Sizing / costs (script 5)
| # | Rating | Finding | Where |
|---|---|---|---|
| B-H2 | **H** | **The 60-MBh caps silently leave the heat pumps under the heating target.** In Chicago the HS HP covers only 0.67 of design load (balance about 3.8 F on the fitted load), and the ccASHP covers 0.97, COP King 0.84 and Mild Master 0.73. Fleet-wide, 59 of 78 HS HP rows and 40 to 51 of 78 ccASHP-family rows fail. This is only flagged by `*_passes_heating_threshold_after_cap = False` in the log. For hybrids the furnace covers the gap. For **standalone ccASHP strategies**, script 6 must model backup heat or unmet load explicitly; confirm this in Stage C. | S5 190-198, 1777-1780, 987-988 |
| B-M5 | M | **Hard-coded manual overrides.** Chicago 1980 1800 has AC and CS HP forced from 30 to 36, giving capacity/design of about 1.55. The stated reason (header lines 28-29, 62-63; script 6 note line 112) is "Max Cooling Load / Capacity < 1". This could not be reproduced from the current data: the auto AC of 30 already gives 27.3 MBh at the 2022 peak-SC hour (23.07 MBh at 98 F), and 28.3 at design. The overrides were set on 8/14 against earlier inputs and are keyed by site, so they will not follow future load changes. There are 22 keyed entries in total. | S5 260-310, 1874-1881 |
| B-M6 | M | "Dealer markup" 35 % is applied as a **margin**, `/(1-0.35)` = x1.538, not x1.35. Check this against NEEA VSHP tool v1.37. It adds about $1,300 to $1,400 per ccASHP-family unit compared with a x1.35 markup. | S5 174, 804-807 |
| B-M7 | M | **The cost sources are mixed.** The furnace, AC and regular HP use REMDB regressions; the ccASHP family uses a NEEA build-up with labor, parts and markup. The AC intercept includes an extra +2,309.71 adder that the HP equation lacks. Ratios between strategies in script 7 depend on these choices. No dollar year is recorded. | S5 120-188 |
| B-L7 | L | **The meaning of "nominal" size differs between products.** At 95 F: AC factor 0.93, CS HP 0.95, ccASHP 0.86. At 47 F: HS HP heating factor 0.99, ccASHP 0.92. Furnace capacity is taken as `Furnace_sz` (output capacity). If the size is an input rating, the output is 0.95 x 55 = 52.3, which still passes. The curve sources are presumably the `HP sizing\Sizing_*.xlsx` workbooks, but this was not verified here. | S5 858-933, 1474 |
| B-L8 | L | Dead code: lines 559-573 can never run (they sit after a `return`), and they unpack a 2-tuple key that no longer exists. | S5 559-573 |
| B-L9 | L | ccASHP cooling-based sizing applies only when Q_heat < Q_cool. In the cooling-dominated cases (e.g. Los Angeles), the heating factor is then not checked in the selection itself, only in the log. | S5 967-985 |

### Files, names, timestamps
| # | Rating | Finding |
|---|---|---|
| B-L10 | L | **Stale parallel outputs could confuse a new user.** <br>- `Energy Simulation\Load_Fit_Results\` (8/2, old single-size) <br>- Root `Updated_Input_Files\*.csv` and `update_input_files_summary.csv` (7/16) <br>- `site_configurations_ph2_09222026.csv` and `site_configurations_ph2_cost_comp.csv` <br>- `Updated_Input_Files\Energy_factor_*` duplicates of `Site_Input\Energy_factor_*` <br>None of these is read by the current scripts 4, 5 or 6 (6 reads `Updated_Input_Files\1800sqft\...`). Recommend moving them to `Archive data\`. |
| B-L11 | L | File-name dates do not match edit dates: script 3 is named `_09292026` but was last saved 9/28, and script 5 is named `_09242026`. `0_Update_all_beopt_simulation_data.py` was modified 10/27, **after** the 9/28 to 9/29 Stage B run, but no BEopt `.xlsx` is newer than 9/28 17:51. Either script 0 was not rerun after that edit, or it wrote copies elsewhere (script 0 lines 34-36). If script 0 is rerun, scripts 3 to 5 must be rerun. |
| B-L12 | L | `R\.venv` is not portable because it points to `C:\Users\MKong\...`. It needs to be recreated on the new owner's machine. |
| OK | none | **Consistent:** <br>- The script order and output timestamps are in sequence. <br>- The all-sizes summary rows equal the per-size rows. <br>- The script 4 file matches the script 3 coefficients and the 2022 weather exactly. <br>- Every Chicago size and cost in `site_configurations_ph2.csv` equals the hand calculation. <br>- The units (Btu/1000 = kBtu per hour = MBh) are used consistently, and no Btu/MBh mix-ups were found. |

---

## 5. Suggested follow-ups (not done; source folder is read-only)
1. Decide whether the cooling branch should model zero-load hours. For example, fit the expected value including zeros, or use a deadband such as 60 to 65 F. Alternatively, report the +43 % cooling inflation as a known bias.
2. Have script 5 output a clear warning column, and explain in script 6 how capped HS HP and ccASHP shortfall is handled.
3. Re-derive or remove the manual AC/CS overrides with a documented rule. Check the 35 % markup convention.
4. Archive the stale outputs (B-L10) and fix the stale headers and docstrings (B-L1, B-L3, B-L4).
