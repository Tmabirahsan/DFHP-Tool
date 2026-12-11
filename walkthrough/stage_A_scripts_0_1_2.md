# Stage A walkthrough: scripts 0, 1, 2 (BEopt update, weather cleaning, RH/wet-bulb)

Case followed: **Chicago_IL_2022_1980_1800sqft** (Chicago O'Hare, 2022 weather, 1980 vintage, 1800 sqft).
Reviewed 2026-11-16. Source folder (read-only), called `R` below:
`C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433`

Nothing in `R` was run or changed. All checks used read-only helper scripts in
`...\23433_Hybrid_Heating_Tool\scratch\` (`check_stage_A_weather.py`, `check_stage_A_beopt.py`,
`check_stage_A_script0_flow.py`, `check_stage_A_cached_values.py`, plus `*_output.txt` logs).

> Note: `R\.venv` is broken on this PC. `pyvenv.cfg` points to
> `C:\Users\MKong\AppData\Local\Python\pythoncore-3.14-64\python.exe` (previous owner's machine).
> Checks were run with `uv run --no-project --python 3.13 --with pandas --with psychrolib --with openpyxl`.

---

## 0. Data flow for the Chicago 1800 sqft case

```
BEopt (GUI, by hand) ── Chicago,IL-1800sqft_1980 RD.BEopt (7z project, 3/18)
        │  export hourly results + paste into workbook BY HAND
        ▼
Energy Simulation\1800sqft\Chicago,IL-1800sqft_1980 RD.xlsx   (8/2/2026, sheet "Plot Data", 8760 rows)
        │  script 0 does NOT touch 1800sqft (only 2400/3000)        ──► read by script 3 (pd.read_excel)

NOAA ISD-Lite (UTC!) ── Weather\Chicago_725300-94846-2022   (3/18/2026, 8760 rows)
        │  script 1
        ▼
Weather_Cleaned\Chicago_725300-94846-2022_cleaned.csv (+ _cleaned_report.txt)   (7/14 20:37)
Weather_Cleaned\all_locations_drybulb_dewpoint.csv   (wide, Chicago_drybulb_c / Chicago_dewpoint_c)
Weather_Cleaned\batch_cleaning_summary.csv
        │  script 2
        ▼
Weather_Cleaned\all_locations_DB_DP_RH_WB.csv  (Chicago_drybulb_c/_f, _dewpoint_c/_f, _RH_percent, _wetbulb_c/_f)  (7/14 20:43)
Weather_Cleaned\dewpoint_adjustment_summary.csv
        │  read by script 4 (WEATHER_FILE, line 50) — pasted ROW-BY-ROW onto the BEopt hours (lines 544-563)
```

Two different weather sources meet downstream:
* Script 3 fits load vs. **BEopt's own outdoor dry-bulb** (`My Design - Weather: Outdoor Drybulb (F)`, script 3 line 96).
* Script 4 replaces OAT/WB/RH with **2022 ISD-Lite** from script 2's file.

---

## 1. Script 0 — `0_Update_all_beopt_simulation_data.py` (modified 10/27/2026)

### Purpose
Copies seven hourly result columns from a BEopt raw CSV export into the matching `* RD.xlsx`
"Plot Data" sheet, leaving the sheet's formula columns alone.

### Inputs / outputs (all relative to the script folder via `Path(__file__)`, line 16-17)
| What | Path pattern | Line |
|---|---|---|
| Workbooks to update | `Energy Simulation\<size>\* RD.xlsx` (stem ends with " RD") | 485-517 |
| Raw BEopt CSV | `Energy Simulation\<size>\Raw Data\<same base name>.csv` (e.g. `Chicago,IL-2400sqft_1980.csv`) | 486, 278-302 |
| Output (default) | `Energy Simulation\<size>\Updated Simulation Data\<same name> RD.xlsx` | 37, 461-470 |
| Output if `OVERWRITE_ORIGINALS=True` | overwrites the original RD.xlsx | 461-462 |

Sizes: `BUILDING_SIZES = ["3000sqft"]` (line 23, hand-edited); `valid_sizes = {"2400sqft","3000sqft"}` (lines 581-584).
**1800sqft is not supported**, and `Energy Simulation\1800sqft\` has no `Raw Data` folder.
So for our Chicago 1800 case, script 0 does nothing.

### Key logic
1. Raw CSV: row 1 = names, row 2 = units, row 3+ = data (lines 43-45). Drops blank rows and requires exactly
   8760 rows (`EXPECTED_HOURS`, lines 32, 150).
2. Finds each of the 7 raw headers by exact name (must appear once) (lines 164-196).
3. Finds the target headers in the first 20 rows of "Plot Data", all on the same row (lines 199-229, 402-415).
4. Writes values cell by cell under the header (lines 418-433). Mapping (lines 59-80):
   Heating Delivered (main) Btu, Cooling Delivered sensible/latent Btu, Site Heating (G) Btu,
   Site Cooling (E) kWh, Source Cooling (E) Btu, Source Heating (G) Btu.
5. Counts formulas in "Cooling Delivered (total)" and warns if fewer than 8760 (lines 330-357).
6. Sets Excel to recalc on open (lines 453-458) and saves with openpyxl.

Not copied: `Outdoor Drybulb`, indoor temp, setpoints, Date/Time.

### Checks on disk
| File | Rows | Notes |
|---|---|---|
| `1800sqft\Chicago,IL-1800sqft_1980 RD.xlsx` (8/2/2026) | 8760 data rows, header row 1 | Sheets: Sheet4, Plot Data, Sheet1. Columns A-R incl. formulas `Heating Load` / `Cooling Load` / `Net Load (Btu)`. Two stray numeric headers (`34058.9`, `18292.22`) in the header row, probably peak values typed next to the table. |
| — OAT (F) | min -8.55, max 94.51, mean 49.98 | Identical (max diff 0) to the 2400/3000 sqft Chicago 1980 raw CSV OAT, so all sizes used the same BEopt weather file. |
| — Heating Delivered (main) (Btu) | min **-12.8**, max 38,759, annual 52.8 MBtu | Small negative values exist; the `Heating Load` formula (G>0 and OAT<60) excludes them. |
| — Site Heating (G) (Btu) | max 61,242, annual 84.4 MBtu | Delivered/site = 0.63 annually. This includes the hours above 60 F and the fan/pilot pattern. Worth a look in stage B. |
| — Date/Time | 2021-01-01 01:00 → 2022-01-01 00:00 | BEopt placeholder year; hour-ending stamps. `Hours since 00:00 Jan 1` = 0.5…8759.5. |
| `2400sqft` and `3000sqft` Chicago 1980 top-level RD.xlsx | 8760 | Heating and OAT match their raw CSVs exactly (max diff 0). |
| `2400sqft\Updated Simulation Data\` | 26 files (8/19) | Script 0 output. Formula columns have **no cached values** (see A0-3). |
| `3000sqft\Updated Simulation Data\` | **0 files** | But the top-level 3000 workbooks already match the raw CSVs, so they were either updated with `OVERWRITE_ORIGINALS=True` or copied over by hand. |
| `1800sqft\` | 25 RD.xlsx (13 sites × 2 = 26 expected) | `Minneapolis, MN -1800sqft_IECC2006 RD.xlsx` is missing. Names are inconsistent: `Port Huron. MI`, `Toronto, Canada - 1800sqft`, `Chicago,IL-` (no space). |

BEopt weather vs. 2022 ISD-Lite (Chicago): hourly correlation at lag 0 is 0.745, mean absolute
difference 12.0 F, and the first hour is 18.7 F vs 42.1 F. **The BEopt loads were not simulated with 2022 weather.**
The BEopt run most likely used the default TMY3 file for O'Hare; this still needs to be confirmed inside the .BEopt project.
Correlation peaks at lag +6 h (0.790). That fits ISD being in UTC and BEopt in local standard time (see A1-1).

---

## 2. Script 1 — `1_WeatherDataCleaning_07142026.py` (modified 8/31/2026)

### Purpose
Cleans NOAA ISD-Lite hourly files for each location. It fills missing values, makes sure all 8760 hours
exist, and writes one cleaned CSV and one report per site, plus a combined DB/DP file for all sites.

### Inputs / outputs (CLI args with relative defaults, so it must be run with CWD = `R`)
| What | Path | Line |
|---|---|---|
| Input | `Weather\*-2022` (e.g. `Weather\Chicago_725300-94846-2022`, no extension) | 492-506, 327-348 |
| Per-site cleaned | `Weather_Cleaned\Chicago_725300-94846-2022_cleaned.csv` | 447, 457 |
| Per-site report | `Weather_Cleaned\Chicago_725300-94846-2022_cleaned_report.txt` | 448, 458 |
| Batch summary | `Weather_Cleaned\batch_cleaning_summary.csv` | 632-633 |
| Combined | `Weather_Cleaned\all_locations_drybulb_dewpoint.csv` (wide, °C, columns `<Loc>_drybulb_c`, `<Loc>_dewpoint_c`) | 522-528, 641-642 |

### Key logic
1. Reads 12 whitespace-separated integer columns (`year month day hour T×10 Td×10 SLP×10 wdir ws×10 sky P1h×10 P6h×10`)
   (lines 25-38, 62-93). Builds `datetime` straight from year/month/day/hour. **No timezone is attached and no UTC→local shift is made.**
2. Year is taken from the file and must be a single year (lines 95-100). Expected index = Jan 1 00:00 to Dec 31 23:00 of
   that year, hourly (lines 102-108). This gives 8760 rows for 2022, but would give 8784 for a leap year.
3. Duplicate timestamps: keeps the first (lines 134-137).
4. If T or Td = -9999, the whole row's data columns are set to NA (lines 151-157). Other -9999 values are set to NA cell by cell (line 162).
5. Reindexes to the full year, inserting missing hours (lines 164-172).
6. Forward-fills all data columns with **no limit on gap length** (line 181), then back-fills leading NAs (lines 186-190, default `--leading-fill next`).
7. Reports rows with Td > T but does not change them (lines 196-204).
8. Unscaled columns (`air_temp_c` etc.) are added only with `--add-unscaled-columns`. That flag was not used for the files on disk (report: "Added unscaled physical-unit columns: False").
9. The combined file always divides by 10 to get °C (lines 387-388). Location prefix is the name before the last `_`, with non-alphanumerics changed to `_` (e.g. `Washington_DC`) (lines 351-369).

### Checks on disk (Chicago)
* Raw: 8760 rows, 0 × -9999 in T and Td, T range -22.2…36.7 °C.
* Report (`..._cleaned_report.txt`): 8760 raw = 8760 cleaned, 0 missing hours, 0 duplicates. Aux -9999 counts: SLP 122,
  wdir 97, sky 4509, P1h 206, P6h 8366. 0 rows with Td > T.
* Cleaned CSV: 8760 rows, 2022-01-01 00:00 → 2022-12-31 23:00, 0 NaN, 0 inserted. T and Td match raw exactly in all 8760 rows. 0 leftover -9999.
  Precip contains ISD "trace" code -1 (P1h 881 rows, P6h 3642 rows). Row 0 P6h = -1 comes from the back-fill.
* Combined file: 8760 × 27 (13 sites). Chicago DB equals cleaned/10 in all rows, 0 NaN.
* Batch summary for Chicago: success, `leading_rows_filled_from_next = 6` (aux columns only).
* Other sites, for context: Bend is missing 510 h, Marquette 205 h, Montreal 54 h, Toronto 49 h, Vancouver 40 h, all forward-filled.
  Bend, Marquette, Port Huron, Montreal and Vancouver have aux columns that are entirely missing (the summary shows 8760 "leading rows" and remaining NA > 0).

---

## 3. Script 2 — `2_WBandRHCalculation_07142026.py` (modified 6/16/2026)

### Purpose
For every location in the combined file, compute RH and wet-bulb from dry-bulb and dew point, add °F columns, and save.

### Inputs / outputs (relative to CWD, line 25, so it must be run from `R`)
| What | Path | Line |
|---|---|---|
| Input | `Weather_Cleaned\all_locations_drybulb_dewpoint.csv` | 27 |
| Output | `Weather_Cleaned\all_locations_DB_DP_RH_WB.csv` (per site: `_drybulb_c, _drybulb_f, _dewpoint_c, _dewpoint_f, _RH_percent, _wetbulb_c, _wetbulb_f`) | 28, 198-228 |
| Output | `Weather_Cleaned\dewpoint_adjustment_summary.csv` | 231-232 |

### Key logic
1. PsychroLib in SI units (line 19). **Constant pressure 101,325 Pa for every site** (line 46).
2. Finds sites from the `*_drybulb_c` columns (lines 124-129).
3. Where Td > T, sets Td = T in place (lines 83-112). For Chicago this happened 0 times (Montreal 1, Vancouver 42).
4. `RH = GetRelHumFromTDewPoint(T, Td)×100`. `WB = GetTWetBulbFromTDewPoint(T, Td, P)` (lines 52-72, 171-187).
5. °F = °C×9/5+32 (lines 75-80, 189-192).
6. The script content is identical to `Archive code\2_WBandRHCalculation_06162026.py`. Only the filename date changed.

### Checks on disk (Chicago columns of `all_locations_DB_DP_RH_WB.csv`, 8760 × 92)
| Column | min | max | mean | NaN |
|---|---|---|---|---|
| drybulb_c | -22.2 | 36.7 | 10.78 | 0 |
| drybulb_f | -7.96 | 98.06 | 51.40 | 0 |
| dewpoint_c | -27.2 | 24.4 | 3.89 | 0 |
| RH_percent | 14.5 | 96.5 | 63.9 | 0 |
| wetbulb_c | -22.70 | 26.45 | 7.27 | 0 |
| wetbulb_f | -8.86 | 79.60 | 45.08 | 0 |

* °F conversion is exact (max error 1e-14). No hour has WB < DP or WB > DB.
* Hours with DB < 0 F: 47. Below 17 F: 514. Below 47 F: 3843. HDD65 from hourly data ≈ 6227 °F·day.
* Hand recompute (PsychroLib 2.5.0) at rows 0, 500, 2000, 4500, 8759: RH and WB match the file to 3 decimals.
  With O'Hare station pressure (≈98.9 kPa at 205 m) WB changes by only 0.01-0.04 °C, so this does not matter for Chicago.
* **UTC evidence:** mean DB by file hour-of-day is coldest at hour 11 and warmest at hour 21.
  Real Chicago is coldest around 05-06 and warmest around 15 local, so the file hours are UTC (CST = UTC-6).

### File-date order
Raw Weather (3/18) < cleaned (7/14 20:37) < combined RH/WB (7/14 20:43): correct order.
Script 1 was modified 8/31, after its outputs. The diff against `Archive code\1_WeatherDataCleaning_06172026.py` shows only a
header comment changed, so the outputs still match the current code. Script 2 (6/16) is older than its output. OK.

---

## 4. Validation findings

| ID | Rating | Finding | Where |
|---|---|---|---|
| A1-1 | **High** | **ISD-Lite hours are UTC and are never converted to local time.** The file is labelled 2022-01-01 00:00…12-31 23:00 UTC, which is 2021-12-31 18:00…2022-12-31 17:00 CST. Script 4 pastes weather onto the BEopt rows **by position** (local standard time), so the 2022 OAT/WB/RH sit 6 h late against the loads for Chicago (5 h for EST sites, 8 h for Bend/LA/Vancouver). Proven by the diurnal profile (coldest at UTC 11 = 05 CST) and by the BEopt-vs-ISD correlation peaking at a +6 h lag. Annual totals and HDD are unaffected. Hourly coincidence matters wherever downstream scripts pair the hourly load with hourly OAT (HP capacity/COP vs load, switchover hours, hourly price or emission factors). Fix: shift by the station UTC offset (CST = UTC-6, no DST, to match EnergyPlus standard time) and take the last 6 h from the 2023 ISD file, or use EPW/AMY data. | script 1 lines 80-83, 102-108; script 4 lines 544-563 |
| A0-1 | **High** (for this case) | **The BEopt loads were simulated with a different weather year (most likely TMY), not 2022.** BEopt OAT vs 2022 ISD: r = 0.745, MAE 12 F, mean 49.98 vs 51.40 F. Script 3 fits load vs. BEopt OAT, and script 4 then swaps in 2022 OAT. That can work by design (fit load = f(OAT), then apply to 2022), but it has to be stated and checked: hourly loads from the BEopt run must not be paired with 2022 OAT as if they were the same hour. Stage B should confirm which load series reaches script 6. | script 3 line 96; script 4 lines 561-563 |
| A0-2 | Med | **Script 0 cannot process 1800 sqft.** `valid_sizes` has only 2400/3000, and `1800sqft\Raw Data` does not exist. The Chicago 1800 1980 RD.xlsx (8/2) was filled by hand and cannot be traced back to a raw BEopt export. Its OAT matches the 2400/3000 runs, but the 1800 heating columns are unverified. | script 0 lines 23, 581-597 |
| A0-3 | Med | **Script 0 output does not feed script 3 automatically.** The default `OVERWRITE_ORIGINALS=False` writes to `Updated Simulation Data\`, but script 3 reads `Energy Simulation\<size>\*.xlsx` directly. Also, openpyxl-saved files have **no cached values** in the formula columns (`Cooling Delivered (total)`, `Heating Load`, `Cooling Load`, `Net Load`: verified empty in the 2400 Updated workbook). `pd.read_excel` in script 3 (line 173) would read them as blank until the workbook is opened and saved in Excel. Someone did this by hand for 2400 (top-level files dated 9/1 have cached values) and for 3000 (Updated folder is empty, but the top-level files match raw). This manual step is undocumented. | script 0 lines 37, 453-470; script 3 lines 73-79, 173 |
| A0-4 | Med | Script 0 never checks the units row (`RAW_CSV_UNIT_ROW` is defined but unused), so a kBtu/Btu or kWh/Btu change in a BEopt export would pass silently. Units in the current Chicago 2400 raw file are Btu / Btu / kWh, matching the headers. | script 0 lines 44, 118-161 |
| A0-5 | Med | Script 0 does not copy `Outdoor Drybulb` (or indoor temp/setpoints). If BEopt is re-run with a different weather file, script 3 would fit new loads against the old OAT still in the workbook. It is consistent today (OAT max diff 0). | script 0 lines 59-80 |
| A1-2 | Med | Forward-fill has no gap limit, so long outages become flat-lined temperature (Bend 510 h, Marquette 205 h). Not an issue for Chicago (0 gaps). Consider `limit=` plus linear interpolation for short gaps. | script 1 line 181 |
| A12-1 | Med | All paths are relative to the current working directory (`Weather`, `Weather_Cleaned`). Scripts 1, 2 and 4 must be launched from `R`, and launching them elsewhere silently reads or creates folders there. `.venv` is broken (points to MKong's Python 3.14), so a new user cannot run the pipeline as-is. | script 1 lines 494, 499; script 2 line 25; `.venv\pyvenv.cfg` |
| A2-1 | Low (Chicago) / Med (Bend) | Wet-bulb uses sea-level pressure for every site. Chicago error ≤ 0.04 °C. Bend (~1100 m, ≈89 kPa) will have a larger WB error, which affects cooling-capacity curves if they use WB. RH is not affected. | script 2 line 46 |
| A1-3 | Low | Leap year would give 8784 rows. Script 0 hard-requires 8760, and script 4 checks equal length, so a leap-year weather file would fail downstream (fails loudly, not silently). | script 1 lines 102-108; script 0 line 32 |
| A1-4 | Low | ISD trace precip code -1 is left as -1 (→ -0.1 mm if unscaled). Aux columns are not used downstream as far as stage A can see. | script 1 line 162 |
| A1-5 | Low | The summary column `leading_rows_filled_from_next` counts rows with *any* NA in *any* column, so 8760 for Bend etc. looks alarming but only means one aux column is entirely empty. | script 1 lines 184, 464 |
| A1-6 | Low | Year pattern `*-2022` is hard-coded in the CLI default, and the filename dates (`_07142026`) don't match file contents/dates (script 2 = 06/16 archive copy). | script 1 lines 327, 505 |
| A2-2 | Low | Td>T clipping is done in place and only a count is saved (no timestamps). Chicago 0. | script 2 lines 83-112 |
| A0-6 | Low | 1800sqft folder: 25 of 26 workbooks (Minneapolis IECC2006 missing). Inconsistent names (`Port Huron. MI`, `Toronto, Canada - 1800sqft`, `Chicago,IL-`) depend on script 3's keyword matching. Chicago 1800 1980 heating has small negative values (min -12.8 Btu). | `Energy Simulation\1800sqft\` |

### Suggested next checks (stage B)
1. Open `Chicago,IL-1800sqft_1980 RD.BEopt` in BEopt and note the EPW name (confirms A0-1).
2. In script 4's output for Chicago, confirm the first rows show OAT = 2022-01-01 00 UTC values (42.08 F, 41.00 F, …) pasted onto BEopt hour 1. That would show the 6 h offset reaching the model.
3. Trace which load series (BEopt hourly or fitted-curve × 2022 OAT) feeds script 6.
