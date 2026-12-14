# Project 23433 model change log

Every change to the modeling scripts is logged here, newest first. Each change has an ID (C01, C02, ...), one git
commit whose message starts with that ID, and a before/after comparison produced by `validation/run_case.py`.

**Baseline** (`validation/baseline/`): outputs of Scripts 5 and 6 as of commit `af65831` (Initial commit), for
Chicago_IL_2022_1980_1800sqft. They were regenerated from the unmodified scripts and match the committed
`Batch_Results_Phase 2` outputs exactly. (The committed `Data_Summary.csv` was hand-edited on 10/22, so the
baseline uses the regenerated copy.)

**How to reproduce a comparison** (from the `Main Directory` folder):

```
python validation/run_case.py --label C01 --run-sizing
```

Results go to `validation/<ID>/`: `sizes.csv`, `comparison.csv`, `comparison.md` and the summary CSVs. By default
a comparison is cumulative (against the original baseline). Add `--before <ID>` to compare against an earlier
change instead, e.g. `python validation/run_case.py --label D1 --before C03`.

**Change ID series:** `Cxx` = changes that alter results (sizing, equations). `Dxx` = code cleanup that must
leave results identical (dead code, unused constants and columns). `Nxx` = review notes, no code change.

**Entry template**

```
## Cxx: <short title>
- Date / approved by:
- Validation Board finding(s):
- Script / function / lines:
- Before:
- After:
- Why:
- Impact (Chicago 1980 1800 sq ft): see validation/Cxx/comparison.md; key numbers:
- Commit:
```

---

## D10: README run instructions (Abir)
- New root `README.md` (GitHub landing page): folder overview and quick-start commands.
- Workflow README: new section 1A "Running the full workflow on your PC" (setup, script order, notes, where the
  final tables are); stale notes updated (all 78 homes now have inputs; change log runs to C15 / D9).
- No code or results changed.

## D9: Final tables written under `Final_Results/` (Abir)
- Date / approved by: 2026-12-13 / Abir
- Output folders renamed, one per control:
  - Script 6A: `Script6_Table1_Fixed_Switchover/` -> `Final_Results/Fixed_Switchover/`
  - Script 7: `Script7_Smart_Cost_Analysis/` -> `Final_Results/Smart_Cost/`
  - Script 8: `Script8_Smart_Emission_Decarbonization/` -> `Final_Results/Smart_Emission/`
- Script 10 reads the three `_All_Sites` tables from the new paths. README and `.gitignore` updated
  (`Final_Results/` is git-ignored; shared tables go in `Data For Tool/`).
- File names, contents and per-site subfolders unchanged. No model results changed.

## D8: Rename `23433_Chicago` to `Main Directory` (Abir)
- Folder renamed with `git mv` (history kept). References updated in `.gitignore`, README, this log and `validation/run_case.py`. Scripts use relative paths, so nothing else changes.
- Older entries below still say `23433_Chicago`; read it as `Main Directory`.

## D7: Repo clean-up, keep only what the workflow needs
- Date / approved by: 2026-12-13 / Abir ("only keep the files that are important for the workflow")
- Removed (all still in git history):
  - `scratch/` (review check scripts and outputs), `walkthrough/` (stage-by-stage explainers, now covered by the
    README), `.vscode/` (personal editor settings).
  - Script outputs, which the scripts recreate on every run and which predated C00-C15: `Batch_Results_Phase 2/`,
    `Script6_Table1_Fixed_Switchover/`, `Script7_Smart_Cost_Analysis/`, `Script8_Smart_Emission_Decarbonization/`,
    `Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/`, `Tool validation/` (incl. `Validation summary.xlsx` and
    `Validation summary_Meng.xlsx`).
  - `validation/<ID>/results/` for C01-C14, D1, D2 (per-change summary CSVs). Each change keeps `comparison.md`,
    `comparison.csv` and `sizes.csv`; `validation/baseline/` and `validation/C15/results/` are kept because
    `run_case.py` compares against them.
- Added `.gitignore` for the script output folders, `.vscode/` and `scratch/`. README folder map updated.
- No code or results changed.

## C15: ccASHP variable-speed model as in ResStock (heating, cooling and sizing) (F38)
- Date / approved by: 2026-12-13 / Abir
- Validation Board finding(s): F38 (was flag only), follows C10 and C11
- Why: in the Chicago demo the ccASHP did worse than the cooling-sized single-stage HP, mainly in cooling
  (seasonal cooling COP 3.3-3.7 vs 3.8-4.1), because its COP did not rise at reduced speed.
- Source: ResStock option "ASHP, SEER2 18, 8.5 HSPF2, Typical Cold Climate" (variable-speed central HP, no catalog
  data). OpenStudio-HPXML (defaults.rb, RESNET HERS Addendum 82) builds min/max-speed capacity and COP from the ratings,
  with 17 F capacity = 69% of 47 F (NEEP). We use HSPF2 8.9 (= our 10.5 HSPF x 0.85) and SEER2 18 (EER2 12.0).
- Script 6 `add_ccashp_heating`: performance points (fraction of nominal 47 F capacity / COP):

  | OAT (F) | -15 | 5 | 17 | 47 |
  | --- | --- | --- | --- | --- |
  | Max capacity | 0.4876 | 0.7314 | 0.8446 | 1.1013 |
  | Min capacity | 0.1586 | 0.2348 | 0.2880 | 0.2996 |
  | COP max speed | 1.4595 | 1.9204 | 2.2353 | 3.1438 |
  | COP min speed | 1.6853 | 2.2175 | 2.8011 | 4.3066 |

  Straight lines between points, extended past -15 F and 47 F (no compressor lockout). C10 defrost multipliers are
  applied to both speeds. Load <= min capacity: cycles at min speed (C11 PLF, Cd 0.40), power = P_min x RTF. Between
  min and max: power = P_min + s (P_max - P_min), s = (load - Q_min) / (Q_max - Q_min) (EnergyPlus variable-speed
  coil). Load > max: max speed + strip (HP-only); hybrids use the furnace (Mode 2, unchanged). `ccASHP_COP` is now
  the effective COP (HP heat / compressor kWh). Defrost energy unchanged (C10) with VRF = running output / max.
  New columns: `ccASHP_RealMinHeatCap`, `ccASHP_AdjustedMinHeatCap`, `ccASHP_Elec_Heating_kWh`.
- Script 6 `add_ccashp_cooling_calculations`: points at 82 / 95 F: max capacity 1.1390 / 1.0707, min 0.2953 / 0.2799,
  COP max 4.3386 / 3.2719, COP min 6.8873 / 5.2375; straight line extended outside 82-95 F. Same speed and cycling
  logic as heating. `ccASHP_Cooling_COP` = effective COP. New column `ccASHP_Cooling_MinCap_MBH`.
- Script 5: `ccashp_heating_capacity_factor` / `ccashp_cooling_capacity_factor` now return the max-speed capacity at
  the design OAT (size = nominal 47 F capacity). Chicago ccASHP sizes (1800/2400/3000 sqft): 1980 54/66/78 -> 48/60/72, 2006 48/60/72 -> 42/48/60 MBH
  (site_configurations_ph2.csv, sizing log and plot updated).
- Removed: linear heating capacity line (0.34*T + 28)/48, heating base COP cubic, cooling capacity quadratic and
  linear cooling COP line (-0.0404*T + 7.3654), fixed 20% minimum speed.
- Result, Chicago 1980 1800 sqft (`validation/C15/comparison.md`, before = C14): ccASHP size 54 -> 48 MBH.
  - 10.5 HSPF ccASHP: total 7,549 -> 6,641 kWh, cooling 1,501 -> 946 kWh, cost $981 -> $863/yr,
    CO2 9,161 -> 8,020 lb, 15-yr vs AFUE-95 +$6,461 -> +$4,343.
  - HYB3 Switchover-35 F: 3,512 -> 2,899 kWh, $716 -> $636/yr (HYB1 Switchover-35 F: $714/yr).
  - All other strategies unchanged.

## D5: Script 8 matplotlib compatibility; Chicago demo run (all 6 homes); F20 crosswalk
- Date / approved by: 2026-12-13 / Abir
- Validation Board finding(s): F20 (addressed with the crosswalk workbook)
- Script 8: `plt.cm.get_cmap("tab10", n)` replaced by `plt.colormaps["tab10"].resampled(n)` at three places
  (L1138, L1508, L1769). `cm.get_cmap` was removed in matplotlib 3.9+, which made Script 8 crash. Same colors.
- New input: `Site_Input/Chicago_IL_2022_2006.csv` (copy of the 1980 template) and Script 4 output
  `Updated_Input_Files/{1800,2400,3000}sqft/Chicago_IL_2022_2006_*sqft.csv`. Script 4 re-run left the 1980 files
  unchanged; the `update_input_files_summary*.csv` files now list the 2006 files too.
- Chicago run for all 6 homes (1980/2006 x 1800/2400/3000 sqft) through Scripts 6, 6A, 7, 8 with only the Chicago
  sites active. Demo tables in `Data For Tool/` (`Table1/2/3_..._Chicago_Demo.csv`, same columns as the
  All_Sites files; 384 / 2,160 / 13,500 rows). Plots in `Main Directory/Chicago_Demo_Plots/`.
- `Data For Tool/Phase2_Wireframe_Crosswalk_Tables1-3.xlsx`: maps every tool wireframe field to its Table 1-3
  column, plus a field dictionary and an old-field -> new-field list (F20).
- No model equations changed.

## C14: Design loads from the best-fit load curve instead of the upper envelope (F15)

**Requested by Abir:** "sizing should be done based on the line fit that we used, not based on the upper envelope case ...
sizing should be done based on the load that sits on the curve." Smaller units also reduce part-load derates.

| | Before | After |
| --- | --- | --- |
| Script 3 design load | Separate upper-envelope straight line (every BEopt hour at or below it) at the ASHRAE design OAT | Two-piece best-fit curve (the same curve that generates the hourly loads) at the ASHRAE design OAT |
| Script 3 outputs | `... from Upper Envelope Linear Fit (kBtu)`, envelope rows in `fit_summary`, envelope lines in the heating/cooling plots | `... from Best-Fit Curve (kBtu)`, `Heating/Cooling Best-Fit Branch Function`; plots show the branch curves |

**Removed (Script 3):** `fit_upper_envelope_linear()`; the `heating_fit` / `cooling_fit` envelope fits; the two
upper-envelope rows in `*_fit_summary.csv`; columns `Upper Envelope Max Exceedance Above Line`, `Upper Envelope Mean
Gap Below Line`, `Upper Envelope Max Gap Below Line`. Script 5 reads `Design Total Heating/Cooling Load (kBtu)`, which is
unchanged. Also removed `check_3_plot_fits.py` (it plotted the envelope lines; Script 3's own heating/cooling plots
now show the best-fit design curves). The IECC2006 1800 sq ft CS HP/AC now sizes to 12 MBH (cooling design load
10.3 kBtu/h); no minimum-size floor was added.

**Design loads (kBtu/h), envelope -> best-fit:**

| Case | Heating | Cooling |
| --- | --- | --- |
| 1980 1800 | 35.9 -> 28.9 | 22.1 -> 16.8 |
| 1980 2400 | 44.2 -> 36.4 | 25.5 -> 19.9 |
| 1980 3000 | 52.9 -> 44.1 | 28.8 -> 22.7 |
| 2006 1800 | 30.2 -> 24.7 | 16.4 -> 10.3 |
| 2006 2400 | 37.5 -> 31.5 | 18.7 -> 11.9 |
| 2006 3000 | 45.2 -> 38.5 | 21.0 -> 13.3 |

**Sizes, Chicago 1980 1800 (Script 5 re-run, `site_configurations_ph2.csv` updated for all 6 Chicago cases):**
Furnace 55 -> 45, AC 30 -> 24, CS HP 30 -> 24, HS HP 90 -> 78, ccASHP 66 -> 54, COP King 72 -> 60, Mild Master 84 -> 72.

**Results vs C13 (Chicago 1980 1800):** all strategies cheaper to install and slightly cheaper to run. AFUE-95
$680 -> $664/yr; 9 HSPF ASHP 9,207 -> 8,943 kWh, $1,197 -> $1,163, backup 19 -> 50 kWh; ccASHP 7,635 -> 7,549 kWh,
backup 3 -> 37; COP King 5,794 -> 5,725; Mild Master 6,986 -> 6,770; HYB1 Smart Cost 15-yr vs AFUE-95 $136 -> -$23.
Full table: `validation/C14/comparison.md`.

## C13: Missing MOER hours filled from the previous hour (F19)

**Requested by Abir:** "missing MOER should use a cell fill up formula using immediate previous cells value".

| | Before | After |
| --- | --- | --- |
| Script 6, `load_hourly_energy_factors` | MOER not filled; a missing hour stays blank (blank GHG for that hour) | `MOER_lbs_per_MWh.ffill().bfill()`, same as the gas factor |
| Script 8, hourly load | Missing MOER set to 0 (zero emissions, favours the HP) | `.ffill().bfill()` (previous hour; `bfill` only for a missing first hour) |

**Chicago result:** identical to C12 (Chicago has no missing MOER hours). Comparison: `validation/C13/comparison.md`.
Script 8 was not re-run; its change only affects sites with missing MOER hours.

**Board decisions logged with this commit (no code change, Abir 12/13):** F01, F02, F03, F05, F08, F27 won't fix;
F09 rejected (furnace part-load kept); F11, F12, F17, F18, F30 closed with no change at this point.

## C12: COP King / Mild Master cycling curve (Cd 0.40) and defrost (EnergyPlus model) (F06, F07, F34)
- Date / approved by: 12/13/2026, Abir
- Validation Board finding(s): F07, F34 (now fully addressed with C10), F06 (variable-capacity units)
- Script / functions: `6_HybHP_Modeling_09282026.py`, `add_variable_capacity_hp_heating()`,
  `add_variable_capacity_hp_cooling()`
- Before:
  - Below minimum capacity (cycling), COP = COP_at_min x the old ccASHP cubic rescaled to 1.0 at CapMin
    (`_normalized_ccashp_cycling_cop_derate`); falls to ~0.013 at very low load. (Per the 9/28/2026 header note
    this replaced an earlier linear Cd = 0.25 form.) COP < 1 hours (heat / cool): COP King 612 / 565,
    Mild Master 501 / 965. In Chicago 86-100% of heating and 100% of cooling hours are below CapMin.
  - No defrost capacity loss; defrost kWh from the frost-risk counter (`_add_variable_hp_defrost`) with
    "RTF" = load / CapMax.
- After:
  - Cycling PLF, heating and cooling: `x = load / CapMin`, `PLF = max(1 - 0.40 * (1 - x), 0.7)`
    (same as ccASHP, C11). `RTF = x / PLF` when cycling, 1 when modulating or at max.
  - Heating frost multipliers at OAT <= 40 F, identical to C09/C10; CapMax and CapMin x CapMult (Mode, backup,
    operating region use the adjusted values); COP x CapMult / PwrMult.
  - Defrost kWh `= 0.1528 * (size / 3.413 / 1.01667) * 0.058333 * (operating capacity / CapMax) * RTF`,
    operating capacity = CapMin when cycling, delivered heat otherwise.
  - Unchanged: spec capacity curves and min/max COP tables, COP interpolation between min and max capacity.
- New columns: `{name}_Frost_dW`, `_Defrost_CapMult`, `_Defrost_PwrMult`, `_Heating_AdjCapMax_MBH`,
  `_Heating_AdjCapMin_MBH`. `_Heating_RTF` and `_Cooling_RTF` now = x / PLF when cycling (were load / CapMax).
- **Removed:** functions `_normalized_ccashp_cycling_cop_derate()` and `_add_variable_hp_defrost()` (no longer
  used); unused constant `VARIABLE_HP_CYCLING_DEGRADATION_COEFF = 0.25`; duplicate columns
  `{name}_Heating_Cycling_COP_Derate` and `{name}_Cooling_Cycling_COP_Derate` (same as `_PLF`); frost-risk
  columns `{name}_Defrost_RuntimeFactor`, `_Defrost_Possible`, `_FrostRiskRate_per_hr`, `_FrostRiskLevel_Start`,
  `_FrostRiskLevel_BeforeDefrost`, `_FrostRiskLevel_End`, `_Defrost_Happens`. No other script read these.
- Checked: heating + backup + defrost breakdown equals `{name}_Elec_Total_kWh`; no COP < 1 hours; no NaN.
- Flags (no change): Mild Master min-capacity curve reaches 70% of max at 17 F and 90% at 5 F (little
  modulation in cold weather; check against manufacturer data); COP held flat below 77 F in cooling (2,443 of
  3,579 Chicago cooling hours); COP interpolated linearly by load between min and max (EnergyPlus interpolates
  power).
- Impact (Chicago 1980 1800 sq ft, vs C11):
  - COP King (72 MBH): heating 5,404 -> 4,516, defrost 47 -> 178, backup 10 -> 21, cooling 1,783 -> 1,078,
    total 7,244 -> 5,794 kWh; $942 -> $753/yr; 15-yr vs AFUE-95 $8,565 -> $5,737.
  - Mild Master (84 MBH): heating 6,504 -> 5,375, defrost 32 -> 226, backup 16 -> 28, cooling 2,708 -> 1,357,
    total 9,260 -> 6,986 kWh; $1,204 -> $908/yr; 15-yr vs AFUE-95 $11,603 -> $7,169.
  - HYB4 / HYB5 switchover: -$198 to -$298/yr (mostly cooling). Smart Control-Emission uses the HP more
    (HYB4 gas 6,914 -> 2,177 kBtu; HYB5 17,269 -> 12,140 kBtu).
  - See `validation/C12/comparison.md` (run with `--before C11`).
- Commit: C12

## C11: ccASHP part-load (cycling) curve = Cd 0.40 with 0.7 floor, heating and cooling (F06)
- Date / approved by: 12/13/2026, Abir
- Validation Board finding(s): F06
- Script / functions: `6_HybHP_Modeling_09282026.py`, `add_ccashp_heating()` (Step F),
  `add_ccashp_cooling_calculations()`
- Before: below minimum speed (load < 20% of capacity) COP was multiplied by the cubic
  `43.92*PL^3 - 36.78*PL^2 + 9.82*PL + 0.011`, which falls to 0.011 at very low load:
  COP < 1 in 420 heating and 688 cooling hours (Chicago). The curve's x-axis was load / full capacity while
  its shape was meant for the 0-0.2 cycling range.
- After (heating and cooling, one curve per unit):
  - `x = PL / 0.2` = load / minimum-speed output (0-1).
  - `PLF = max(1 - 0.40 * (1 - x), 0.7)`; above minimum speed PLF = 1.
  - Cd 0.40 = RESNET HERS Addendum 82 value for variable-speed compressors, as used in current
    OpenStudio-HPXML / ResStock (`defaults.rb`, `set_hvac_degradation_coefficient`); OpenStudio-HPXML v1.5
    also used 0.40 for mini-split heating. 0.7 floor = EnergyPlus PLF curve minimum (`min_y: 0.7`).
  - Why Cd 0.40 (higher than single-stage 0.08): cycling losses are roughly fixed per start; at minimum speed
    the steady output is small, so the same loss is a larger fraction. The penalty applies only below minimum
    speed, so the ccASHP PLF is still higher than the single-stage PLF at every load fraction.
- Cooling function cleanup (same change):
  - `ccASHP_Cooling_PL` is now load / capacity for every hour (was 1 above minimum speed); cycling test is
    `PL < 0.2` (was `np.isclose(VRF, 0.2)`).
  - New column `ccASHP_Cooling_PLF` (cycling factor; 1 above minimum speed).
  - **Removed:** `ccASHP_Cooling_SensibleCap_MBH` (never used, as for the AC in D1) and
    `ccASHP_Cooling_DerateFactor` (held the unused log curve, 0.973, in non-cycling hours). No other script
    read these columns.
- Not changed: base COP and capacity curves. Flag (F38): no COP gain at reduced speed; implied ccASHP SEER ~14.
- Impact (Chicago 1980 1800 sq ft, vs C10):
  - 10.5 HSPF ccASHP: heating 6,365 -> 5,900 kWh, cooling 2,116 -> 1,556 kWh, total 8,661 -> 7,635 kWh,
    $1,126 -> $993/yr, 15-yr cost vs AFUE-95 $8,767 -> $6,768.
  - HYB3 (all strategies): cooling 2,116 -> 1,556 kWh; switchover -990 to -1,026 kWh, -$129 to -$134/yr;
    Smart Control-Emission uses the HP more (gas 22,399 -> 18,994 kBtu).
  - COP < 1 hours: heating 420 -> 0, cooling 688 -> 0. Hours on the 0.7 floor: heating 826, cooling 1,308.
  - See `validation/C11/comparison.md` (run with `--before C10`).
- Commit: C11

## C10: ccASHP heating defrost and capacity loss = same EnergyPlus model as C09 (F07, F34)
- Date / approved by: 12/13/2026, Abir
- Validation Board finding(s): F07, F34 (ccASHP part); F06 continues in C11
- Script / function: `6_HybHP_Modeling_09282026.py`, `add_ccashp_heating()`
- Before:
  - No defrost capacity loss: Mode (HP alone vs HP + strip), backup and HYB3 availability used full capacity.
  - Defrost kWh from a frost-risk counter: risk builds by PLR x RH-based fill rate below 40 F; one event per
    unit of risk at `0.0026*RH - 0.0651` kWh, independent of unit size.
  - Minimum-speed test `VRF == 0.2` (float equality); unused log PLF for PLR >= 0.2 (see N01).
- After (per hour):
  - Frost multipliers at OAT <= 40 F, identical to C09: `CapMult = 0.909 - 107.33*dW`, `PwrMult = 0.90 - 36.45*dW`.
  - `AdjustedHeatCap = RealHeatCap * CapMult`; Mode and backup (`SH - AdjustedHeatCap`) use it.
  - `PLR = SH / AdjustedHeatCap` (fraction of full speed), `VRF = max(PLR, 0.2)`, cycling when PLR < 0.2.
  - Cycling: `RTF = (PLR / 0.2) / PLF` (on-time at minimum speed); above minimum speed PLF = RTF = 1.
    PLF curve unchanged in C10 (low-load cubic); replaced in C11.
  - `COP = base_COP * PLF * CapMult / PwrMult`.
  - Defrost kWh `= 0.1528 * (size / 3.413 / 1.01667) * 0.058333 * VRF * RTF` (OAT <= 40 F, compressor running).
- New columns: `ccASHP_Frost_dW`, `_Defrost_CapMult`, `_Defrost_PwrMult`, `_AdjustedHeatCap`, `_RTF`.
- **Removed:** frost-risk counter (Steps A-H and the hour-by-hour loop) and its columns
  `ccASHP_Defrost_RuntimeFactor`, `_Defrost_Possible`, `_FrostRiskRate_per_hr`, `_FrostRiskLevel_Start`,
  `_FrostRiskLevel_BeforeDefrost`, `_FrostRiskLevel_End`, `_Defrost_Happens`; the unused log-PLF line;
  the `VRF == 0.2` test. No other script read these columns.
- Kept (same name and meaning): `ccASHP_Mode`, `_COP` (effective COP), `_BackupHeat_MBH`, `_Elec_Defrost_kWh`,
  `_Elec_Total_kWh`. Checked: the strategy breakdown (heating + backup + defrost) equals `ccASHP_Elec_Total_kWh`.
- Not changed (flags, see Validation Board F38): capacity and base COP curves; no COP gain at reduced speed;
  fixed 20% minimum speed at every OAT; strip backup has no capacity limit (simplifications, Abir).
- Impact (Chicago 1980 1800 sq ft, vs C09):
  - 10.5 HSPF ccASHP: defrost 91 -> 177 kWh, backup 0 -> 3 kWh (8 Mode 2 hours), total 8,581 -> 8,661 kWh,
    $1,116 -> $1,126/yr, 15-yr cost vs AFUE-95 $8,611 -> $8,767. Peak 6 -> 11 kW (the 8 strip hours, 5 kW staging).
  - HYB3: switchover -2 to +34 kWh, +/- $4/yr; Smart Control-Emission now uses the furnace more
    (gas 20,927 -> 22,399 kBtu).
  - HP-alone hours 5,181 -> 5,173. COP < 1 hours unchanged (420) until C11.
  - See `validation/C10/comparison.md` (run with `--before C09`).
- Commit: C10

## D3: Remove the stale Script 6 check script
- Date / approved by: 12/13/2026, Abir
- **Removed:** `check_6_heat_pump_power.py` and its output folder `my_checks/` (6 files: hourly/summary
  CSVs and defrost plots).
- Why: a standalone verification script, not called by any part of the pipeline. It re-implemented the
  pre-C01 model (36/60 MBH sizes, old cooling and defrost formulas), so it no longer matched Script 6.
  The `validation/run_case.py` before/after runs now do the checking.
- Impact: none on model results (the script was never run by the pipeline).
- Commit: D3

## C09: Single-stage HP defrost = EnergyPlus timed reverse-cycle model (F31, F32)
- Date / approved by: 12/13/2026, Abir
- Validation Board finding(s): F31, F32 (addressed); F33 (PLF coefficients matched)
- Script / functions: `6_HybHP_Modeling_09282026.py`, `add_cooling_sized_hp_heating()`,
  `add_heating_sized_hp_heating()`
- Before:
  - Capacity loss below 40 F: `DefrostCap = (0.0019*T^2 - 0.2303*T + 7.184) * size / 48`, from OAT only.
  - Defrost kWh `(0.000127*T^2 - 0.0158*T + 0.514) * size / 48` added in every heating hour below 40 F,
    whether the unit ran 5% or 100% of the hour.
  - Capacity check used capacity after the defrost loss, but "Runtime" (really PLR) used capacity before it.
  - HS PLF linear branch used rounded coefficients (0.084 / 0.87).
- After (EnergyPlus DXCoils, as used by ResStock / OpenStudio-HPXML), at OAT <= 40 F:
  - Coil temp `0.82*T_out - 8.589` (C); `dW = max(1e-6, W_out - W_sat(coil))`, W_out from the hourly RH.
  - Capacity multiplier `0.909 - 107.33*dW`; input power multiplier `0.90 - 36.45*dW`.
  - `AdjustedHeatCap = RealHeatCap * CapMult`; capacity check and PLR both use it.
  - `RTF = PLR / PLF` (true compressor on-time; PLF = cycling COP / steady COP, so on-time = PLR / PLF).
  - `COP_Adj = COP_SS * PLF * CapMult / PwrMult` (same as EnergyPlus power = RealCap / COP_SS * RTF * PwrMult).
  - Defrost kWh `= 0.1528 * (size / 3.413 / 1.01667) * 0.058333 * RTF`, only while the compressor runs.
  - HS HP Mode 2 (HP + strip): PLR = PLF = RTF = 1; C06 backup logic unchanged.
  - HS PLF linear branch now 0.0844 / 0.8732 (same as CS HP and cooling).
- New columns: `HP_CS/HS_Frost_dW`, `_Defrost_CapMult`, `_Defrost_PwrMult`, `_PLR`, `_RTF`.
- **Removed:** columns `HP_CS_DefrostCap`, `HP_HS_DefrostCap` (report only, no readers) and
  `HP_CS_Runtime`, `HP_HS_Runtime` (renamed `_PLR`; a true runtime is now `_RTF`). The OAT-only
  DefrostCap and defrost-kWh polynomials are no longer used.
- Not changed: capacity and COP curves, PLF curve shape, hybrid either/or logic, strip staging.
- Why: frost builds only while the compressor runs and depends on outdoor humidity; the old method
  charged a fixed kWh every cold hour and double-penalized frost through a low PLR.
- Note: `check_6_heat_pump_power.py` still re-implemented the pre-C01 model; removed in D3.
- Impact (Chicago 1980 1800 sq ft, vs C08):
  - 9 HSPF ASHP: defrost 1,070 -> 242 kWh, backup 166 -> 19 kWh, total 10,123 -> 9,207 kWh,
    $1,316 -> $1,197/yr, 15-yr cost vs AFUE-95 $10,059 -> $8,273, peak 14 -> 11 kW.
  - CS HP: defrost 186 -> 106 kWh. HP-covers-load hours: CS 4,303 -> 4,267, HS Mode 1 5,121 -> 5,164,
    HS Mode 2 60 -> 17.
  - HYB2 Switchover-30/35 F: -215 / -101 kWh, -$28 / -$13 per yr. HYB1 Switchover-35 F: +22 kWh, +$3/yr
    (humid hours near freezing now cost more compressor power, less defrost).
  - HYB1/HYB2 Smart Control-Emission: more hours on the HP (HYB2 gas 55,570 -> 51,245 kBtu), cost +$4 / +$23 per yr.
  - Defrost multipliers in HS operating hours <= 40 F: CapMult 0.65-0.91 (mean 0.84), PwrMult 0.81-0.90.
  - See `validation/C09/comparison.md` (run with `--before C08`).
- Commit: C09

## C08: HS HP heating COP uses the CS HP curve (F37)
- Date / approved by: 12/13/2026, Abir
- Validation Board finding(s): F37 (new), related F33
- Script / function: `6_HybHP_Modeling_09282026.py`, `add_heating_sized_hp_heating()` (`HP_HS_COP_SS`)
- Before: HS HP heating COP `0.0000838*T^2 + 0.0371*T + 1.69`: 6-10% below the CS HP curve
  (3.62 vs 3.97 at 47 F, 2.34 vs 2.49 at 17 F), although both are the same SEER 15 single-stage unit.
  No source for either curve.
- After: HS HP uses the CS HP curve `0.000119*T^2 + 0.0417*T + 1.75` (the better of the two).
- Why (Abir): any difference between the CS and HS heat pumps should come from sizing alone, not from the
  performance of the heat pump.
- Not changed: capacity curves, defrost, PLF, CS HP.
- Impact (Chicago 1980 1800 sq ft, vs D2):
  - 9 HSPF ASHP: HP heating 7,482 -> 6,961 kWh, total 10,645 -> 10,123 kWh, $1,384 -> $1,316/yr,
    15-yr cost vs AFUE-95 $11,077 -> $10,059.
  - HYB2 switchover strategies: -65 to -285 kWh, -$8 to -$37/yr.
  - HYB2 Smart Control-Emission: more hours now go to the HP (gas 57,897 -> 55,570 kBtu, CO2 10,282 -> 10,254 lb),
    cost $763 -> $775/yr.
  - See `validation/C08/comparison.md` (run with `--before D2`).
- Commit: C08

## D2: Move the C07 HP cooling curves inside the two cooling functions (style only)
- Date / approved by: 12/12/2026, Abir
- Script / functions: `6_HybHP_Modeling_09282026.py`, `add_hp_cs_cooling_calculations()`,
  `add_hp_hs_cooling_calculations()`
- Before (C07): curve coefficients and EER_82/EER_95 were module-level constants (`HP_COOLING_SEER`,
  `HP_COOLING_CAP_RATIO_COEFFS`, `HP_COOLING_EIR_RATIO_COEFFS`, `HP_COOLING_PLF_AT_HALF_LOAD`,
  `HP_COOLING_EER_82`, `HP_COOLING_EER_95`) with a helper `_quad()`.
- After: each function writes its curves out explicitly, like the rest of Script 6
  (`hp_cooling_seer = 15.0`, `hp_cs_/hp_hs_cap_ratio_curve`, `..._eir_ratio_curve`, `..._eer_82`, `..._eer_95`).
- **Removed:** the six `HP_COOLING_*` constants and `_quad()`.
- Why: match the existing coding style (everything declared inside the function).
- Impact (Chicago 1980 1800 sq ft, vs C07): none. Summary and hourly outputs identical (largest difference
  2e-12, floating-point rounding order). See `validation/D2/comparison.md`.
- Commit: D2

## C07: Single-stage HP cooling curves from SEER 15 (ResStock single-speed curves)
- Date / approved by: 12/12/2026, Abir
- Validation Board finding(s): new finding (HP cooling used more energy than the SEER 14 AC)
- Scripts / functions: `6_HybHP_Modeling_09282026.py` `add_hp_cs_cooling_calculations()`,
  `add_hp_hs_cooling_calculations()` (both kept as separate functions), new `HP_COOLING_*` constants and `_quad()`;
  `5_HP_auto_sizing_09242026.py` `cs_hp_cooling_capacity_factor()`.
- Before: HP cooling used OEM curves (cap `-0.000026*T^2 - 0.00004*T + 1.181909`, power
  `0.000336*T^2 - 0.018857*T + 2.757321` kW per 48 MBH). EER 11.3 at 95 F, 13.9 at 82 F: about 8% worse than
  the SEER 14 AC curves at every temperature.
- After (SEER 15 single-stage HP):
  - Source: ResStock / BEopt single-speed DX curves (OpenStudio-HPXML v1.5 `hvac.rb`; Cutler et al., NREL 2013),
    biquadratic in indoor WB and OAT, evaluated at WB = 67 F and re-normalized to 1.0 at 95 F:
    - `CapRatio(OAT) = 1.401663 - 0.003011*OAT - 0.00001281*OAT^2`
    - `EIRRatio(OAT) = 0.997761 - 0.017403*OAT + 0.00018344*OAT^2`
  - Capacity = HP size x CapRatio(OAT) (HP size = rated capacity at 95 F).
  - `EER_82 = SEER / PLF(0.5) = 15 / 0.9154 = 16.39` (PLF(0.5) from the model's own part-load curve, so the unit
    reproduces SEER 15); `EER_95 = EER_82 x EIRRatio(82) = 13.18`; `EER(OAT) = EER_95 / EIRRatio(OAT)`.
  - Part-load curve unchanged (same cubic/linear PLF as HP heating; Abir: part load must be the same for heating
    and cooling of one heat pump).
  - Removed unused columns `HP_CS/HS_Cooling_SensibleCap_MBH` (old OEM sensible curve) and
    `HP_CS/HS_Cooling_EIR_SS`. `HP_*_Cooling_PowerRate_kW` is now capacity / EER at full output.
  - Script 5: CS HP cooling sizing uses the same CapRatio curve (factor at Chicago design OAT about 1.02 instead
    of 0.96). Chicago sizes did not change after rounding (CS HP 30/36/36/24/24/30 MBH).
- Not changed: AC (OEM curves, SEER 14), heating, ccASHP / COP King / Mild Master cooling.
- Impact (Chicago 1980 1800 sq ft, vs C06):
  - CS HP (30 MBH) cooling 1,696 -> 1,458 kWh (AC is 1,560: HP now about 7% better).
  - HS HP (90 MBH) cooling 2,241 -> 1,927 kWh (still about 24% above the AC: 3x oversized, median PLR 0.05 on
    the steep part-load curve, i.e. F35).
  - All HYB1 rows: -238 kWh, -$31/yr, 15-yr cost vs AFUE-95 down $464 (e.g. Switchover-35 $1,620 -> $1,156).
  - All HYB2 rows and 9 HSPF ASHP: -314 kWh, about -$41/yr, 15-yr down about $613 (9 HSPF $11,690 -> $11,077).
  - See `validation/C07/comparison.md` (run with `--run-sizing --before C06`).
- Commit: C07

## C06: HS HP standalone runs with electric backup instead of switching off (F10)
- Date / approved by: 12/12/2026, Abir (no compressor lockout)
- Validation Board finding(s): F10
- Script / function: `6_HybHP_Modeling_09282026.py`, `add_heating_sized_hp_heating()`
- Before: in Mode 2 (defrost-adjusted capacity < load) the HP switched off and electric backup carried 100% of
  the load: `HP_HS_Elec_Backup_kWh = SH / 3.413`, HP heating and defrost kWh = 0.
- After: in Mode 2 the HP stays on at full output (runtime 1, PLF 1, COP = COP_SS) and delivers
  `max(AdjustedHeatCap, 0)`; backup covers only the shortfall `(SH - delivered) / 3.413`; defrost kWh applies in
  Mode 1 and Mode 2 below 40 F. No compressor lockout. New hourly column `HP_HS_Delivered_MBH`.
- Not changed: HYB2 (uses the HP only in Mode 1 hours, furnace otherwise), HYB1 / CS HP, Scripts 6A/7/8
  (availability is still `HP_HS_Mode == 1`).
- Why: a standalone HP with strip backup keeps the compressor running; the strip only makes up the shortfall.
- Impact (Chicago 1980 1800 sq ft, 90 MBH HS HP, vs D1; only the 9 HSPF ASHP case changes):
  - 60 Mode 2 hours (-8 F to 2 F).
  - Backup 523 -> 166 kWh; HP heating 7,263 -> 7,482; defrost 1,009 -> 1,070; total electricity 11,036 -> 10,959 kWh.
  - Cost $1,435 -> $1,425/yr; CO2 13,373 -> 13,276 lb/yr; 15-yr cost vs AFUE-95 $11,840 -> $11,690.
  - Peak electric 10 -> 14 kW. The backup is staged in 5 kW steps (`step_backup_heater_demand_kw`), so the
    6.0 kWh shortfall at -8 F counts as a 10 kW stage, plus 3.8 kW of HP and defrost now running alongside it.
    Before, the whole 9.7 kWh load was one 10 kW stage with the HP off.
  - See `validation/C06/comparison.md` (run with `--before D1`).
- Commit: C06

## D1: Clean up add_ac_cooling_calculations (dead code only)
- Date / approved by: 12/12/2026, Abir
- Validation Board finding(s): none (cleanup)
- Script / function: `6_HybHP_Modeling_09282026.py`, `add_ac_cooling_calculations()`
- Before: the function held two methods behind `AC_COOLING_METHOD`. Only `"oem"` ran; the `"existing"` method
  never ran. The OEM path also wrote two columns that nothing reads.
- After: OEM method only, steps re-lettered A-H:
  A capacity, B power at full output, C steady-state EER, D PLR, E part-load derate, F adjusted EER,
  G cooling delivered, H kWh.
- **Removed:**
  - The `"existing"` AC method (indoor wet-bulb capacity and EIR curves, fan heat, 100-iteration PLR solve),
    about 110 lines.
  - Constant `AC_COOLING_METHOD` and the method check / `ValueError` in the function.
  - Constant `INDOOR_WB_F_FOR_COOLING` (63 F), used only by the `"existing"` method.
  - OEM Step B, sensible capacity: hourly column `AC_Cooling_SensibleCap_MBH`.
  - OEM Step E, steady-state EIR: hourly column `AC_Cooling_EIR_SS`.
  - Hourly column `AC_Cooling_Method`.
  - No functions were removed. All 58 functions in Script 6 are called from `main()`.
- Checked before removing: Scripts 6A, 7, 8, 9 and 10 read only `AC_Cooling_Elec_kWh` and
  `AC_Cooling_TotalCoolingProvided_MBH` from the AC columns. Both are kept.
- Why: dead code and unused output columns made the function hard to review. Script 6 lost about 200 lines.
- Impact (Chicago 1980 1800 sq ft, vs C03): **none.** All 10 summary CSVs identical (max difference 0). The hourly
  file is identical except for the three removed columns. See `validation/D1/comparison.md`.
- Commit: D1

## Review notes (no code change)

Items reviewed and deliberately left as they are. Each note records what was found and the decision.

### N01: ccASHP "normal PLR" PLF line has no effect (reviewed 12/12/2026, Abir)
- Where: `6_HybHP_Modeling_09282026.py`, `add_ccashp_heating()` L967
  (`ccASHP_PLF = 0.0613 * ln(PLR) + 0.9728` for PLR >= 0.2); same line in cooling at L1576.
- Finding: this does not do anything. During normal PLR (above minimum speed) PLR is forced to 1, so the line
  always gives the same result, 0.973, and that value is never applied (COP = base COP when VRF > 0.2). As a
  result, the current code does not improve the COP of the variable-speed heat pump at lower inverter speed.
- Further evidence: L969-973 applies PLF only when VRF <= 0.2:
  `ccASHP_COP = where(VRF <= 0.2, base_cop * ccASHP_PLF, base_cop)`. Above minimum speed (the only rows where
  the normal-PLR branch runs) COP is base_cop, so the whole normal-PLR PLF calculation has no basis in the result.
- Decision: not fixing this (Abir).

---

## C03: Remove the 60 MBH cap for all heat pumps
- Date / approved by: 12/11/2026, Abir
- Validation Board finding(s): F04
- Script / function / lines: `5_HP_auto_sizing_09242026.py`, `HS_HP_MAX_SIZE_MBH` (L193) and `CCASHP_MAX_SIZE_MBH`
  (L199, used for ccASHP, COP King and Mild Master)
- Before: `HS_HP_MAX_SIZE_MBH = 60.0`, `CCASHP_MAX_SIZE_MBH = 60.0`
- After: both `np.inf` (no cap). The furnace cap (120 MBH) is unchanged.
- Why: the cap left the heat pumps too small to meet the heating design load (Chicago 1980 1800 sq ft: HS HP
  covered 0.67, ccASHP 0.97, COP King 0.84, Mild Master 0.73 of the design load).
- Impact (Chicago 1980 1800 sq ft), see `validation/C03/comparison.md` (cumulative with C01 and C02):
  - Sizes: HS HP 60 -> 90, ccASHP 60 -> 66, COP King 60 -> 72, Mild Master 60 -> 84 MBH. Installed cost: HS HP
    $8,143 -> $10,185, ccASHP $11,397 -> $11,745, COP King $13,530 -> $14,305, Mild Master $11,951 -> $13,412.
  - Backup heat falls (9 HSPF ASHP 1,373 -> 523 kWh; COP King 36 -> 10; Mild Master 90 -> 16), and ccASHP peak
    demand falls 11 -> 6 kW.
  - Total energy, cost and CO2 rise for every HYB2-HYB5 and HP-only case (e.g. 9 HSPF ASHP 10,228 -> 11,036 kWh,
    COP King 6,711 -> 7,244 kWh, HYB4 Smart Emission 7,665 -> 8,169 lb CO2, Mild Master 7,579 -> 9,260 kWh).
    Larger units spend more hours below minimum speed, where the current low-load COP derate (F06) applies, and
    the single-stage defrost kWh scales with size every hour below 40 F (F32). These results should be re-read
    after those equation fixes.
  - Cooling with the larger units also uses more energy (e.g. Mild Master 2,105 -> 2,708 kWh).
- Note: without a cap, some sizes exceed a single residential unit (Chicago 1980 3000 sq ft: HS HP 138 MBH,
  Mild Master 126 MBH). Installed costs for those sizes are extrapolated from the cost equations.
- Commit: see `git log --grep C03`

## C02: Size HS HP to 1.0 x heating design load
- Date / approved by: 12/11/2026, Abir
- Validation Board finding(s): F04
- Script / function / lines: `5_HP_auto_sizing_09242026.py`, `HS_HP_HEATING_SIZE_FACTOR_MIN` (L190)
- Before: `HS_HP_HEATING_SIZE_FACTOR_MIN = 1.15` (smallest 6 MBH step with capacity at the heating design
  temperature >= 1.15 x design heating load, capped at 60 MBH)
- After: `HS_HP_HEATING_SIZE_FACTOR_MIN = 1.00`. The safeguard is unchanged: if the heating-based HS HP size is
  smaller than the final CS HP size, it is raised to the CS HP size (HP_HS_sz >= HP_CS_sz).
- Why: the HS HP should be sized to the heating design load, not 15% above it.
- Impact (Chicago 1980 1800 sq ft), see `validation/C02/comparison.md`: required HS HP size 108 -> 90 MBH
  (2400 sq ft: 132 -> 114; 3000 sq ft: 156 -> 138). The final size stays 60 MBH because the 60 MBH cap still
  applies, so results are identical to C01. The change takes effect with C03.
- Commit: see `git log --grep C02`

## C01: Remove hand-typed AC / CS HP size overrides
- Date / approved by: 12/11/2026, Abir
- Validation Board finding(s): F29, F14
- Script / function / lines: `5_HP_auto_sizing_09242026.py`, `MANUAL_FINAL_SIZE_OVERRIDES_MBH_BY_SITE_KEY` (was L254-310)
- Before: 22 hand-typed final sizes replaced the automatic AC / CS HP sizes (added 8/14 and 9/24):
  - `("bend", 1980, 1800): {"AC_sz": 42, "HP_CS_sz": 42},`
  - `("bend", 1980, 2400): {"AC_sz": 48, "HP_CS_sz": 48},`
  - `("bend", 1980, 3000): {"AC_sz": 54, "HP_CS_sz": 48},`
  - `("bend", 2006, 1800): {"AC_sz": 24},`
  - `("bend", 2006, 2400): {"AC_sz": 24, "HP_CS_sz": 24},`
  - `("bend", 2006, 3000): {"AC_sz": 24, "HP_CS_sz": 24},`
  - `("chicago", 1980, 1800): {"AC_sz": 36, "HP_CS_sz": 36},`
  - `("chicago", 1980, 2400): {"AC_sz": 42, "HP_CS_sz": 42},`
  - `("chicago", 1980, 3000): {"AC_sz": 48, "HP_CS_sz": 42},`
  - `("longbranch", 1980, 3000): {"HP_CS_sz": 42},`
  - `("minneapolis", 1980, 1800): {"AC_sz": 42, "HP_CS_sz": 42},`
  - `("minneapolis", 1980, 2400): {"AC_sz": 48, "HP_CS_sz": 48},`
  - `("minneapolis", 1980, 3000): {"AC_sz": 54, "HP_CS_sz": 48},`
  - `("toronto", 1980, 1800): {"AC_sz": 30, "HP_CS_sz": 30},`
  - `("toronto", 1980, 2400): {"HP_CS_sz": 30},`
  - `("toronto", 1980, 3000): {"AC_sz": 36, "HP_CS_sz": 36},`
  - `("vancouver", 1980, 1800): {"AC_sz": 36, "HP_CS_sz": 36},`
  - `("vancouver", 1980, 2400): {"AC_sz": 42, "HP_CS_sz": 42},`
  - `("vancouver", 1980, 3000): {"AC_sz": 48, "HP_CS_sz": 42},`
  - `("vancouver", 2006, 1800): {"AC_sz": 18},`
  - `("vancouver", 2006, 2400): {"AC_sz": 18, "HP_CS_sz": 18},`
  - `("vancouver", 2006, 3000): {"AC_sz": 18, "HP_CS_sz": 18},`
- After: the table is empty; the automatic sizing rule (smallest 6 MBH step with capacity at the cooling design
  temperature >= 1.15 x design cooling load) is the only source of AC and CS HP sizes. The override mechanism is
  kept but unused.
- Why: sizes must come from the documented autosizing rule, not hard-coding. With the 9/29 loads the automatic
  sizes already keep the peak hourly cooling load below capacity for Chicago 1980 (max load/capacity 0.84 / 0.85 /
  0.98 for 1800 / 2400 / 3000 sq ft), which was the stated reason for the overrides.
- Impact (Chicago 1980 1800 sq ft), see `validation/C01/comparison.md`:
  - Sizes: AC 36 -> 30 MBH, CS HP 36 -> 30 MBH (2400 sq ft: 42 -> 36 / 42 -> 36; 3000 sq ft: 48 -> 36 / 42 -> 36).
  - AFUE-95% baseline: cooling 1,629 -> 1,560 kWh, annual cost $689 -> $680, installed $9,913 -> $9,666.
  - HYB1 Switchover-35 F: electricity 4,036 -> 3,869 kWh, 15-yr cost vs AFUE-95 $1,974 -> $1,620.
  - HYB1 Smart Emission: CO2 9,395 -> 9,197 lb/yr, 15-yr cost $3,248 -> $2,804.
  - HYB2-5 and HP-only energy are unchanged; their 15-yr cost vs AFUE-95 rises by about $380 because the baseline
    got cheaper.
- Note: only the six Chicago rows have design-load records in this repo, so only Chicago sizes were re-computed.
  Other cities keep the sizes already in `site_configurations_ph2_original.csv` until Script 5 is re-run with
  their design-load files.
- Commit: see `git log --grep C01`

## C00: Change log, frozen baseline and comparison script
- Date / approved by: 12/11/2026, Abir
- Validation Board finding(s): none (infrastructure)
- Script / function / lines: new files only: `CHANGELOG.md`, `validation/run_case.py`, `validation/baseline/`
- Before: no change tracking
- After: this log; baseline summary CSVs and site configuration; a script that re-runs Scripts 5 and 6 in a
  scratch folder (`validation/_work/`, git-ignored) and writes before/after tables
- Why: every model change needs a traceable before/after record
- Impact: none. A check run with the unmodified scripts reproduced the baseline exactly (0 differences).
- Commit: this commit
