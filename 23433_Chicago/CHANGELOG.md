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
