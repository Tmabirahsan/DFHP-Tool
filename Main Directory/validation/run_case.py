"""Run the sizing (Script 5) and engine (Script 6) for selected sites and compare to the frozen baseline.

Used to fill the "Impact" section of each CHANGELOG.md entry with reproducible numbers.

Usage (from the "Main Directory" folder):
    python validation/run_case.py --label C01 --run-sizing
    python validation/run_case.py --label C04 --sites Chicago_IL_2022_1980_1800sqft

What it does:
1. Copies the scripts and inputs into validation/_work/<label>/ (git-ignored), so the
   project folders are never overwritten.
2. With --run-sizing, runs Script 5 there to rebuild site_configurations_ph2.csv;
   otherwise it uses the project's current site_configurations_ph2.csv.
3. Runs Script 6 for the selected sites only (plots off).
4. Saves the summary CSVs (not the 90 MB hourly file) to validation/<label>/results/<site>/,
   the equipment sizes to validation/<label>/sizes.csv, and before/after tables
   (comparison.csv, comparison.md) against validation/baseline/.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
VALIDATION = PROJECT / "validation"
BASELINE = VALIDATION / "baseline"

SCRIPT5 = "5_HP_auto_sizing_09242026.py"
SCRIPT6 = "6_HybHP_Modeling_09282026.py"
SITE_CONFIG = "site_configurations_ph2.csv"
RUN_CONFIG = "site_configurations_run.csv"  # active=1 only for the selected sites
DEFAULT_SITES = ["Chicago_IL_2022_1980_1800sqft"]

SIZE_COLS = ["Furnace_sz", "AC_sz", "HP_CS_sz", "HP_HS_sz", "ccASHP_sz", "COPKing_sz", "MildMaster_sz"]
COST_COLS = [
    "AC_SEER14_total_cost_USD", "HP_CS_total_cost_USD", "HP_HS_total_cost_USD",
    "ccASHP_total_cost_USD", "COPKing_total_cost_USD", "MildMaster_total_cost_USD",
]
METRICS = {
    "Annual_Gas_kBtu": "Gas (kBtu)",
    "Annual_Total_Electricity_kWh": "Elec (kWh)",
    "Annual_HP_Heating_kWh": "HP heating (kWh)",
    "Annual_Backup_Heater_kWh": "Backup (kWh)",
    "Annual_Defrost_kWh": "Defrost (kWh)",
    "Cooling_kWh": "Cooling (kWh)",
    "Total_Annual_Cost_USD": "Cost ($/yr)",
    "Total_Annual_Emissions_lbs_CO2": "CO2 (lb/yr)",
    "Total_Installed_Cost_USD": "Installed ($)",
    "Incremental_Life_Cycle_Cost_vs_Baseline_USD": "15-yr cost vs AFUE-95 ($)",
    "Annual_Peak_Total_Electricity_Demand_kW": "Peak elec (kW)",
}
COOLING_KWH_COLS = [
    "Annual_AC_Cooling_kWh", "Annual_HP_CS_Cooling_kWh", "Annual_HP_HS_Cooling_kWh",
    "Annual_ccASHP_Cooling_kWh", "Annual_COPKing_Cooling_kWh", "Annual_MildMaster_Cooling_kWh",
]


def copy_inputs(work: Path, run_sizing: bool) -> None:
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for name in (SCRIPT5, SCRIPT6, SITE_CONFIG, "site_configurations_ph2_original.csv"):
        shutil.copy2(PROJECT / name, work / name)
    shutil.copytree(PROJECT / "Updated_Input_Files", work / "Updated_Input_Files")
    if run_sizing:
        fit = Path("Energy Simulation") / "Load_Fit_Results_All_Sizes"
        shutil.copytree(PROJECT / fit, work / fit)


def run_sizing(work: Path) -> None:
    subprocess.run([sys.executable, SCRIPT5], cwd=work, check=True, stdout=subprocess.DEVNULL)


def run_engine(work: Path, sites: list[str]) -> None:
    # Write a separate run copy so site_configurations_ph2.csv (Script 5 output) is left as produced.
    config = pd.read_csv(work / SITE_CONFIG, encoding="utf-8-sig")
    config["active"] = config["site_name"].isin(sites).astype(int)
    config.to_csv(work / RUN_CONFIG, index=False, encoding="utf-8-sig")

    spec = importlib.util.spec_from_file_location("engine6", work / SCRIPT6)
    engine = importlib.util.module_from_spec(spec)
    sys.modules["engine6"] = engine  # needed by @dataclass inside Script 6
    old_cwd = os.getcwd()
    os.chdir(work)
    try:
        spec.loader.exec_module(engine)
        engine.PLOT_OUTPUTS = False
        engine.SITE_CONFIG_FILE = Path(RUN_CONFIG)
        engine.main()
    finally:
        os.chdir(old_cwd)


def load_summary(folder: Path) -> pd.DataFrame:
    summary = pd.read_csv(folder / "Data_Summary.csv")
    summary["Cooling_kWh"] = summary[[c for c in COOLING_KWH_COLS if c in summary]].sum(axis=1)
    return summary.set_index("Strategy")[list(METRICS)]


def compare(label: str, sites: list[str], work: Path, before_label: str | None = None) -> None:
    out = VALIDATION / label
    out.mkdir(parents=True, exist_ok=True)

    config = pd.read_csv(work / SITE_CONFIG, encoding="utf-8-sig")
    base_config = pd.read_csv(BASELINE / SITE_CONFIG, encoding="utf-8-sig")
    keep = ["site_name"] + SIZE_COLS + COST_COLS
    sizes = base_config[keep].merge(config[keep], on="site_name", suffixes=("_before", "_after"))
    sizes.to_csv(out / "sizes.csv", index=False)

    rows, md = [], [f"# {label}: before/after vs baseline\n"]
    for site in sites:
        src = work / "Batch_Results_Phase 2" / site
        dst = out / "results" / site
        dst.mkdir(parents=True, exist_ok=True)
        for f in src.glob("*.csv"):
            if not f.name.endswith("_Hourly_Results.csv"):
                shutil.copy2(f, dst / f.name)

        before_root = BASELINE if before_label is None else VALIDATION / before_label
        before = load_summary(before_root / "results" / site)
        after = load_summary(dst)
        s = sizes[sizes.site_name == site].iloc[0]
        md.append(f"## {site}\n")
        md.append("| Equipment | Size before (MBH) | Size after (MBH) |\n| --- | --- | --- |")
        for c in SIZE_COLS:
            md.append(f"| {c} | {s[c + '_before']:g} | {s[c + '_after']:g} |")
        md.append("")

        header = ["Strategy"] + [f"{v} before" for v in METRICS.values()] + [f"{v} after" for v in METRICS.values()]
        for strategy in before.index:
            b, a = before.loc[strategy], after.loc[strategy]
            rows.append({"site": site, "Strategy": strategy,
                         **{f"{k}_before": b[k] for k in METRICS},
                         **{f"{k}_after": a[k] for k in METRICS},
                         **{f"{k}_change": a[k] - b[k] for k in METRICS}})
        md.append("| Strategy | " + " | ".join(METRICS.values()) + " |")
        md.append("| --- |" + " --- |" * len(METRICS))
        for strategy in before.index:
            b, a = before.loc[strategy], after.loc[strategy]
            cells = []
            for k in METRICS:
                if abs(a[k] - b[k]) < 0.5:
                    cells.append(f"{a[k]:,.0f}")
                else:
                    cells.append(f"{b[k]:,.0f} → {a[k]:,.0f}")
            md.append(f"| {strategy} | " + " | ".join(cells) + " |")
        md.append("")

    pd.DataFrame(rows).to_csv(out / "comparison.csv", index=False)
    (out / "comparison.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {out / 'comparison.md'}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--label", required=True, help="Change ID, e.g. C01")
    p.add_argument("--sites", nargs="+", default=DEFAULT_SITES)
    p.add_argument("--run-sizing", action="store_true", help="Re-run Script 5 before Script 6")
    p.add_argument("--before", default=None,
                   help="Compare against validation/<label>/results instead of the baseline (e.g. C03)")
    args = p.parse_args()

    work = VALIDATION / "_work" / args.label
    copy_inputs(work, args.run_sizing)
    if args.run_sizing:
        run_sizing(work)
    run_engine(work, args.sites)
    compare(args.label, args.sites, work, args.before)


if __name__ == "__main__":
    main()
