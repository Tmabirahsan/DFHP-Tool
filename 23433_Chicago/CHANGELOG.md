# Project 23433 model change log

Every change to the modeling scripts is logged here, newest first. Each change has an ID (C01, C02, ...), one git
commit whose message starts with that ID, and a before/after comparison produced by `validation/run_case.py`.

**Baseline** (`validation/baseline/`): outputs of Scripts 5 and 6 as of commit `af65831` (Initial commit), for
Chicago_IL_2022_1980_1800sqft. They were regenerated from the unmodified scripts and match the committed
`Batch_Results_Phase 2` outputs exactly. (The committed `Data_Summary.csv` was hand-edited on 10/22, so the
baseline uses the regenerated copy.)

**How to reproduce a comparison** (from the `23433_Chicago` folder):

```
python validation/run_case.py --label C01 --run-sizing
```

Results go to `validation/<ID>/`: `sizes.csv`, `comparison.csv`, `comparison.md` and the summary CSVs. Each
comparison is cumulative: it compares the code as of that change against the original baseline.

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
