# Stage C: Script 6, the hourly simulation engine (`6_HybHP_Modeling_09282026.py`)

Case followed: **Chicago_IL_2022_1980_1800sqft**, with site_id 1 in `site_configurations_ph2.csv`. Its sizes are Furnace 55, HP_CS 36, HP_HS 60, ccASHP 60, AC 36, COP King 60 and Mild Master 60 MBH. The baseline is AFUE-95%.

In this report, `R` is the SharePoint project folder `...\Application Development\Phase 2\23433`. Line numbers `L###` refer to `R\6_HybHP_Modeling_09282026.py`, which has 3,945 lines and is dated 9/28/2026 2:24 PM.

All checks were read-only against R. To execute the engine, a copy was made in `scratch\` and imported there. Inputs were read from R, and outputs were written to `scratch\rerun_outputs\`. The scripts used are listed in section 6.

---

## 0. Bottom line

* **The existing outputs come from this script version, and they reproduce exactly.** The hourly results and the 9 summary CSVs date from 9/29/2026 11:34 AM, about 21 hours after the script was saved. Re-running a copy for Chicago gave a byte-identical hourly file (1,258 columns, max difference 0) and identical summary CSVs.
  * `Data_Summary.csv` is the exception. It is dated 10/22/2026, and it was **hand-edited in Excel after the run**: it has an extra unnamed column 58 holding the value 645.6 on the "HYB1 Smart Control-Emission" row, the degree signs are mangled to `�`, and values are rounded to 5e-6. Treat it as a derived copy, not raw output.
* **The hand calculations match the file.** For four sample hours I recomputed the furnace, HP_CS, HP_HS, ccASHP and AC from the coded equations, and they match the hourly file to machine precision. Annual summaries equal the sums of the hourly columns. There are no unmet heating or cooling hours.
* **The code does what it says, but several of its assumptions drive the results more than the strategy logic does:**
  * The gas price is $0.64/therm, which makes "Smart Control-Cost" choose the furnace in every hour.
  * The furnace part-load efficiency curve gives a seasonal efficiency of only 84% for the AFUE-95% furnace and 70.5% for the AFUE-80% furnace.
  * The low-load cycling derate drives the heat pump COP below 1 in 324 to 501 hours.
  * The fixed-speed HP defrost penalty grows without limit as it gets colder.

---

## 1. How the engine works

### 1.1 Run flow (`main` L3907, `run_site` L3847)

1. **Site list.** `load_site_configurations` (L357) reads `site_configurations_ph2.csv`.
   * It keeps rows with `active=1` (L385-387).
   * It requires the 7 sizing columns and 9 total-installed-cost columns (L281-314).
   * The `baseline_system` column in the CSV is **ignored**. The baseline comes from the global `BASELINE_AFUE = 95` (L193, L450-483).
2. **Input paths.** `derive_input_paths` (L610-668) resolves the inputs for Chicago as:
   * Loads: `Updated_Input_Files\1800sqft\Chicago_IL_2022_1980_1800sqft.csv` (the floor-area subfolder is checked first, L646-647).
   * Energy factors: `Updated_Input_Files\Energy_factor_Chicago_IL_2022.csv` (L655-657). The `Energy Factors\` subfolder is **not** read.
3. **Load and merge inputs.** `load_site_loads` (L671) and `load_hourly_energy_factors` (L721) read the two files, and they are merged on `Hour` (L3874).
4. **Equipment models, each computed for every hour of the year.**
   * Heating: furnaces, then HP_CS, HP_HS, ccASHP, COP King and Mild Master (L3786-3803).
   * Cooling: AC, HP_CS, HP_HS, ccASHP and the two variable-speed HPs (L3877-3887).
5. **Hourly cost and emissions per equipment** (L1973), then **energy components per equipment** (L2005).
6. **Strategy dispatch.** `add_system_strategies` (L2046) writes `<prefix>_Mode`, `_Cost_USD` and `_GHG_lbs` for 36 strategies.
7. **Strategy energy and demand.** `add_strategy_energy_components` (L2212) builds electricity, gas and demand columns per strategy.
8. **Summaries** (L3806): annual energy, electricity, cost, emissions, peaks and LCC. Results are written to `Batch_Results_Phase 2\<site>\` (L2861-2875, L3896). Plots are also produced (L3577 onward). Plotting only; it does not change any results.

### 1.2 Inputs for Chicago

| File | Rows | Columns and units | Notes |
|---|---|---|---|
| `Updated_Input_Files\1800sqft\Chicago_IL_2022_1980_1800sqft.csv` (9/29 11:32) | 8,760 | Hour (1 to 8760), Time, Building Size (sqft), `OAT, F`, `OATwb, F`, RH (%), `Load, MBH`, `SH, MBH`, `SC, MBH` | Load = SH + SC exactly. No hour has both SH and SC above zero. 5,181 heating hours and 3,579 cooling hours. OAT ranges from -7.96 to 98.06 °F. |
| `Updated_Input_Files\Energy_factor_Chicago_IL_2022.csv` (5/5/2026) | 105,120 (5-minute steps, Hour = 0 to 8759.917) | Electricity Price (USD/kWh), Natural Gas Price (USD/kBtu), MOER (lbs/MWh), Gas (lbs/MMBtu) | Electricity is a **flat $0.13/kWh**. Gas is a **flat $0.0064/kBtu, which is $0.64/therm**. MOER ranges from 1,000-ish to 1,444 lb/MWh (mean 1,204). The gas emission factor of 116.65 lb/MMBtu appears only in row 1 and is forward-filled (L750). |
| `site_configurations_ph2.csv` row 1 (9/29 11:34) | 1 | sizes in MBH and costs in USD | Furnace 3,252.5 / 3,685.0 / 3,901.3 (AFUE 80/90/95); AC 6,011.3; HP_CS 6,508.6; HP_HS 8,142.7; ccASHP 11,397.0; COP King 13,529.6; Mild Master 11,951.4 |

Totals for the year:
* Space heating: 51,996 kBtu (520 therms).
* Space cooling: 18,888 kBtu.
* Peak heating load: 33.04 MBH at -7.96 °F (Hour 8552, 7 AM on Dec 23).
* Peak cooling load: 23.07 MBH at 98.06 °F (Hour 4125).

**SC_MBH is used as the total cooling load (sensible plus latent).** This is stated at L1061-1062. There is no separate latent input, and the sensible-capacity columns that the cooling models compute are never used (see finding M7).

### 1.3 Strategies modeled (`build_strategy_prefixes` L486-545)

There are 36 strategies. Hourly column prefixes run from Sys01 to Sys34; Sys01 covers all three furnace cases.

| Family | Strategies | Heating | Cooling (L2249-2318) |
|---|---|---|---|
| Furnace only | AFUE-80%, AFUE-90%, AFUE-95% | Furnace | Central AC (SEER 14, AC_sz) |
| HYB1 = cooling-sized HP (HP_CS) + furnace | Smart Cost, Smart Emission, switchover at 35, 40 and 45 °F | HP or the AFUE-95 furnace | HP_CS |
| HYB2 = heating-sized HP (HP_HS, 9 HSPF) + furnace | Smart Cost, Smart Emission, switchover at 30, 35, 40 and 45 °F | HP or furnace | HP_HS |
| HYB3 = ccASHP + furnace | Smart Cost, Smart Emission, switchover at 20, 30, 35 and 40 °F | HP or furnace | ccASHP |
| HYB4 = COP King + furnace | same as HYB3 | HP or furnace | COP King |
| HYB5 = Mild Master + furnace | same as HYB3 | HP or furnace | Mild Master |
| HP only | 9 HSPF ASHP (HP_HS), 10.5 HSPF ccASHP, COP King, Mild Master | HP plus electric resistance backup | the same HP |

### 1.4 Hybrid dispatch, one decision per hour (L2072-2167)

The first step is the same for every hybrid. The HP is "available" only if it can meet **the whole hourly load by itself**:

| HP | Availability test |
|---|---|
| HP_CS | `CanMeetLoad==1`, meaning AdjustedHeatCap > SH (L824-828) |
| HP_HS | `Mode==1`, meaning AdjustedHeatCap ≥ SH (L872-876) |
| ccASHP | `Mode==1`, meaning RealHeatCap ≥ SH (L935-939) |
| COP King, Mild Master | `Mode==1`, meaning load ≤ CapMax (L1843-1847) |

If the HP is not available, the baseline furnace runs. **Hybrids therefore never use electric resistance backup and never split one hour between HP and furnace.**

The control mode then decides between HP and furnace:

* **Smart Control-Cost** (L2080-2098): use the HP if HP hourly cost is less than furnace hourly cost (gas cost plus blower electricity cost).
* **Smart Control-Emission**: use the HP if HP hourly emissions are less than furnace hourly emissions.
* **Switchover-T** (L2112-2167): use the HP if it is available and OAT > T; otherwise use the furnace. OAT ≤ T means furnace.
* **HP only** (L2170-2182): the HP serves every heating hour, with resistance backup when its capacity is short.

### 1.5 Equipment models

All loads are in MBH (kBtu/h). Because each step is one hour, kBtu/h × 1 h = kBtu and kW × 1 h = kWh.

#### Furnace (L788-803)

* Part load (as coded): `PL = SH / Furnace_sz × AFUE`.
* Efficiency: `Eff = (-0.07713·PL² + 0.23495·PL + 0.7922) × AFUE/0.95`. At PL = 1 this equals the AFUE. At PL ≈ 0.1 it is about 0.86 × AFUE.
* Gas input: `Gas_kBtu = SH / Eff`.
* Blower and inducer electricity: `Elec_kWh = Gas × (0.0386 − 0.013·PL) / 3.413`, which is about 3.7% of gas input.
* There is **no capacity check** against SH. For Chicago, 55 MBH is far above the 33 MBH peak, so this does not matter here.

#### HP_CS, single-speed cooling-sized HP (L806-851)

* Capacity: `Cap = (0.000998T² + 0.181T + 7.15) × sz/18`. This is about 0.99 × sz at 47 °F and 0.58 × sz at 17 °F.
* Defrost capacity loss, applied below 40 °F: `(0.0019T² − 0.2303T + 7.184) × sz/48`.
* Steady-state COP: `COP_SS = 0.000119T² + 0.0417T + 1.75`. This gives 3.97 at 47 °F, 2.49 at 17 °F and 1.43 at -8 °F.
* Runtime is SH/Cap. The part-load factor (PLF) uses the cubic for runtime < 0.5 and `0.0844·RT + 0.8732` above that.
* Electricity: `Elec = SH / (COP_SS·PLF) / 3.413`, plus defrost electricity of `(0.000127T² − 0.0158T + 0.514) × sz/48` kWh in every hour below 40 °F.
* If the HP cannot meet the load, it is simply not used. There is no backup heat in this model.

#### HP_HS, heating-sized 9 HSPF ASHP (L854-925)

* Capacity: `(0.00327T² + 0.596T + 24.3) × sz/60`. Defrost loss and defrost electricity are similar to HP_CS.
* Steady-state COP: `0.0000838T² + 0.0371T + 1.69`.
* **Mode 2, when adjusted capacity is below SH: the HP is turned off and resistance heat supplies the whole SH** (L904-914). This rule dates from the 8/14 change.

#### ccASHP, 10.5 HSPF (L928-1054)

* Capacity is linear: `(0.34T + 28) × sz/48`. It has no defrost capacity loss.
* Base COP is a cubic: `−7.36e-6T³ + 8.27e-4T² + 0.0237T + 1.73`.
* Modulation: VRF = max(SH/Cap, 0.2).
  * At or below the 0.2 minimum, COP = base × PLF(PLR) with `PLF = 43.92p³ − 36.78p² + 9.82p + 0.011`.
  * Above 0.2, COP equals the base COP and does not depend on load.
* When SH > Cap, the HP runs at full capacity and resistance backup covers SH − Cap (L974-978).
* **Defrost** uses a frost-risk accumulator (L979-1044):
  * Risk accumulates at 1/2.5 per runtime-hour when RH < 80%, and faster as RH rises.
  * When accumulated risk reaches 1 or more, one defrost occurs, using `max(0, 0.0026·RH − 0.0651)` kWh, and risk is reduced by 1.

#### COP King and Mild Master, variable speed (L1618-1860)

* Maximum and minimum capacity are user polynomials (L222-237) multiplied by size.
* COP at maximum and at minimum capacity are linear interpolations over OAT tables, held flat outside the table range (L215-241, L1625).
* Between CapMin and CapMax, COP is interpolated linearly on load.
* Below CapMin (cycling), COP = COP_min × a normalized ccASHP-style derate with `p = 0.2·Load/CapMin` (L1631-1673).
* Above CapMax, the HP delivers CapMax and resistance backup covers the rest.
* Defrost uses the same accumulator as the ccASHP, with RTF = Load/CapMax while cycling and 1 otherwise.
* Cooling works the same way (L1863-1967), and unmet cooling is tracked here.

#### Cooling for AC, HP_CS and HP_HS (OEM method, `AC_COOLING_METHOD="oem"`, L249 and L1080-1178, L1292-1506)

* Total capacity: quadratic(T) × sz. Power: quadratic(T) × sz/48 kW. Steady-state EER = Cap/Power.
* PLR = min(1, SC/Cap). The adjusted EER is EER × the same cubic or linear PLF used for heating.
* Electricity: `Elec = min(SC, Cap) / EER_adj`.
* The "existing" method (L1180-1290) is **dead code** under the current flag.

#### ccASHP cooling (L1508-1612)

* Capacity: `(−0.0000246T² + 0.000846T + 1) × sz`.
* Base COP: `7.3654 − 0.0404T`, with the low-PL derate applied when VRF ≤ 0.2.

### 1.6 Cost, emissions, demand and LCC

* **Hourly cost** (L1977-1995):
  * Furnace: gas kBtu × $/kBtu + kWh × $/kWh.
  * HP: total kWh, including backup and defrost, × $/kWh.
* **Hourly emissions** (L1981-1999, L2590-2700):
  * Gas: kBtu × lb/MMBtu / 1000.
  * Electricity: kWh × MOER (lb/MWh) / 1000.
  * The units are correct. MOER is the hourly mean of the 5-minute values.
* **Annual figures** are sums over 8,760 hours (L2369-2700). Cooling cost and emissions are added from each strategy's cooling column.
* **Peak demand** (L2187-2210, L2328-2356, L2466-2505):
  * Every component's hourly kWh is treated as average kW, **except resistance backup**. Backup is stepped up to 5, 10, 15 or 20 kW, with a cap of 20 kW.
  * Peak gas is the maximum hourly gas use in kBtu/h.
* **LCC** (L2703-2782):
  * `ΔLCC = (installed cost − baseline installed cost) + 15 × (annual cost − baseline annual cost)`. There is no discounting, escalation, maintenance or replacement.
  * `ΔGHG (tons) = 15 × 0.0005 × Δlb`.
  * Cost per ton of CO2 reduced is ΔLCC divided by lifetime tons, and is set to 0 when there is no reduction.
* **Installed costs** (L548-604):
  * Furnace-only cases: furnace + AC.
  * Hybrids: AFUE-95 furnace + HP, with no AC.
  * HP-only cases: the HP cost alone.

---

## 2. Chicago 1980 1800 sqft: annual results (`Data_Summary.csv`, identical to the re-run)

| Strategy | Gas (kBtu) | Elec (kWh) | Backup (kWh) | Defrost (kWh) | Cost ($/yr) | CO2 (lb/yr) | Installed ($) | ΔLCC vs AFUE-95 ($) | Peak elec (kW) |
|---|---|---|---|---|---|---|---|---|---|
| AFUE-80% | 73,775 | 2,405 | 0 | 0 | 784.8 | 11,651 | 9,264 | +790 | 2.1 |
| **AFUE-95% (baseline)** | **61,581** | **2,267** | 0 | 0 | **688.9** | **10,066** | **9,913** | 0 | **2.1** |
| HYB1 Smart Cost | 61,581 | 2,410 | 0 | 0 | 707.4 | 10,252 | 10,410 | +775 | 2.3 |
| HYB1 Smart Emission | 23,580 | 5,549 | 0 | 208 | 872.2 | 9,395 | 10,410 | +3,248 | 2.4 |
| HYB2 Switchover-35 °F | 41,039 | 4,789 | 0 | 109 | 885.3 | 10,607 | 12,044 | +5,077 | 2.4 |
| HYB3 Smart Emission | 20,317 | 5,924 | 0 | 75 | 900.2 | 9,464 | 15,298 | +8,555 | 4.1 |
| HYB3 Switchover-30 °F | 32,871 | 5,052 | 0 | 45 | 867.1 | 9,935 | 15,298 | +8,059 | 2.0 |
| HYB4 Smart Emission | 5,684 | 5,809 | 0 | 57 | 791.6 | **7,665** (lowest) | 17,431 | +9,059 | 3.7 |
| HYB5 Smart Emission | 7,227 | 6,561 | 0 | 39 | 899.1 | 8,770 | 15,853 | +9,094 | 3.6 |
| 9 HSPF ASHP | 0 | 10,228 | 1,374 | 613 | 1,329.6 | 12,413 | 8,143 | +7,841 | 10.0 |
| 10.5 HSPF ccASHP | 0 | 8,354 | 3 | 105 | 1,086.1 | 10,118 | 11,397 | +7,442 | 10.9 |
| COP King | 0 | 6,711 | 36 | 60 | 872.4 | 8,089 | 13,530 | +6,370 | 9.2 |
| Mild Master | 0 | 7,579 | 90 | 45 | 985.3 | 9,185 | 11,951 | +6,485 | 9.7 |

What the numbers show:

* **Every Smart Control-Cost strategy has exactly the baseline gas use (61,580.7 kBtu).** The HP never wins on cost in any hour. The break-even HP COP against the 95% furnace is (0.13/3.413) / (0.0064/0.95) = **5.65**. The small electricity differences between these strategies come only from cooling with a different machine.
* **No strategy beats AFUE-95% on 15-year ΔLCC in Chicago.** The lowest-emission option, HYB4 Smart-Emission, cuts CO2 by 24%.
* The fixed-switchover strategies at the same temperature have identical gas use across HYB1 to HYB5 wherever the HP can meet the load (for example, 41,039 kBtu at 35 °F). So, above the switchover temperature, gas use is set by the OAT threshold and not by the HP type.
* Peak gas demand is 36.7 kBtu/h for every AFUE-95-based strategy. It occurs in the coldest hour, when the furnace always runs.

---

## 3. Hand verification (`scratch\hand_verify_chicago.py`, output in `scratch\hand_verify_output.txt`)

All values below were recomputed in plain Python from the equations in section 1.5 and compared with `Chicago_IL_2022_1980_1800sqft_Hourly_Results.csv`. Relative differences were 1e-16 or smaller in every case.

| Hour | OAT, RH, load | Results (all match) |
|---|---|---|
| **Coldest heating hour**: 8552, 7 AM | -7.96 °F, RH 64%, SH 33.04 MBH | Furnace 95: Eff 0.901, gas 36.66 kBtu, 0.335 kWh. HP_CS: adjusted capacity 4.69 MBH, so not available. HP_HS: capacity 19.7 minus defrost 11.4 = 8.35 MBH, so Mode 2 and **9.68 kWh of pure resistance heat**. ccASHP: capacity 31.62 MBH, COP 1.597, backup 1.42 MBH, 6.32 kWh. COP King: CapMax 24.1 MBH, backup 8.95 MBH. All hybrids run the furnace. ASHP-only demand is stepped to 10 kW. |
| **~30 °F**: Hour 24 | 30.02 °F, RH 83%, SH 12.75 MBH | Furnace 95: Eff 0.840, gas 15.17 kBtu. HP_CS: COP_SS 3.11, 1.428 kWh. HP_HS: 1.751 kWh. ccASHP: COP 2.988, 1.401 kWh. Hourly costs: furnace $0.118, HP_HS $0.228, ccASHP $0.182, COP King $0.123. So Smart-Cost picks the furnace. Smart-Emission picks the ccASHP (HYB3). HYB2-35 °F picks the furnace because OAT is at or below 35. |
| **~50 °F**: Hour 1123 | 50.00 °F, SH 3.76 MBH | Furnace 95: Eff **0.807**, gas 4.66 kBtu. HP_CS: 0.437 kWh. HP_HS: 0.547 kWh. ccASHP: PLR 0.067, which is in the cycling region, giving **COP 2.10** against a base of 3.81. COP King: load is below CapMin of 23.6 MBH, giving **COP 1.82** against a table minimum-capacity COP of 5.41. HYB2-35 °F and HYB3-30 °F use the HP. |
| **Peak cooling**: Hour 4125 | 98.06 °F, SC 23.07 MBH | AC: capacity 32.78 MBH, EER_SS 11.85, 2.088 kWh. HP_CS cooling: 2.302 kWh. ccASHP cooling: COP 3.40, 1.99 kWh. COP King cooling: COP 5.05. |

Whole-year checks:

* **Heat balance.**
  * For the ccASHP, COP King and Mild Master, HP heat plus backup equals SH in every hour (maximum error 4e-15).
  * HP_CS, HP_HS and the furnace have no "delivered" column. Delivered heat is SH by construction: the HP either meets the full load or is replaced by the furnace or resistance heat.
  * **Unmet heating hours: 0.** The furnace is never short, since the 33.0 MBH peak is well below 52.25 MBH of output.
* **Cooling.** Unmet cooling hours are 0 for the AC, HP_CS, ccASHP, COP King and Mild Master. The lowest OAT with a cooling load is 60.1 °F.
* **Capacity-limited hours.**
  * HP_CS cannot meet the load in 631 hours.
  * HP_HS is in Mode 2 (resistance only) for 177 hours.
  * ccASHP needs backup in 8 hours, COP King in 27 and Mild Master in 54.
* **Annual sums equal the hourly sums.** Checked for AFUE-95, HYB2-35 °F, HYB3-Emission, ASHP and COP King: electricity, gas and peak kW all match `Data_Summary`.
* **Units are consistent.** MBH × 1 h = kBtu, kWh × 3.413 = kBtu, and gas kBtu / 100 = therms (the AFUE-95 case uses 615.8 therms). The peak-gas "MBtuh" column label is wrong; see finding L5.
* **Seasonal furnace efficiency** (annual SH / annual gas): AFUE-80 gives **0.705**, AFUE-90 gives **0.798** and AFUE-95 gives **0.844**. The mean part load is only 0.15 to 0.17 (55 MBH furnace against a 10 MBH average load).
* **Seasonal HP COP**, counting only the heat the HP delivers and excluding defrost, which was not part of this calculation:
  * ccASHP: 2.40.
  * COP King: 3.01.
  * Mild Master: 2.84.
* **COP below 1 while heating:** 324 hours for the ccASHP, 501 for COP King and 420 for Mild Master.

---

## 4. Validation findings

### High

* **H1. The gas price is $0.64/therm, which looks like a wholesale or Henry Hub price, while electricity is a retail $0.13/kWh.** Source: `Energy_factor_Chicago_IL_2022.csv`, read at L729-733.
  * Gas is a constant $0.0064/kBtu for all 8,760 hours. 2022 Illinois residential gas cost roughly $1.2 to $1.4/therm.
  * At this price the break-even HP COP against the 95% furnace is 5.65. As a result, **every "Smart Control-Cost" hybrid in Chicago is just a furnace with an HP used for cooling**, and the cost and LCC results favor the furnace strongly.
  * The price source and price basis (commodity only versus delivered, with or without fixed charges) need to be confirmed. This sits upstream of Script 6, but it drives Script 6's conclusions.
* **H2. The low-load cycling derate drives HP COP far below 1.**
  * ccASHP (L957-973): the curve `43.92p³ − 36.78p² + 9.82p + 0.011` falls to 0.011 as PLR goes to 0. The ccASHP cycles (VRF ≤ 0.2) in 2,932 of 5,181 heating hours, and its COP is below 1 in 324 hours (minimum 0.30).
  * COP King and Mild Master (L1631-1673, L1776, L1800): the same curve is mapped onto Load/CapMin. COP King cycles in **4,156 of 5,181** heating hours and has COP below 1 in 501 hours. At 50 °F it delivers COP 1.82 against a table value of 5.41.
  * A heat pump with COP below 1 is worse than resistance heat. Real controls would cycle on and off, with roughly a Cd = 0.25 loss, rather than degrade like this.
  * This one assumption largely sets the seasonal COPs of 2.4 to 3.0 and the variable-HP results. It needs a source, or a floor on the derate (for example, limit it to 1 − Cd·(1 − PLR)).
  * Also note: `VARIABLE_HP_CYCLING_DEGRADATION_COEFF = 0.25` (L214) is now unused.
* **H3. The single-speed HP defrost penalty grows without limit as it gets colder.**
  * HP_CS and HP_HS defrost capacity loss (L813-817, L861-865) is a quadratic that keeps rising as T falls. For HP_HS it removes 3.7% of capacity at 35 °F, 11% at 20 °F, 28% at 5 °F and **58% at -8 °F** (11.4 of 19.7 MBH).
  * Frost formation actually peaks around 28 to 40 °F and drops in very dry, very cold air.
  * Defrost electricity (L845-849, L916-920) is also charged as a full hourly amount below 40 °F, whatever the runtime or RH.
  * This pushes HP_HS into resistance-only Mode 2 (177 hours) and HP_CS into "cannot meet load" (631 hours) earlier than the physics would.
  * The ccASHP and variable-speed HPs use a different, RH-based method with **no capacity loss at all**, so the HP types are not compared on a consistent basis.

### Medium

* **M1. The furnace part-load definition multiplies by AFUE instead of dividing** (L794): `PL = SH/size × AFUE`.
  * If `Furnace_sz` is the input rating, output capacity is size × AFUE and PL should be SH/(size·AFUE). If `Furnace_sz` is the output rating, PL should be SH/size.
  * Either way, multiplying by AFUE understates PL, and by more for the AFUE-80 furnace (×0.64 relative to the input-rating basis).
* **M2. The furnace part-load efficiency curve probably double-counts cycling losses** (L795-799).
  * AFUE is already a seasonal, cycling-inclusive rating. Applying an extra part-load curve (0.86 × AFUE at PL ≈ 0.1) makes the AFUE-95 furnace run at **84.4%** seasonal efficiency and the AFUE-80 at **70.5%**.
  * This penalizes gas, but the same 55 MBH oversizing also applies in the hybrids. The source of the curve needs to be confirmed.
* **M3. HP_HS Mode 2 is all resistance heat** (L904-914). Whenever adjusted capacity falls short of SH, the HP shuts off and resistance covers 100% of the load. It does not cover just the shortfall.
  * This is a documented choice (8/14 note at L115-118), but it is inconsistent with the ccASHP and variable-speed HPs, which cover only the shortfall.
  * It inflates the 9 HSPF ASHP results: 1,374 kWh of backup and a 10 kW peak.
* **M4. The LCC is undiscounted and ignores escalation, maintenance and equipment life** (L2760-2766). It is simply 15 × the annual difference. The cost per ton of CO2 is reported as 0 when there is no reduction (L2772-2776), which is easy to misread.
* **M5. In hybrids, frost risk accumulates in hours when the furnace runs** (L1003-1044, L1849-1854).
  * The ccASHP and variable-HP frost accumulators always assume HP-only operation.
  * In a hybrid, defrost energy is charged in whichever HP hour the accumulated risk crosses 1, even if the risk built up while the furnace was running.
  * The effect is small (tens of kWh), but it is not correct for hybrid operation.
* **M6. Fixed-speed PLF is about 0.955, not 1.0, at full load** (L834-838, L882-894, L1139-1150).
  * The linear branch `0.0844x + 0.8732` gives 0.958 at x = 1 (0.954 for HP_HS's `0.084x + 0.87`).
  * Full-load COP and EER are therefore derated by about 4 to 5%, in addition to the steady-state curves. Also, the runtime for HP_CS and HP_HS is SH/RealHeatCap, but availability is tested against AdjustedHeatCap (L824-831, L877-881).
* **M7. There is no latent or sensible split in cooling.** SC_MBH is treated as the total load. The sensible capacities (L1093-1103, L1314-1324, L1531-1536) are calculated but never used. The SHR and sensible check is effectively dead code.
* **M8. The energy factors are misaligned by one hour** (L751, L774-780, L3874).
  * Load Hour 1 (12:00 AM, the first hour of the year) is merged with factor hour 1 (the second hour). Factor hour 0 is never used, and hour 8760 reuses 8759.
  * Prices are flat, so only MOER is affected. For example, Hour 1 uses 1,201.3 lb/MWh instead of 1,215.6. The impact is small, but it is a bug.
* **M9. Variable-HP curves are extrapolated and the tables contain placeholder-looking values** (L218-243).
  * The COP tables hold the endpoint value outside the range (L1625-1628). Cooling below 77 °F uses the 77 °F COP.
  * The heating COP is 1.00 at -25 °F for both units and at -10 °F for Mild Master. The cooling COP is 1.50 at 113 °F for both. These look like placeholders.
  * The capacity polynomials are evaluated outside their fitted range. For example, Mild Master's maximum heating capacity falls to 0.29 × size at -10 °F.
  * COP King's minimum heating capacity is 0.39 × size at 47 °F, which is high and causes the cycling seen in H2.
* **M10. The ccASHP base COP cubic** (L951-956) turns upward below about -12 °F (`COPs.png` shows the minimum near -12 °F) and keeps rising above 47 °F (4.5 at 60 °F) with no limit. It is outside the Chicago range here, but colder sites would extrapolate.

### Low

* **L1. Dead code and flags.**
  * The `AC_COOLING_METHOD="existing"` branch (L1180-1290).
  * `VARIABLE_HP_CYCLING_DEGRADATION_COEFF` (L214).
  * `CCASHP_HEATING_CAPACITY_MULTIPLIER = 1.0` (L211).
  * The Phase 1 `Site_Input` paths (L197, L687-688).
  * The `baseline_system` CSV column, which is read but ignored.
  * `BASELINE_AFUE` (L193) changes the hybrid furnace and the LCC reference for all sites.
  * `RUN_ONLY_ACTIVE_SITES` (L264) and the `active` column control which sites run.
* **L2. Manual sizing overrides exist in the CSV, not in the code.**
  * The note at L112-113 says CS_HP and AC sizes were changed by hand for Chicago_1980 and others.
  * The sizing log shows an AC requirement of 26.97 MBH, but AC_sz and HP_CS_sz are 36.
  * HP_HS (requirement 103 MBH) and ccASHP (requirement 62 MBH) are capped at 60 MBH by Script 5.
* **L3. The ccASHP model has discontinuities** (L940-973). COP jumps from base to 0.855 × base at VRF = 0.2. It also relies on an exact float equality test, `VRF == 0.2` (L947), which happens to work because `np.maximum` returns exactly 0.2.
* **L4. Backup demand stepping** rounds any backup kWh above zero up to the next 5 kW step (L2207). For example, 0.42 kWh in the coldest ccASHP hour becomes a 5 kW peak. Above 20 kWh, energy continues to rise while demand stays at 20 kW. This is not triggered in Chicago.
* **L5. Unit labels.**
  * `Peak_Hourly_Total_Gas_Demand_MBtuh = kBtuh/1000` (L2482) is actually MMBtu/h. In HVAC usage, MBH means kBtu/h.
  * `KWH_TO_KBTU = 3.413` (the exact value is 3.412).
  * The ValueError text at L2484 omits the "cooling_electricity" option.
* **L6. The furnace has no capacity check** (L788-803), and the HP_CS model has no backup. Both are fine for Chicago but unchecked for other sites.
* **L7. `Data_Summary.csv` was edited by hand in Excel on 10/22.** Downstream scripts that read it will see an extra unnamed column and a mangled `°F`.
* **L8. Performance.** There are many fragmented DataFrame inserts (PerformanceWarning), and each site writes about 90 MB of hourly CSV with 1,258 columns.

---

## 5. Whether the outputs are current

| Item | Timestamp |
|---|---|
| Script `6_HybHP_Modeling_09282026.py` | 9/28/2026 2:24 PM |
| Input load CSV (from Script 4) | 9/29/2026 11:32 AM |
| `site_configurations_ph2.csv` (from Script 5) | 9/29/2026 11:34:10 |
| Hourly results and all summary CSVs and PNGs | 9/29/2026 11:34:26 to 11:34:34 |
| `Data_Summary.csv` | 10/22/2026 3:55 PM (hand-edited) |

These timestamps are consistent with a single pipeline run (Scripts 4, 5 and 6) on 9/29 using this version of the script. The scratch re-run reproduces every output exactly.

---

## 5b. Answers to the coordinator's extra questions

Source: `scratch\extra_checks_stage_C.py`.

1. **Why the AFUE-95 furnace delivers only 0.844 of its gas input.**
   * The loss comes **only from the part-load efficiency curve** at L795-799: `Eff = (-0.07713·PL² + 0.23495·PL + 0.7922)·AFUE/0.95`, with PL taken from L794.
   * There is no distribution or duct loss anywhere in the script.
   * Blower electricity (L801) is a separate kWh term and does not reduce delivered heat.
   * Because the average PL is only about 0.17, Eff averages about 0.84 × AFUE/0.95. The bug in M1, multiplying by AFUE in the PL formula, lowers PL a little further.
   * The curve looks like it was meant to model cycling losses. But AFUE is already a cycling-inclusive seasonal rating, so applying it on top double-counts (findings M1 and M2). Whether this was intended needs confirmation from the author. The code has no comment giving a source.
2. **COP below 1 in mild hours.**
   * This is the **low-load cycling derate behaving as written, not a curve-evaluation bug.** It is still physically questionable (finding H2).
   * Every COP < 1 hour has OAT between 55 and 59 °F and SH between 0.35 and 1.8 MBH:
     * ccASHP: 324 hours, PLR 0.006 to 0.018, minimum COP 0.30.
     * COP King: 501 hours, Load/CapMin 0.013 to 0.071, minimum COP 0.23.
     * Mild Master: 420 hours, minimum COP 0.27.
   * The derate cubic `43.92p³ − 36.78p² + 9.82p + 0.011` approaches 0.011 as p goes to 0.
     * ccASHP: lines L961-966 and L971.
     * COP King and Mild Master: the same cubic is applied to p = 0.2·Load/CapMin and normalized by 0.855, at L1656-1673, L1776 and L1800.
   * A cycling HP should approach about (1 − Cd) × COP, not zero. The energy involved is small, because these hours carry very little load, but the effect on mild-hour cost and emission comparisons is real.
3. **How HP-only systems handle a capacity shortfall, and whether there are unmet hours.**
   * There are **no unmet heating hours in any strategy**. Every shortfall is met by electric resistance at COP 1.
   * **HP_HS (9 HSPF ASHP):** if adjusted capacity < SH, the HP **shuts off and resistance covers 100% of SH** (L872-876, L904-914). Not just the shortfall.
     * At the -0.5 °F design temperature, adjusted capacity is 24.0 − 9.1 (defrost) = **14.9 MBH, only 0.41 of the 35.9 MBH design load**. The coordinator's 0.67 figure must be based on capacity without the defrost deduction.
     * The result is 177 resistance-only hours, 1,374 kWh of backup and a 10 kW stepped peak.
   * **ccASHP:** resistance covers only the shortfall, SH − capacity (L974-978, L1047-1053). Capacity at -0.5 °F is 34.8 MBH, which is **0.97 of design**. The result is 8 backup hours, 3.1 kWh, and a peak of 10.9 kW, mainly because of the 5 kW step at L2207.
   * **COP King and Mild Master:** shortfall only (L1817-1824). 27 and 54 hours respectively.
   * In hybrids, a shortfall sends the hour to the furnace (L2072-2076). Resistance is never used.
4. **Effect of Script 4's cooling load above 60 °F.**
   * The input has a hard split at 60 °F. Every hour at 60 °F or above has cooling (minimum OAT with cooling is 60.08 °F), and heating runs up to 59 °F.
   * Breakdown of annual cooling (18,888 kBtu, AC 1,629 kWh):

     | OAT band | Hours | Share of cooling load | Share of AC kWh | Mean PLR | Mean adjusted EER |
     |---|---|---|---|---|---|
     | 60-65 °F | 688 | 2.5% | 3.3% | 0.018 | 8.5 |
     | 65-70 °F | 790 | 10.7% | 12.5% | 0.07 | 9.9 |
     | 70-75 °F | 627 | 14.7% | 15.5% | 0.12 | 11.0 |
     | 75 °F and above | 1,474 | 72% | 69% | 0.26 | 12.1 |

   * **About 28% of cooling load and about 31% of AC kWh fall in hours below 75 °F.** Most of these hours are at very low PLR, where the part-load factor penalizes efficiency.
   * If those mild-hour loads are artificial, cooling energy is overstated by roughly the coordinator's figure of about 43%.
   * The effect is the same across strategies, since every strategy cools every hour. But it inflates the oversized HPs' cooling energy relative to the 36 MBH AC. For example, HYB2's 60 MBH HP_HS runs at even lower PLR.

---

## 6. Scratch files

All in `C:\Users\TAhsan\OneDrive - Institute of Gas Technology\Desktop\Ongoing\23433_Hybrid_Heating_Tool\scratch\`:

* `rerun_script6_chicago.py` copies the engine to `engine6_copy.py`, points INPUT_ROOT at R (read only) and OUTPUT_ROOT at `scratch\rerun_outputs`, and runs Chicago only with plots off.
* `check_chicago_outputs.py` compares the original outputs with the re-run, CSV by CSV.
* `hand_verify_chicago.py` recomputes the sample hours and runs the whole-year checks. Its output is in `hand_verify_output.txt`.
