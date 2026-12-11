"""Read-only, independent hand-check of scripts 3, 4, 5 for Chicago_IL_2022_1980_1800sqft.

This script does NOT import the pipeline scripts and never writes into the
SharePoint folder R. It only reads files from R and prints results.
"""
from pathlib import Path

import numpy as np
import pandas as pd

R = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")

XLSX = R / "Energy Simulation" / "1800sqft" / "Chicago,IL-1800sqft_1980 RD.xlsx"
FIT_DIR = R / "Energy Simulation" / "1800sqft" / "Load_Fit_Results"
ON_DISK_FIT = FIT_DIR / "Chicago,IL-1800sqft_1980 RD_fit_summary.csv"
ON_DISK_DESIGN = FIT_DIR / "Chicago,IL-1800sqft_1980 RD_design_condition_selection.csv"
ALL_SIZE_FIT = R / "Energy Simulation" / "Load_Fit_Results_All_Sizes" / "all_files_fit_summary.csv"
ALL_SIZE_DESIGN = R / "Energy Simulation" / "Load_Fit_Results_All_Sizes" / "all_files_design_condition_selection.csv"
OLD_DESIGN = R / "Energy Simulation" / "Load_Fit_Results" / "all_files_design_condition_selection.csv"
UPDATED_HOURLY = R / "Updated_Input_Files" / "1800sqft" / "Chicago_IL_2022_1980_1800sqft.csv"
OLD_UPDATED_HOURLY = R / "Updated_Input_Files" / "Chicago_IL_2022_1980.csv"
SITE_INPUT = R / "Site_Input" / "Chicago_IL_2022_1980.csv"
WEATHER = R / "Weather_Cleaned" / "all_locations_DB_DP_RH_WB.csv"
SIZING_LOG = R / "site_configurations_ph2_sizing_log.csv"

OAT_COL = "My Design - Weather: Outdoor Drybulb (F)"
HEAT_COL = "My Design - Delivered Energy: Heating Delivered (main) (Btu)"
COOL_COL = "My Design - Delivered Energy: Cooling Delivered (total) (Btu)"
SENS_COL = "My Design - Delivered Energy: Cooling Delivered (sensible) (Btu)"


def section(title):
    """Print a section divider."""
    print()
    print("=" * 90)
    print(title)
    print("=" * 90)


def fit_through_zero_at_60(x, y, order):
    """Least-squares polynomial in u = OAT-60 with no constant, returned in OAT basis."""
    # Keep only finite pairs
    keep = np.isfinite(x) & np.isfinite(y)
    x_fit = x[keep]
    y_fit = y[keep]
    # Build the design matrix with columns u^order ... u^1
    u = x_fit - 60.0
    columns = []
    for power in range(order, 0, -1):
        columns.append(u ** power)
    design = np.column_stack(columns)
    # Solve least squares
    solution = np.linalg.lstsq(design, y_fit, rcond=None)
    centered = solution[0]
    # Convert p(u) back to p(OAT) by substituting u = OAT - 60
    centered_poly = np.poly1d(np.append(centered, 0.0))
    shift = np.poly1d([1.0, -60.0])
    oat_poly = centered_poly(shift)
    coeffs = oat_poly.c
    # R2 on the fitted points
    predicted = np.polyval(coeffs, x_fit)
    ss_res = np.sum((y_fit - predicted) ** 2)
    ss_tot = np.sum((y_fit - y_fit.mean()) ** 2)
    r2 = 1 - ss_res / ss_tot
    return coeffs, r2


def upper_envelope_line(x, y):
    """Tight upper-envelope line: brute-force slope search, intercept = max(y - m*x)."""
    # Keep only finite pairs
    keep = np.isfinite(x) & np.isfinite(y)
    x_fit = x[keep]
    y_fit = y[keep]
    # Coarse grid of slopes, then refine around the best one
    best_slope = 0.0
    best_cost = np.inf
    slopes = np.linspace(-5.0, 5.0, 20001)
    for slope in slopes:
        intercept = np.max(y_fit - slope * x_fit)
        gap = slope * x_fit + intercept - y_fit
        cost = np.mean(gap ** 2)
        if cost < best_cost:
            best_cost = cost
            best_slope = slope
    fine = np.linspace(best_slope - 0.001, best_slope + 0.001, 2001)
    for slope in fine:
        intercept = np.max(y_fit - slope * x_fit)
        gap = slope * x_fit + intercept - y_fit
        cost = np.mean(gap ** 2)
        if cost < best_cost:
            best_cost = cost
            best_slope = slope
    best_intercept = np.max(y_fit - best_slope * x_fit)
    return best_slope, best_intercept


def evaluate_two_piece(oat_values, heat_coeffs, cool_coeffs):
    """Evaluate the two-piece load: heating branch below 60 F, cooling above, 0 at 60 F."""
    loads = []
    for t in oat_values:
        if t < 60.0:
            value = np.polyval(heat_coeffs, t)
        elif t > 60.0:
            value = np.polyval(cool_coeffs, t)
        else:
            value = 0.0
        loads.append(value)
    return np.array(loads)


def round_up(value, step):
    """Round value up to the next multiple of step, e.g. 50.3 with step 5 -> 55."""
    return float(np.ceil(value / step) * step)


def main():
    """Run every check and print the results."""
    # ------------------------------------------------------------------
    section("1. Raw BEopt hourly data for Chicago 1980 1800 sqft")
    # ------------------------------------------------------------------
    raw = pd.read_excel(XLSX, sheet_name="Plot Data")
    print("rows:", len(raw))
    beopt_oat = pd.to_numeric(raw[OAT_COL], errors="coerce").to_numpy(dtype=float)
    heat_kbtu = pd.to_numeric(raw[HEAT_COL], errors="coerce").to_numpy(dtype=float) / 1000.0
    cool_kbtu = pd.to_numeric(raw[COOL_COL], errors="coerce").to_numpy(dtype=float) / 1000.0
    sens_kbtu = pd.to_numeric(raw[SENS_COL], errors="coerce").to_numpy(dtype=float) / 1000.0
    print("BEopt OAT range (F):", beopt_oat.min(), "to", beopt_oat.max(), "| mean", round(beopt_oat.mean(), 2))
    print("annual heating delivered (kBtu):", round(np.nansum(heat_kbtu), 1))
    print("annual total cooling delivered (kBtu):", round(np.nansum(cool_kbtu), 1))
    print("annual sensible cooling delivered (kBtu):", round(np.nansum(sens_kbtu), 1))
    imax = int(np.nanargmax(heat_kbtu))
    print("peak hourly heating:", round(heat_kbtu[imax], 2), "kBtu/h at OAT", beopt_oat[imax])
    imax_c = int(np.nanargmax(cool_kbtu))
    print("peak hourly total cooling:", round(cool_kbtu[imax_c], 2), "kBtu/h at OAT", beopt_oat[imax_c])
    print("hours heating>0:", int((heat_kbtu > 0).sum()), "| hours cooling>0:", int((cool_kbtu > 0).sum()))
    print("heating kBtu at OAT>=60 (dropped by split):", round(heat_kbtu[beopt_oat >= 60].sum(), 1))
    print("cooling kBtu at OAT<60 (dropped by split):", round(cool_kbtu[beopt_oat < 60].sum(), 1))
    print("hours OAT<60 with zero heating:", int(((beopt_oat < 60) & (heat_kbtu <= 0)).sum()))
    print("hours OAT>60 with zero cooling:", int(((beopt_oat > 60) & (cool_kbtu <= 0)).sum()))

    # ------------------------------------------------------------------
    section("2. Independent refit vs script-3 outputs on disk")
    # ------------------------------------------------------------------
    # Heating branch: heating>0 and OAT<60, 3rd order through (60,0)
    heat_branch_y = np.where((heat_kbtu > 0) & (beopt_oat < 60), heat_kbtu, np.nan)
    heat_coeffs_new, heat_r2_new = fit_through_zero_at_60(beopt_oat, heat_branch_y, 3)
    # Cooling branch: cooling>0 and OAT>60, 2nd order through (60,0)
    cool_branch_y = np.where((cool_kbtu > 0) & (beopt_oat > 60), cool_kbtu, np.nan)
    cool_coeffs_new, cool_r2_new = fit_through_zero_at_60(beopt_oat, cool_branch_y, 2)

    disk_fit = pd.read_csv(ON_DISK_FIT)
    sel = disk_fit[disk_fit["Selected for Combined Load Update"] == True].iloc[0]
    heat_names = ["Heating_Branch_Coefficient_power_3", "Heating_Branch_Coefficient_power_2",
                  "Heating_Branch_Coefficient_power_1", "Heating_Branch_Coefficient_power_0"]
    cool_names = ["Total_Cooling_Branch_Coefficient_power_2", "Total_Cooling_Branch_Coefficient_power_1",
                  "Total_Cooling_Branch_Coefficient_power_0"]
    heat_coeffs = []
    for name in heat_names:
        heat_coeffs.append(sel[name])
    heat_coeffs = np.array(heat_coeffs, dtype=float)
    cool_coeffs = []
    for name in cool_names:
        cool_coeffs.append(sel[name])
    cool_coeffs = np.array(cool_coeffs, dtype=float)
    print("heating coeffs refit:", heat_coeffs_new)
    print("heating coeffs disk :", heat_coeffs)
    print("cooling coeffs refit:", cool_coeffs_new)
    print("cooling coeffs disk :", cool_coeffs)
    print("heating R2 refit/disk:", round(heat_r2_new, 4), round(sel["Heating Branch R2"], 4))
    print("cooling R2 refit/disk:", round(cool_r2_new, 4), round(sel["Total Cooling Branch R2"], 4))

    # Upper envelope lines
    heat_env_y = np.where(heat_kbtu > 0, heat_kbtu, np.nan)
    cool_env_y = np.where(cool_kbtu > 0, cool_kbtu, np.nan)
    hm, hb = upper_envelope_line(beopt_oat, heat_env_y)
    cm, cb = upper_envelope_line(beopt_oat, cool_env_y)
    print(f"heating envelope refit: {hm:.5f}*OAT + {hb:.4f} -> at -0.5F: {hm * -0.5 + hb:.3f}")
    print(f"cooling envelope refit: {cm:.5f}*OAT + {cb:.4f} -> at 91.2F: {cm * 91.2 + cb:.3f}")
    disk_design = pd.read_csv(ON_DISK_DESIGN)
    print("disk design heating:", disk_design["Design Total Heating Load (kBtu)"].dropna().iloc[0])
    print("disk design cooling:", disk_design["Design Total Cooling Load (kBtu)"].dropna().iloc[0])
    # Which hours define the envelope (touch points)
    keep_h = np.isfinite(heat_env_y)
    touch_h = np.abs(heat_env_y[keep_h] - (hm * beopt_oat[keep_h] + hb)) < 1e-6
    print("heating envelope touch-point OATs:", beopt_oat[keep_h][touch_h])
    keep_c = np.isfinite(cool_env_y)
    touch_c = np.abs(cool_env_y[keep_c] - (cm * beopt_oat[keep_c] + cb)) < 1e-6
    print("cooling envelope touch-point OATs:", beopt_oat[keep_c][touch_c])
    # Simple alternative design-load estimates for context
    cold_mask = beopt_oat <= 5.0
    print("max BEopt heating at OAT<=5F:", round(np.nanmax(heat_kbtu[cold_mask]), 2) if cold_mask.any() else "n/a")
    print("99th pct BEopt heating:", round(np.nanpercentile(heat_kbtu[heat_kbtu > 0], 99), 2))
    print("heating branch fit at -0.5F:", round(np.polyval(heat_coeffs, -0.5), 3))
    print("cooling branch fit at 91.2F:", round(np.polyval(cool_coeffs, 91.2), 3))
    vertex = -cool_coeffs[1] / (2 * cool_coeffs[0])
    print("cooling branch vertex OAT:", round(vertex, 2), "value:", round(np.polyval(cool_coeffs, vertex), 3))

    # All-size summary equals per-file summary?
    all_fit = pd.read_csv(ALL_SIZE_FIT)
    mask = (all_fit["File"] == XLSX.name) & (all_fit["Building Size (sqft)"] == 1800) & (all_fit["Selected for Combined Load Update"] == True)
    all_row = all_fit[mask].iloc[0]
    max_diff = 0.0
    for name in heat_names + cool_names:
        diff = abs(all_row[name] - sel[name])
        if diff > max_diff:
            max_diff = diff
    print("max |coef diff| all-sizes vs per-file:", max_diff)

    # Fit applied to the BEopt OAT itself
    fit_on_beopt = evaluate_two_piece(beopt_oat, heat_coeffs, cool_coeffs)
    fit_heat = fit_on_beopt[beopt_oat < 60].sum()
    fit_cool = fit_on_beopt[beopt_oat > 60].sum()
    print("fit on BEopt OAT annual heating:", round(fit_heat, 1), f"({100 * (fit_heat / np.nansum(heat_kbtu) - 1):+.1f}% vs BEopt)")
    print("fit on BEopt OAT annual cooling:", round(fit_cool, 1), f"({100 * (fit_cool / np.nansum(cool_kbtu) - 1):+.1f}% vs BEopt)")
    print("negative fitted hours on BEopt OAT:", int((fit_on_beopt < 0).sum()))

    # ------------------------------------------------------------------
    section("3. BEopt weather vs cleaned 2022 Chicago weather")
    # ------------------------------------------------------------------
    weather = pd.read_csv(WEATHER, usecols=["datetime", "Chicago_drybulb_f", "Chicago_wetbulb_f", "Chicago_RH_percent"])
    print("weather rows:", len(weather), "| first/last:", weather["datetime"].iloc[0], "/", weather["datetime"].iloc[-1])
    w_oat = weather["Chicago_drybulb_f"].to_numpy(dtype=float)
    print("2022 OAT range:", np.nanmin(w_oat), "to", np.nanmax(w_oat), "| mean", round(np.nanmean(w_oat), 2), "| NaN:", int(np.isnan(w_oat).sum()))
    corr = np.corrcoef(w_oat, beopt_oat)[0, 1]
    print("hourly corr BEopt OAT vs 2022 OAT:", round(corr, 4), "| max abs diff:", round(np.nanmax(np.abs(w_oat - beopt_oat)), 2))
    hdd_beopt = np.clip(65 - beopt_oat, 0, None).sum() / 24
    hdd_2022 = np.clip(65 - w_oat, 0, None).sum() / 24
    print("HDD65 BEopt:", round(hdd_beopt), "| HDD65 2022:", round(hdd_2022))
    print("2022 hours < -0.5F:", int((w_oat < -0.5).sum()), "| 2022 hours > 91.2F:", int((w_oat > 91.2).sum()))
    print("BEopt hours < -0.5F:", int((beopt_oat < -0.5).sum()), "| BEopt hours > 91.2F:", int((beopt_oat > 91.2).sum()))

    # ------------------------------------------------------------------
    section("4. Script 4 output hourly file")
    # ------------------------------------------------------------------
    hourly = pd.read_csv(UPDATED_HOURLY)
    print("rows:", len(hourly), "| columns:", list(hourly.columns))
    h_oat = hourly["OAT, F"].to_numpy(dtype=float)
    h_load = hourly["Load, MBH"].to_numpy(dtype=float)
    print("OAT range:", h_oat.min(), "to", h_oat.max())
    print("OAT == weather drybulb:", bool(np.allclose(h_oat, w_oat)))
    print("OATwb == weather wetbulb:", bool(np.allclose(hourly["OATwb, F"], weather["Chicago_wetbulb_f"])))
    print("annual SH:", round(hourly["SH, MBH"].sum(), 1), "MBh-h | annual SC:", round(hourly["SC, MBH"].sum(), 1), "MBh-h")
    i_sh = int(hourly["SH, MBH"].idxmax())
    i_sc = int(hourly["SC, MBH"].idxmax())
    print("peak SH:", round(hourly["SH, MBH"].max(), 3), "at", h_oat[i_sh], "F | peak SC:", round(hourly["SC, MBH"].max(), 3), "at", h_oat[i_sc], "F")
    print("negative Load hours:", int((h_load < 0).sum()), "| min Load:", round(h_load.min(), 3))
    neg_sc = hourly["SC, MBH"] < 0
    print("negative SC hours:", int(neg_sc.sum()), "| sum:", round(hourly.loc[neg_sc, "SC, MBH"].sum(), 2),
          "| OAT range of negatives:", h_oat[neg_sc.to_numpy()].min() if neg_sc.any() else None, "-", h_oat[neg_sc.to_numpy()].max() if neg_sc.any() else None)
    expected = evaluate_two_piece(h_oat, heat_coeffs, cool_coeffs)
    print("max |Load - fit(OAT)|:", float(np.max(np.abs(expected - h_load))))
    print("hours at exactly 60F:", int((h_oat == 60).sum()))
    print("2022 fitted annual heating / BEopt annual heating:", round(hourly["SH, MBH"].sum() / np.nansum(heat_kbtu), 3))
    print("2022 fitted annual cooling / BEopt annual cooling:", round(hourly["SC, MBH"].sum() / np.nansum(cool_kbtu), 3))
    old = pd.read_csv(OLD_UPDATED_HOURLY)
    template = pd.read_csv(SITE_INPUT)
    print("July root Updated file annual SH:", round(old["SH, MBH"].sum(), 1), "| peak:", round(old["SH, MBH"].max(), 2))
    print("Site_Input template annual Load(OAT<60):", round(template.loc[template["OAT, F"] < 60, "Load, MBH"].sum(), 1))
    print("Site_Input OAT == 2022 weather:", bool(np.allclose(template["OAT, F"], w_oat)))

    # ------------------------------------------------------------------
    section("5. Script 5 sizing hand-check")
    # ------------------------------------------------------------------
    q_heat = disk_design["Design Total Heating Load (kBtu)"].dropna().iloc[0]
    q_cool = disk_design["Design Total Cooling Load (kBtu)"].dropna().iloc[0]
    t_heat = -0.5
    t_cool = 91.2
    ac_factor = -0.000026 * t_cool ** 2 + 0.000027 * t_cool + 1.157872
    cs_factor = -0.000026 * t_cool ** 2 - 0.00004 * t_cool + 1.181909
    hs_factor = (0.00327 * t_heat ** 2 + 0.596 * t_heat + 24.3) / 60.0
    cc_factor = (0.34 * t_heat + 28.0) / 48.0
    ck_factor = -0.000021525 * t_heat ** 2 + 0.013373 * t_heat + 0.50922
    mm_factor = -0.00010239 * t_heat ** 2 + 0.014795 * t_heat + 0.44288
    furnace = max(round_up(q_heat * 1.40, 5), 40)
    print("Q_heat", round(q_heat, 3), "Q_cool", round(q_cool, 3))
    print("Furnace:", round(q_heat * 1.4, 3), "->", furnace)
    print("AC:", round(q_cool * 1.15 / ac_factor, 3), "->", round_up(q_cool * 1.15 / ac_factor, 6))
    print("CS HP:", round(q_cool * 1.15 / cs_factor, 3), "->", round_up(q_cool * 1.15 / cs_factor, 6))
    print("HS HP:", round(q_heat * 1.15 / hs_factor, 3), "->", round_up(q_heat * 1.15 / hs_factor, 6), "-> cap 60; cap/Qheat at 60:", round(60 * hs_factor / q_heat, 3))
    print("ccASHP:", round(q_heat / cc_factor, 3), "->", round_up(q_heat / cc_factor, 6), "-> cap 60; factor:", round(60 * cc_factor / q_heat, 3))
    print("COPKing:", round(q_heat / ck_factor, 3), "->", round_up(q_heat / ck_factor, 6), "-> cap 60; factor:", round(60 * ck_factor / q_heat, 3))
    print("MildMaster:", round(q_heat / mm_factor, 3), "->", round_up(q_heat / mm_factor, 6), "-> cap 60; factor:", round(60 * mm_factor / q_heat, 3))
    # Balance point of HS HP (60) vs fitted 2022 hourly heating load
    grid = np.arange(-15.0, 60.0, 0.1)
    hs_cap_grid = 60 * (0.00327 * grid ** 2 + 0.596 * grid + 24.3) / 60.0
    load_grid = np.polyval(heat_coeffs, grid)
    crossing = grid[hs_cap_grid >= load_grid]
    print("HS HP 60 MBH capacity >= fitted heating load for OAT >=", round(crossing.min(), 1), "F")
    # Peak fitted cooling vs AC capacities at that OAT
    t_pk = h_oat[i_sc]
    ac_pk_factor = -0.000026 * t_pk ** 2 + 0.000027 * t_pk + 1.157872
    print("peak SC", round(hourly["SC, MBH"].max(), 2), "at", t_pk, "F; AC30 cap:", round(30 * ac_pk_factor, 2), "AC36 cap:", round(36 * ac_pk_factor, 2))
    print("BEopt peak total cooling", round(cool_kbtu[imax_c], 2), "vs AC30 cap at 91.2F:", round(30 * ac_factor, 2))
    # Costs
    furnace95 = 6.45 * furnace + 43.25 * 95 - 2780 + 2217.753
    ac_cost = 492.415238 * 36 / 12 + 14.210476 * 14 + 2025.375721 + 2309.712963
    cc_equipment = 37.667 * 60 + 2708
    cc_cost = (1440 + 800 + cc_equipment + 0 + 200) / (1 - 0.35)
    print("costs: furnace95", round(furnace95, 2), "| AC36", round(ac_cost, 2), "| ccASHP60", round(cc_cost, 2))

    # Fleet-wide view from the sizing log
    log = pd.read_csv(SIZING_LOG)
    print("log status:", log["status"].value_counts().to_dict())
    for label in ["HP_HS", "ccASHP", "COPKing", "MildMaster"]:
        col = label + "_passes_heating_threshold_after_cap"
        print(" ", label, "rows failing heating threshold:", int((log[col] == False).sum()), "of", len(log))
    print("rows with manual override:", int((log["manual_final_size_override_applied"] == True).sum()))
    print("rows where HS raised to CS:", int((log["HP_HS_was_raised_to_CS_HP_size"] == True).sum()))
    over = log["AC_passes_cooling_threshold"] == False
    print("rows failing AC threshold:", int(over.sum()))

    # Design-condition matching across all files
    all_design = pd.read_csv(ALL_SIZE_DESIGN)
    print("all-size design rows:", len(all_design), "| file x size combos:", all_design[["File", "Building Size (sqft)"]].drop_duplicates().shape[0])
    print("match labels:", all_design["Design Condition Match"].value_counts().to_dict())
    old_design = pd.read_csv(OLD_DESIGN)
    chicago_old = old_design[old_design["File"].astype(str).str.contains("Chicago,IL-1800sqft_1980")]
    print("OLD (Aug) Load_Fit_Results Chicago 1980 design rows:")
    with pd.option_context("display.max_columns", None, "display.width", 250):
        print(chicago_old.T.dropna(how="all").to_string())


if __name__ == "__main__":
    main()
