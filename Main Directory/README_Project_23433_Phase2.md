# Project 23433 Phase 2: Hybrid Heating Tool, modeling workflow

This folder holds the Python workflow that turns BEopt load simulations and 2022 weather into the three lookup
tables used by the hybrid heating tool. It covers weather cleanup, load fitting, equipment sizing, an hourly
simulation of 36 HVAC strategies, and the post-processing that builds the tool tables.

- Every model change since the initial commit is logged in [`CHANGELOG.md`](CHANGELOG.md) (C00 to C15, D1 to D9), with
  before/after results in `validation/<ID>/comparison.md`.
- Open and closed review findings are tracked in `../23433 Workflow Validation Board.xlsx` (Findings sheet,
  column I "Addressed").
- The repository holds input data for all **78 homes**: 13 locations x 2 vintages (1980, IECC 2006) x 3 sizes
  (1800, 2400, 3000 sq ft). All 78 are active in `site_configurations_ph2.csv`.
- To produce the final tables on your own PC, follow section 1A.

---

## 1. Pipeline at a glance

Run every script from this folder (`Main Directory`), in this order:

```text
0_Update_all_beopt_simulation_data.py        BEopt raw data -> simulation workbooks (manual Excel step, see 4.0)
1_WeatherDataCleaning_07142026.py            NOAA ISD-Lite -> cleaned hourly dry-bulb / dewpoint
2_WBandRHCalculation_07142026.py             -> RH and wet-bulb
3_Load_fitting_and_design_selection_09292026.py   load vs OAT curve + design loads
4_Update_input_files_09292026.py             hourly site input files on 2022 weather
5_HP_auto_sizing_09242026.py                 equipment sizes and installed costs
6_HybHP_Modeling_09282026.py                 hourly simulation of all strategies (main engine)
6A_Generate_Table1_Fixed_Switchover_Lookup_10062026.py   -> Table 1
7_Smart_Cost_Price_Escalation_Analysis_10062026.py      -> Table 2
8_Smart_Emission_Decarbonization_Analysis_10062026.py   -> Table 3
9_Plot_Real_HP_COP_vs_OAT_09282026.py        QA plots only (optional)
10_Final_validation.py                       15-year check of one case using Tables 1-3
```

Install the dependencies with:

```bash
pip install pandas numpy matplotlib psychrolib openpyxl
```

---

## 1A. Running the full workflow on your PC

All inputs are in the repository, so the final tables can be generated locally.

**One-time setup** (Command Prompt):

```bat
pip install pandas numpy matplotlib openpyxl psychrolib
```

**Run** from inside `Main Directory`, in this order, waiting for each script to finish:

```bat
cd "Main Directory"
python 1_WeatherDataCleaning_07142026.py
python 2_WBandRHCalculation_07142026.py
python 3_Load_fitting_and_design_selection_09292026.py
python 4_Update_input_files_09292026.py
python 5_HP_auto_sizing_09242026.py
python 6_HybHP_Modeling_09282026.py
python 6A_Generate_Table1_Fixed_Switchover_Lookup_10062026.py
python 7_Smart_Cost_Price_Escalation_Analysis_10062026.py
python 8_Smart_Emission_Decarbonization_Analysis_10062026.py
```

- Skip Script 0: the BEopt workbooks are already in `Energy Simulation/<size>sqft/`.
- Do not skip Script 5: it sizes all 78 homes from the current design loads (C14).
- Script 6 is the long step (hourly simulation of 78 homes).
- `BASELINE_AFUE = 95` (Script 6, line 196) sets the furnace used for the hybrids and the baseline.
- Output folders are created by the scripts; you do not need to make them.

**Final tables:**

| Table | File |
| --- | --- |
| Table 1, fixed switchover | `Final_Results/Fixed_Switchover/Table1_Fixed_Switchover_Lookup_All_Sites.csv` |
| Table 2, Smart Cost | `Final_Results/Smart_Cost/Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv` |
| Table 3, Smart Emission | `Final_Results/Smart_Emission/Table3_Smart_Emission_Decarbonization_15Year_Lookup_All_Sites.csv` |

Each folder also holds one subfolder per home with that home's table and plots. Copy the three `_All_Sites` files
into `../Data For Tool/` to share them. GitHub rejects files over 100 MB, so check Table 3's size before pushing.

---

## 2. Where the results end up

| What | Written by | Location |
|---|---|---|
| Per-site hourly and annual results | Script 6 | `Batch_Results_Phase 2/<site_name>/` |
| **Table 1**, single-unit + fixed-switchover lookup | Script 6A | `Final_Results/Fixed_Switchover/Table1_Fixed_Switchover_Lookup_All_Sites.csv` |
| **Table 2**, Smart Cost lookup by electricity-to-gas price ratio (1.5 to 10) | Script 7 | `Final_Results/Smart_Cost/Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv` |
| **Table 3**, Smart Emission lookup by grid decarbonization rate (1 to 10 %/yr) x year 1-15 | Script 8 | `Final_Results/Smart_Emission/Table3_Smart_Emission_Decarbonization_15Year_Lookup_All_Sites.csv` |
| 15-year validation of one case | Script 10 | `Tool validation/annual_results_all_strategies.csv`, `lifecycle_summary_all_strategies.csv` |
| QA plots of derated HP COP vs OAT | Script 9 | `Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/` |

These output folders are created when the scripts run and are not kept in the repo (git-ignored). Only the
three tables are delivered, through `../Data For Tool/`.

**Data delivered to the tool:** Tables 1, 2 and 3. The 78-site copy in `../Data For Tool/` was generated **before**
changes C00-C15 (the `*_Chicago_Demo.csv` files there are current). To refresh it, run the full workflow (section 1A)
and copy the three `*_All_Sites.csv` files into `../Data For Tool/`. Table 3 is about 91 MB, close to GitHub's 100 MB per-file
limit.

All three tables share one row layout: site, location, vintage, floor area, furnace type/AFUE/size, hybrid type, HP
type/size, control type, the lookup key (switchover temperature, price ratio, or decarbonization rate and year),
installed costs, annual electricity/gas/energy, emissions, heating hours, seasonal efficiencies and peak demands.

---

## 3. Folder map

```text
Main Directory/
├── 0_ ... 10_*.py                     workflow scripts (section 1)
├── CHANGELOG.md                       every model change, before/after
├── README_Project_23433_Phase2.md     this file
├── Weather/                           raw NOAA ISD-Lite files, e.g. Chicago_725300-94846-2022
├── Weather_Cleaned/                   Scripts 1-2 output
├── Energy Simulation/
│   ├── 1800sqft/, 2400sqft/, 3000sqft/        BEopt workbooks per location and vintage
│   │   ├── Updated Simulation Data/          Script 0 output (copies)
│   │   └── Load_Fit_Results/                 Script 3 output per size
│   └── Load_Fit_Results_All_Sizes/           Script 3 combined output (read by Scripts 4 and 5)
├── Site_Input/                        original Phase 1 hourly site files + Energy_factor_<site>.csv
├── Updated_Input_Files/<size>sqft/    Script 4 output (hourly OAT, WB, RH, load), read by Script 6
├── Design_conditions.csv              ASHRAE heating/cooling design OATs (ashrae-meteo.info)
├── site_configurations_ph2_original.csv   site list template (Script 5 input)
├── site_configurations_ph2.csv        sized site list (Script 5 output, Script 6-8 input); active=1 runs a site
├── Chicago_Demo_Plots/                bar plots of the Chicago demo run vs AFUE-80/90/95 baselines
└── validation/                        run_case.py, baseline/, and comparison.md/.csv + sizes.csv per change
                                       (latest change keeps results/ for --before); see CHANGELOG.md

Created when the scripts run (not kept in the repo, git-ignored):
  Batch_Results_Phase 2/ (Script 6), Final_Results/ with Fixed_Switchover/ (6A), Smart_Cost/ (7),
  Smart_Emission/ (8), Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/ (9),
  Tool validation/ (10)
```

---

## 4. Script by script

### 4.0 Script 0, update BEopt simulation workbooks

Copies BEopt raw hourly data into the `Plot Data` sheet of each `<Location>-<size>sqft_<vintage> RD.xlsx` workbook and
saves the copy to `Energy Simulation/<size>sqft/Updated Simulation Data/` (originals are kept unless
`OVERWRITE_ORIGINALS = True`).

- Set the sizes to process with `BUILDING_SIZES` (currently `["3000sqft"]`; only 2400 and 3000 sq ft are supported).
- **Manual step:** the saved copies have blank cached values in the formula columns (e.g. Total Cooling). Open each
  copy in Excel, save it, and copy it back over the workbook in `Energy Simulation/<size>sqft/` before running
  Script 3. (Board F16.)
- The 1800 sq ft workbooks were built by hand and have no raw-data folder; OAT, indoor temperature and setpoint
  columns are not refreshed by Script 0. (Board F28.)

### 4.1 Script 1, clean weather

Reads raw ISD-Lite files from `Weather/` (pattern `*-2022`), fills missing hours from the previous valid hour,
removes duplicates, and writes `Weather_Cleaned/<file>_cleaned.csv`, a report per file, and the combined
`Weather_Cleaned/all_locations_drybulb_dewpoint.csv`.

### 4.2 Script 2, RH and wet-bulb

Adds RH and wet-bulb (PsychroLib, sea-level pressure 101,325 Pa) and writes
`Weather_Cleaned/all_locations_DB_DP_RH_WB.csv`.

### 4.3 Script 3, load fitting and design loads

Reads every workbook in `Energy Simulation/<size>sqft/` and `Design_conditions.csv`.

- **Hourly load curve:** a two-piece fit of BEopt load vs outdoor dry-bulb, heating branch (3rd order, OAT < 60 F,
  from Heating Delivered main) and total cooling branch (2nd order, OAT > 60 F), both forced through zero at 60 F.
- **Design loads (C14):** the same two-piece curve evaluated at the ASHRAE heating and cooling design OATs. The
  closest actual BEopt hour is reported for diagnostics and for the design sensible/latent split.
- Outputs per size in `Energy Simulation/<size>sqft/Load_Fit_Results/` (fit summary, design selection, processed
  hourly profile, plots) and combined in `Energy Simulation/Load_Fit_Results_All_Sizes/`:
  `all_files_fit_summary.csv` (read by Script 4) and `all_files_design_condition_selection.csv` (read by Script 5).

### 4.4 Script 4, hourly input files

Reads `Site_Input/*.csv`, the cleaned weather and the combined fit summary. Replaces OAT with 2022 weather, adds WB
and RH, recomputes `Load, MBH` from the Script 3 curve and splits it at 60 F into `SH, MBH` and `SC, MBH`. Writes
`Updated_Input_Files/<size>sqft/<site_name>.csv` and copies the `Energy_factor_*.csv` files.

### 4.5 Script 5, equipment sizing and installed cost

Reads `site_configurations_ph2_original.csv` and `all_files_design_condition_selection.csv`; writes
`site_configurations_ph2.csv`, `site_configurations_ph2_sizing_log.csv` and a summary plot.

| Equipment | Rule (current) |
|---|---|
| Furnace | >= 1.40 x heating design load, 5 MBH steps, 40-120 MBH |
| AC, CS HP | >= 1.15 x cooling design load, 6 MBH steps |
| HS HP | >= 1.00 x heating design load (C02), 6 MBH steps, no cap (C03), never smaller than CS HP |
| ccASHP, COP King, Mild Master | 1.00-1.15 x heating design load, 6 MBH steps, no cap (C03); sized from cooling (1.15 x) when cooling dominates |

Installed costs: REMDB regressions for furnace, AC and CS/HS HP; NEEA VSHP cost tool inputs for the ccASHP family
(sources not in the project, board F30).

### 4.6 Script 6, hourly simulation (main engine)

Reads `site_configurations_ph2.csv` (rows with `active = 1`), `Updated_Input_Files/<size>sqft/<site_name>.csv` and
`Updated_Input_Files/Energy_factor_<location>.csv` (hourly electricity/gas prices, MOER and gas emission factor).

Equipment models, with the change that last set each one (details in `CHANGELOG.md`):

| Equipment | Model |
|---|---|
| Furnace 80/90/95 AFUE | part-load efficiency curve x AFUE/0.95; blower/inducer electricity (unchanged, F09 kept by decision) |
| AC (SEER 14) | capacity and EIR curves vs OAT, single-stage PLF curve (D1) |
| CS / HS HP heating | CS COP curve for both (C08), EnergyPlus frost/defrost model (C09), PLF on adjusted capacity, HS runs with electric strip for the shortfall (C06) |
| CS / HS HP cooling | ResStock single-speed SEER 15 curves (C07/D2) |
| ccASHP heating / cooling | capacity curve, defrost (C10), cycling below 20 % speed with Cd 0.40 and 0.7 floor (C11) |
| COP King, Mild Master | performance tables, same defrost and cycling treatment (C12) |

Strategies (36): furnace + AC at three AFUEs; HP-only for 9 HSPF ASHP, 10.5 HSPF ccASHP, COP King and Mild Master;
hybrids HYB1 (CS HP), HYB2 (HS HP), HYB3 (ccASHP), HYB4 (COP King), HYB5 (Mild Master) with furnace backup, each
with fixed switchover temperatures plus Smart Cost and Smart Emission hourly control. A hybrid runs the HP only in
hours where it can carry the full load; otherwise the furnace runs.

Outputs in `Batch_Results_Phase 2/<site_name>/`: hourly results, annual energy/electricity/cost/emissions tables,
difference and LCC vs baseline, peak demand tables, `Data_Summary.csv` and plots.

### 4.7 Script 6A, Table 1

Reads the Script 6 hourly results and builds Table 1 (single-unit and fixed-switchover cases) per site and for all
sites.

### 4.8 Script 7, Table 2

Re-runs the Smart Cost hourly decision for each electricity-to-gas price ratio on a grid of 1.5-10 (0.5 steps,
0.25 steps between 2 and 5) and writes Table 2. Only the price ratio matters to the dispatch; prices are escalated
later in Script 10.

### 4.9 Script 8, Table 3

Re-runs the Smart Emission hourly decision for each year 1-15 at grid decarbonization rates of 1-10 %/yr and writes
Table 3, plus a summary and the multiplier table. Missing MOER hours are filled from the previous hour (C13).

### 4.10 Script 9, COP QA plots (optional)

Plots hourly derated HP COP vs OAT for heating and cooling from the Script 6 results.

### 4.11 Script 10, 15-year validation

Inputs are set in the `CONFIG` block at the top (location, vintage, floor area, year-1 prices, escalation rates,
decarbonization rate). It reads Tables 1-3, escalates prices each year, interpolates Table 2 by price ratio and
Table 3 by decarbonization rate, and writes annual and lifecycle summaries to `Tool validation/`. The price ratio
must stay within 1.5-10 and the decarbonization rate within 1-10 %/yr, or the script stops with an error.

---

## 5. Re-running and checking a change

`validation/run_case.py` copies the scripts into `validation/_work/<ID>/` (git-ignored), runs Script 6 (and
Script 5 with `--run-sizing`) for Chicago 1980 1800 sq ft, and writes a before/after table:

```bash
python validation/run_case.py --label C15 --before C14 --run-sizing
```

The comparison lands in `validation/C15/comparison.md`. Log the change in `CHANGELOG.md` and the board.

---

## 6. Checks before a full run

1. `Energy Simulation/<size>sqft/` has a recalculated workbook for every location and vintage (Script 0 manual step).
2. `Updated_Input_Files/<size>sqft/` has one hourly file per active site, plus an `Energy_factor_<location>.csv` per location.
3. `site_configurations_ph2.csv` was regenerated by Script 5 after the latest Script 3 run, and `active` is set as intended.
4. `site_name` values are unique and follow `<City>_<ST>_2022_<vintage>_<size>sqft`.
5. Close the outputs in Excel before running; Windows locks open files.
6. Long OneDrive paths can exceed 260 characters (board F21); run from a short path if a file is "not found".
