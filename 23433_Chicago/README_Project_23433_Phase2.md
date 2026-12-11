# Project 23433 HVAC Modeling Workflow README

This README describes the Python workflow used to prepare weather/load inputs, size heat-pump equipment, and run annual HVAC energy, cost, emissions, lifecycle-cost, and peak-demand simulations for Project 23433.

The workflow uses six Python scripts and should be run in order from the project root folder.

---

## 1. Overall workflow

```text
1_WeatherDataCleaning_07142026.py
        ↓
2_WBandRHCalculation_07142026.py
        ↓
3_Load_fitting_and_design_selection_07232026.py
        ↓
4_Update_input_files_07142026.py
        ↓
5_HP_auto_sizing_07232026.py
        ↓
6_HybHP_Modeling_08032026.py
```

The first four scripts prepare weather and hourly load inputs. Script 5 sizes the HVAC equipment and updates the site configuration file. Script 6 runs the annual HVAC strategy simulations and generates the final results.

---

## 2. Required Python packages

The scripts use common scientific Python libraries plus PsychroLib for psychrometric calculations.

Install the main dependencies with:

```bash
pip install pandas numpy matplotlib psychrolib openpyxl
```

`openpyxl` is needed when reading Excel simulation files through pandas.

---

## 3. Project folder structure

Run the scripts from the project root folder so the relative paths work correctly.

```text
Project Root Folder/
│
├── 1_WeatherDataCleaning_07142026.py
├── 2_WBandRHCalculation_07142026.py
├── 3_Load_fitting_and_design_selection_07232026.py
├── 4_Update_input_files_07142026.py
├── 5_HP_auto_sizing_07232026.py
├── 6_HybHP_Modeling_08032026.py
│
├── Weather/
│   └── raw NOAA ISD-Lite files from this site (https://www.ncei.noaa.gov/pub/data/noaa/isd-lite/), e.g. Chicago_725300-94846-2022
│
├── Weather_Cleaned/
│   ├── cleaned weather files created by Scripts 1
│   └── calculated RH and wet-bulb temperature with drybulb temperature of all locations by Script 2
│
├── Energy Simulation/
│   ├── energy simulation output files from Energy Modeling of 1800sqft residential building (1980 and IECC2006)
│   └── Load_Fit_Results/
│       └── Upper envelop curve for calculating the design loads and combined load v.s. OAT curve for predicting the load created by Script 3
│
├── Site_Input/
│   ├── original hourly site input CSV files (from Phase 1 study)
│   └── Energy_factor_*.csv
│
├── Updated_Input_Files/
│   ├── updated hourly site input CSV files by Script 4
│   └── Energy_factor_*.csv copied from Site_Input/
│
├── Design_conditions.csv - Found from this site (https://ashrae-meteo.info/v3.0/)
├── site_configurations_ph2_original.csv - as the template
├── site_configurations_ph2.csv - actual file used by Script 6 for the modeling
│
└── Batch_Results_Phase 2/
    └── final outputs from Script 6
```

---

## 4. Script-by-script instructions

## Step 1 — Clean raw NOAA ISD-Lite weather data

### Script

```bash
python 1_WeatherDataCleaning_07142026.py
```

### Purpose

This script cleans raw NOAA ISD-Lite hourly weather files. It:

- reads raw ISD-Lite files from the `Weather` folder;
- treats missing dry-bulb or dewpoint values as missing full weather rows;
- fills missing weather rows from the previous valid hour;
- fills leading missing rows from the next valid hour by default;
- adds missing hourly timestamps if needed;
- removes duplicate timestamps;
- creates a cleaning report for each location;
- creates one combined dry-bulb/dewpoint file for all locations.

### Main inputs

| Input | Default location | Notes |
|---|---|---|
| Raw NOAA ISD-Lite weather files | `Weather/` | Default file pattern: `*-2022` |

### Main outputs

| Output | Default location |
|---|---|
| Cleaned weather file for each location | `Weather_Cleaned/<raw_file>_cleaned.csv` |
| Cleaning report for each location | `Weather_Cleaned/<raw_file>_cleaned_report.txt` |
| Batch cleaning summary | `Weather_Cleaned/batch_cleaning_summary.csv` |
| Combined dry-bulb/dewpoint file | `Weather_Cleaned/all_locations_drybulb_dewpoint.csv` |

### Useful command-line options

```bash
python 1_WeatherDataCleaning_07142026.py \
  --input-folder Weather \
  --output-folder Weather_Cleaned \
  --pattern "*-2022" \
  --temperature-units c
```

---

## Step 2 — Calculate relative humidity and wet-bulb temperature

### Script

```bash
python 2_WBandRHCalculation_07142026.py
```

### Purpose

This script calculates relative humidity and wet-bulb temperature for every location using the cleaned dry-bulb and dewpoint data from Step 1. It uses PsychroLib with standard atmospheric pressure of `101325 Pa`.

The script also:

- converts dry-bulb temperature from °C to °F;
- converts dewpoint temperature from °C to °F;
- converts wet-bulb temperature from °C to °F;
- corrects physically inconsistent rows where dewpoint is higher than dry-bulb by setting dewpoint equal to dry-bulb.

### Main inputs

| Input | Default location |
|---|---|
| Combined dry-bulb/dewpoint file | `Weather_Cleaned/all_locations_drybulb_dewpoint.csv` |

### Main outputs

| Output | Default location |
|---|---|
| Combined DB/DP/RH/WB file | `Weather_Cleaned/all_locations_DB_DP_RH_WB.csv` |
| Dewpoint correction summary | `Weather_Cleaned/dewpoint_adjustment_summary.csv` |

---

## Step 3 — Fit load profiles and select design loads

### Script

```bash
python 3_Load_fitting_and_design_selection_07232026.py
```

### Purpose

This script processes energy simulation output files and develops load-vs-outdoor-air-temperature relationships.

It:

- reads EnergyPlus / energy simulation outputs from `Energy Simulation`;
- creates a combined load profile;
- fits combined load vs. outdoor dry-bulb temperature;
- uses a single 3rd-order polynomial when the combined-load fit is acceptable;
- uses a piecewise fallback when the original combined-load fit has low R² (LA, CA);
- fits upper-envelope linear functions for design total heating load and total cooling load;
- uses heating and cooling design OATs from `Design_conditions.csv`;
- calculates design total heating and cooling loads using the upper-envelope linear functions;
- reports the closest actual hourly datapoint as diagnostics;
- reports sensible and latent cooling loads associated with the selected cooling design condition.

### Main inputs

| Input | Default location | Notes |
|---|---|---|
| Energy simulation files | `Energy Simulation/` | Reads `.xlsx`, `.xls`, and `.csv` |
| Design condition file | `Design_conditions.csv` | Contains heating and cooling design OATs |

### Required simulation columns

The script expects columns similar to:

```text
My Design - Weather: Outdoor Drybulb (F)
My Design - Delivered Energy: Heating Delivered (main) (Btu)
My Design - Delivered Energy: Cooling Delivered (sensible) (Btu)
My Design - Delivered Energy: Cooling Delivered (total) (Btu)
My Design - Delivered Energy: Cooling Delivered (latent) (Btu)
```

### Main outputs

| Output | Default location |
|---|---|
| All-file fit summary | `Energy Simulation/Load_Fit_Results/all_files_fit_summary.csv` |
| All-file design selection summary | `Energy Simulation/Load_Fit_Results/all_files_design_condition_selection.csv` |
| Processed hourly load profile | `Energy Simulation/Load_Fit_Results/<base>_with_load_profiles.csv` |
| Per-file fit summary | `Energy Simulation/Load_Fit_Results/<base>_fit_summary.csv` |
| Per-file design-condition selection | `Energy Simulation/Load_Fit_Results/<base>_design_condition_selection.csv` |
| Combined load fit plot | `Energy Simulation/Load_Fit_Results/<base>_combined_load_fit.png` |
| Heating load fit plot | `Energy Simulation/Load_Fit_Results/<base>_total_heating_load_fit.png` |
| Cooling load fit plot | `Energy Simulation/Load_Fit_Results/<base>_total_cooling_load_fit.png` |

### Important downstream files

The two most important outputs from this step are:

```text
Energy Simulation/Load_Fit_Results/all_files_fit_summary.csv
Energy Simulation/Load_Fit_Results/all_files_design_condition_selection.csv
```

`all_files_fit_summary.csv` is used by Step 4.  
`all_files_design_condition_selection.csv` is used by Step 5.

---

## Step 4 — Update hourly input files

### Script

```bash
python 4_Update_input_files_07142026.py
```

### Purpose

This script updates the original hourly site input files using cleaned weather data and selected load-fitting equations.

It:

- reads original site input files from `Site_Input`;
- matches each file by location and building vintage/year;
- replaces old dry-bulb temperature with cleaned weather dry-bulb temperature;
- adds/updates wet-bulb temperature;
- adds/updates relative humidity;
- recalculates `Load, MBH` using the selected combined-load fit from Step 3;
- splits the load into heating and cooling using a 60°F balance temperature;
- saves updated copies to `Updated_Input_Files` without overwriting the original `Site_Input` files.

### Main inputs

| Input | Default location | Source |
|---|---|---|
| Original hourly input files | `Site_Input/*.csv` | Existing project input files |
| Cleaned weather file | `Weather_Cleaned/all_locations_DB_DP_RH_WB.csv` | Step 2 |
| Fit summary | `Energy Simulation/Load_Fit_Results/all_files_fit_summary.csv` | Step 3 |

### Main outputs

| Output | Default location |
|---|---|
| Updated hourly input files | `Updated_Input_Files/<input_file>.csv` |
| Update summary | `Updated_Input_Files/update_input_files_summary.csv` |

### Main updated columns

| Column | Description |
|---|---|
| `OAT, F` | Cleaned dry-bulb temperature |
| `OATwb, F` | Wet-bulb temperature |
| `RH` | Relative humidity, percent |
| `Load, MBH` | Recalculated combined load |
| `SH, MBH` | Heating load; equals `Load, MBH` when `OAT < 60°F`, otherwise `0` |
| `SC, MBH` | Cooling load; equals `Load, MBH` when `OAT > 60°F`, otherwise `0` |

---

## Step 5 — Auto-size HVAC equipment

### Script

```bash
python 5_HP_auto_sizing_07232026.py
```

### Purpose

This script updates HVAC equipment sizes in the site configuration file using design heating and cooling loads from Step 3.

It sizes:

- AC;
- cooling-sized ASHP (`HP_CS_sz`);
- heating-sized ASHP (`HP_HS_sz`);
- cold-climate ASHP (`ccASHP_sz`).

The current version includes an optional warm-climate ccASHP correction. When enabled, if design heating load is lower than design cooling load, the ccASHP can be sized from cooling load using `CCASHP_COOLING_SIZE_FACTOR`.

### Main inputs

| Input | Default location | Source |
|---|---|---|
| Original site configuration | `site_configurations_ph2_original.csv` | User-maintained input |
| Design selection file | `Energy Simulation/Load_Fit_Results/all_files_design_condition_selection.csv` | Step 3 |

### Main outputs

| Output | Default location |
|---|---|
| Updated site configuration | `site_configurations_ph2.csv` |
| Sizing QA log | `site_configurations_ph2_sizing_log.csv` |
| Sizing summary plot | `site_configurations_ph2_sizing_summary.png` |

### Main sizing parameters

```python
COOLING_SIZE_FACTOR_MIN = 1.15
SIZE_INCREMENT_MBH = 6.0
CCASHP_HEATING_SIZE_FACTOR_MIN = 1.00
CCASHP_HEATING_SIZE_FACTOR_PREFERRED_MAX = 1.15
CCASHP_MAX_SIZE_MBH = 60.0
CCASHP_USE_COOLING_BASED_SIZING_WHEN_COOLING_LOAD_DOMINATES = True
CCASHP_COOLING_SIZE_FACTOR = 1.15
```

### Equipment sizing logic

| Equipment | Sizing method |
|---|---|
| AC | Sizes to meet `COOLING_SIZE_FACTOR_MIN × design cooling load`, then rounds up to the nearest 6 MBH |
| CS HP | Sizes to meet `COOLING_SIZE_FACTOR_MIN × design cooling load`, then rounds up to the nearest 6 MBH |
| HS HP | Keeps existing `HP_HS_sz`, unless a hard-coded override is provided |
| ccASHP | Sizes from heating load by default; optionally sizes from cooling load when design cooling load is larger than design heating load; rounds up to the nearest 6 MBH; caps at 60 MBH |

---

## Step 6 — Run annual HVAC strategy simulations

### Script

```bash
python 6_HybHP_Modeling_08032026.py
```

### Purpose

This is the main annual simulation script. It calculates hourly and annual performance for the HVAC strategies.

It calculates:

- hourly heating and cooling energy;
- furnace gas and electricity use;
- ASHP and ccASHP electricity use;
- defrost energy;
- backup electric heat;
- annual HVAC energy consumption;
- annual operating cost;
- annual marginal operating emissions;
- annual difference from baseline;
- lifecycle-cost difference;
- peak total electricity demand;
- peak heating electricity demand;
- peak cooling electricity demand;
- peak gas demand;
- cooling load/capacity ratio diagnostics.

### Main inputs

| Input | Default location | Source |
|---|---|---|
| Updated hourly load/weather files | `Updated_Input_Files/<site_base>_<vintage>.csv` | Step 4 |
| Hourly energy/cost/emission factors | `Updated_Input_Files/Energy_factor_<site_base>.csv` | User-provided / existing project input |
| Updated site configuration | `site_configurations_ph2.csv` | Step 5 |

### Site activation

The script uses the `active` column in `site_configurations_ph2.csv`.

```text
active = 1 → run this site
active = 0 → skip this site
```

The script normally runs only active sites because:

```python
RUN_ONLY_ACTIVE_SITES = True
```

### Main per-site outputs

Each active site gets a folder under:

```text
Batch_Results_Phase 2/<site_name>/
```

Typical outputs include:

| Output | File |
|---|---|
| Hourly results | `<site_name>_Hourly_Results.csv` |
| Annual HVAC energy by fuel/end use | `Annual_HVAC_Energy_by_Fuel_and_End_Use_kBtu.csv` |
| Annual electricity by end use | `Annual_Electricity_Consumption_by_End_Use.csv` |
| Peak total electric demand | `Peak_Hourly_Total_Electricity_Demand_by_Strategy.csv` |
| Peak heating electric demand | `Peak_Hourly_Heating_Electricity_Demand_by_Strategy.csv` |
| Peak cooling electric demand | `Peak_Hourly_Cooling_Electricity_Demand_by_Strategy.csv` |
| Peak gas demand | `Peak_Hourly_Total_Gas_Demand_by_Strategy.csv` |
| Annual operating cost | `Annual_HVAC_Operating_Cost_by_Equipment_and_End_Use.csv` |
| Annual marginal emissions | `Annual_Marginal_Operating_Emissions_by_Equipment.csv` |
| Annual difference and LCC vs baseline | `Annual_Difference_and_LCC_vs_<baseline>.csv` |
| Site summary | `Data_Summary.csv` |

### Main plot outputs

The script also saves plots for annual energy, electricity use, cost, emissions, LCC, peak demand, and hourly cooling load/capacity ratio.

### Cross-site outputs

| Output | Default location |
|---|---|
| Max cooling load/capacity ratio summary | `Batch_Results_Phase 2/Max_Cooling_Load_to_Capacity_Ratio_by_Site.csv` |
| Max cooling load/capacity ratio plot | `Batch_Results_Phase 2/Max_Cooling_Load_to_Capacity_Ratio_by_Site.png` |

---

## 5. Key dependency chain

```text
Weather/*-2022
    ↓
1_WeatherDataCleaning_07142026.py
    ↓
Weather_Cleaned/all_locations_drybulb_dewpoint.csv
    ↓
2_WBandRHCalculation_07142026.py
    ↓
Weather_Cleaned/all_locations_DB_DP_RH_WB.csv
    ↓
4_Update_input_files_07142026.py
    ↓
Updated_Input_Files/*.csv

Energy Simulation/*
Design_conditions.csv
    ↓
3_Load_fitting_and_design_selection_07232026.py
    ↓
Energy Simulation/Load_Fit_Results/all_files_fit_summary.csv
    ↓
4_Update_input_files_07142026.py
    ↓
Updated_Input_Files/*.csv

Energy Simulation/*
Design_conditions.csv
    ↓
3_Load_fitting_and_design_selection_07232026.py
    ↓
Energy Simulation/Load_Fit_Results/all_files_design_condition_selection.csv
    ↓
5_HP_auto_sizing_07232026.py
    ↓
site_configurations_ph2.csv
    ↓
6_HybHP_Modeling_08032026.py

Updated_Input_Files/*.csv
Updated_Input_Files/Energy_factor_*.csv
    ↓
6_HybHP_Modeling_08032026.py
```

---

## 6. Recommended run sequence

Run the scripts from the project root folder.

```bash
python 1_WeatherDataCleaning_07142026.py
python 2_WBandRHCalculation_07142026.py
python 3_Load_fitting_and_design_selection_07232026.py
python 4_Update_input_files_07142026.py
python 5_HP_auto_sizing_07232026.py
python 6_HybHP_Modeling_08032026.py
```

---

## 7. Checks before running the final annual model

Before running Script 6, confirm the following:

1. `Updated_Input_Files` contains one updated hourly load/weather file for each active site.
2. `Updated_Input_Files` contains matching `Energy_factor_*.csv` files.
3. `site_configurations_ph2.csv` exists and has correct equipment sizes.
4. The `active` column in `site_configurations_ph2.csv` is set correctly.
5. `site_name` values in `site_configurations_ph2.csv` match the naming convention expected by Script 6.
6. There are no duplicate active `site_name` values.
7. The baseline system is either `AFUE-95%` or `AFUE-80%`.

---

