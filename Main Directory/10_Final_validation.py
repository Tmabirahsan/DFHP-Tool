# Project 23433: 15-year validation of ALL available HVAC strategies.
# Based on 10_Final_validation.py; inputs are embedded directly below (no JSON).
from pathlib import Path
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG = {
    # Keep these paths relative to the script folder, matching the original project layout.
    'table1': SCRIPT_DIR / 'Script6_Table1_Fixed_Switchover/Table1_Fixed_Switchover_Lookup_All_Sites.csv',
    'table2': SCRIPT_DIR / 'Script7_Smart_Cost_Analysis/Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv',
    'table3': SCRIPT_DIR / 'Script8_Smart_Emission_Decarbonization/Table3_Smart_Emission_Decarbonization_15Year_Lookup_All_Sites.csv',
    'output_dir': SCRIPT_DIR / 'Tool validation',
    'location': 'Los Angeles CA',
    'vintage_year': 1980,
    'floor_area_sqft': 2400,
    'baseline_furnace_afue_pct': 80,
    'years': 15,
    'electricity_price_year1_usd_per_kwh': 0.28,
    'gas_price_year1_usd_per_therm': 1.38,
    'electricity_price_escalation_pct_per_year': 3.0,
    'gas_price_escalation_pct_per_year': 1.0,
    'grid_decarbonization_pct_per_year': 5.0,
    # None = evaluate every available option in the data.
    'hybrid_types': None,            # example: ['HYB1', 'HYB2', 'HYB3']
    'furnace_afue_values': None,     # example: [80, 95]
    'switchover_temperatures_f': None,  # example: [30, 35]
    'heat_pump_only_types': None,    # example: ['HS HP', 'ccASHP']
    'include_all_furnace_baselines': True,
}

KBTU_PER_KWH = 3.412141633
KBTU_PER_THERM = 100.0
METRIC_TON_LBS = 2204.62262185
ENERGY_COLS = ['Annual_Total_Electricity_kWh', 'Annual_Gas_kBtu']
EMISSIONS_COLS = ['Annual_Electric_Emissions_lbs_CO2', 'Annual_Gas_Emissions_lbs_CO2']
PEAK_COLS = ['Peak_Hourly_Total_Electricity_Demand_kW',
             'Peak_Hourly_Heating_Electricity_Demand_kW']
RESULT_COLS = ENERGY_COLS + EMISSIONS_COLS + PEAK_COLS


def normalized(s):
    return s.astype('string').str.strip().str.casefold()


def is_blank(s):
    return s.isna() | normalized(s).isin(['', 'nan', 'none', 'null'])


def price_ratio(electricity_price, gas_price_per_therm):
    return electricity_price / (gas_price_per_therm * KBTU_PER_KWH / KBTU_PER_THERM)


def load(c):
    out = []
    for key in ['table1', 'table2', 'table3']:
        path = Path(c[key])
        if not path.is_file():
            raise FileNotFoundError(f'{key} not found: {path}')
        out.append(pd.read_csv(path))
    return out


def for_building(df, c, table_name):
    mask = (normalized(df.Location) == c['location'].strip().casefold()) & \
           (pd.to_numeric(df.Vintage_Year, errors='coerce') == c['vintage_year']) & \
           (pd.to_numeric(df.Floor_Area_sqft, errors='coerce') == c['floor_area_sqft'])
    result = df.loc[mask].copy()
    if result.empty:
        raise ValueError(f'{table_name}: no records for {c["location"]}, {c["vintage_year"]}, '
                         f'{c["floor_area_sqft"]} sqft')
    return result


def hybrid_key(row):
    return (str(row.Hybrid_Type).strip(), int(row.Furnace_AFUE_pct))


def selected_keys(table, c):
    z = table.loc[~is_blank(table.Hybrid_Type)].copy()
    if c.get('hybrid_types') is not None:
        z = z[normalized(z.Hybrid_Type).isin({x.strip().casefold() for x in c['hybrid_types']})]
    if c.get('furnace_afue_values') is not None:
        z = z[z.Furnace_AFUE_pct.isin(c['furnace_afue_values'])]
    return sorted(set(map(hybrid_key, z.itertuples(index=False))), key=lambda k: (k[0], k[1]))


def exactly_one(df, context):
    if len(df) != 1:
        raise ValueError(f'{context}: expected one lookup row, found {len(df)}')
    return df.iloc[0]


def interp(df, xcol, x, label):
    df = df.sort_values(xcol)
    if df[xcol].duplicated().any():
        raise ValueError(f'{label}: duplicate interpolation grid values')
    xp = df[xcol].to_numpy(dtype=float)
    if len(xp) == 0 or x < xp[0] - 1e-8 or x > xp[-1] + 1e-8:
        raise ValueError(f'{label}: {x:.5f} outside available range '
                         f'[{xp[0] if len(xp) else "none"}, {xp[-1] if len(xp) else "none"}]')
    vals = {col: float(np.interp(x, xp, df[col].to_numpy(dtype=float))) for col in RESULT_COLS}
    exact = np.any(np.isclose(xp, x, rtol=1e-9, atol=1e-8))
    return vals, ('exact' if exact else 'interpolated')


def lifecycle(c):
    t1, t2, t3 = load(c)
    a = for_building(t1, c, 'Table 1')
    b = for_building(t2, c, 'Table 2')
    d = for_building(t3, c, 'Table 3')
    years = int(c['years'])
    if years != 15:
        raise ValueError('Table 3 contains 15 years; set years=15.')

    base = a[(normalized(a.Control_Type) == 'single unit') & is_blank(a.HP_Type) & ~is_blank(a.Furnace_Type)].copy()
    if not c.get('include_all_furnace_baselines', True):
        base = base[base.Furnace_AFUE_pct == c['baseline_furnace_afue_pct']]
    hp = a[(normalized(a.Control_Type) == 'single unit') & is_blank(a.Furnace_Type) & ~is_blank(a.HP_Type)].copy()
    if c.get('heat_pump_only_types') is not None:
        hp = hp[normalized(hp.HP_Type).isin({x.strip().casefold() for x in c['heat_pump_only_types']})]
    fixed = a[normalized(a.Control_Type) == 'fixed switchover'].copy()
    smart_cost = b[normalized(b.Control_Type) == 'smart cost'].copy()
    smart_emission = d[normalized(d.Control_Type) == 'smart emission'].copy()
    if c.get('switchover_temperatures_f') is not None:
        fixed = fixed[fixed.Switchover_Temperature_F.isin(c['switchover_temperatures_f'])]

    desired = set(selected_keys(fixed, c))
    desired |= set(selected_keys(smart_cost, c))
    desired |= set(selected_keys(smart_emission, c))
    if not desired:
        raise ValueError('No hybrid system combinations found for selected filters')

    # Key every case explicitly so the summary cannot merge different systems.
    cases = []
    for row in base.itertuples(index=False):
        afue = int(row.Furnace_AFUE_pct)
        cases.append(dict(strategy='Furnace + AC', hybrid_type='', furnace_afue=afue,
                          hp_type='', switchover=np.nan, source='table1', data=pd.Series(row._asdict()),
                          case_id=f'Furnace+AC | AFUE-{afue}'))
    for row in hp.itertuples(index=False):
        hp_type = str(row.HP_Type).strip()
        cases.append(dict(strategy='Heat Pump Only', hybrid_type='', furnace_afue=np.nan,
                          hp_type=hp_type, switchover=np.nan, source='table1', data=pd.Series(row._asdict()),
                          case_id=f'HP Only | {hp_type}'))
    for row in fixed.itertuples(index=False):
        key = hybrid_key(row)
        if key not in desired:
            continue
        swt = float(row.Switchover_Temperature_F)
        cases.append(dict(strategy='Hybrid Fixed Switchover', hybrid_type=key[0], furnace_afue=key[1],
                          hp_type=str(row.HP_Type).strip(), switchover=swt, source='table1', data=pd.Series(row._asdict()),
                          case_id=f'{key[0]} | AFUE-{key[1]} | Fixed {swt:g}F'))
    for strategy, table, origin in [('Hybrid Smart Cost', smart_cost, 'table2'),
                                    ('Hybrid Smart Emission', smart_emission, 'table3')]:
        for ht, afue in sorted(desired):
            subset = table[(normalized(table.Hybrid_Type) == ht.casefold()) &
                           (table.Furnace_AFUE_pct == afue)].copy()
            if subset.empty:
                raise ValueError(f'{origin}: missing {ht} AFUE-{afue}')
            hptypes = subset.HP_Type.dropna().astype(str).str.strip().unique()
            if len(hptypes) != 1:
                raise ValueError(f'{origin}: ambiguous heat pump type for {ht}, AFUE {afue}')
            costs = subset.Total_Installed_Cost_USD.astype(float).to_numpy()
            if not np.allclose(costs, costs[0], rtol=1e-9, atol=1e-6):
                raise ValueError(f'{origin}: inconsistent installed costs for {ht}, AFUE {afue}')
            cases.append(dict(strategy=strategy, hybrid_type=ht, furnace_afue=afue,
                              hp_type=hptypes[0], switchover=np.nan, source=origin, data=subset,
                              case_id=f'{ht} | AFUE-{afue} | {strategy.replace("Hybrid ", "")}'))

    if not cases:
        raise ValueError('No system cases match the chosen settings')
    ids = [x['case_id'] for x in cases]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate case IDs; check lookup data')
    baseline_ids = [x['case_id'] for x in cases if x['strategy'] == 'Furnace + AC' and
                    x['furnace_afue'] == c['baseline_furnace_afue_pct']]
    if len(baseline_ids) != 1:
        raise ValueError('Must have exactly one 80% (or configured AFUE) furnace + AC baseline')

    rate_col = 'Annual_Electricity_Decarbonization_Rate_pct'
    rate = float(c['grid_decarbonization_pct_per_year'])
    output_rows = []
    for year in range(1, years + 1):
        eprice = c['electricity_price_year1_usd_per_kwh'] * (1 + c['electricity_price_escalation_pct_per_year']/100)**(year - 1)
        gprice = c['gas_price_year1_usd_per_therm'] * (1 + c['gas_price_escalation_pct_per_year']/100)**(year - 1)
        multiplier = (1 - rate/100)**(year - 1)
        ratio = price_ratio(eprice, gprice)
        for case in cases:
            data = case['data']
            if case['source'] == 'table1':
                v = {col: float(data[col]) for col in RESULT_COLS}
                install = float(data['Total_Installed_Cost_USD'])
                v[EMISSIONS_COLS[0]] *= multiplier
                method = 'Table1 exact; grid scaled'
            elif case['source'] == 'table2':
                v, interp_method = interp(data, 'Electricity_to_Gas_Price_Ratio', ratio,
                                           f'{case["case_id"]} year {year} price ratio')
                v[EMISSIONS_COLS[0]] *= multiplier
                install = float(data.Total_Installed_Cost_USD.iloc[0])
                method = f'Table2 {interp_method}; grid scaled'
            else:
                annual = data[data.Year == year]
                if annual.empty:
                    raise ValueError(f'{case["case_id"]}: no Table3 record for year {year}')
                v, interp_method = interp(annual, rate_col, rate,
                                           f'{case["case_id"]} year {year} decarbonization rate')
                install = float(data.Total_Installed_Cost_USD.iloc[0])
                method = f'Table3 {interp_method}; already decarbonized'

            e, g = v[ENERGY_COLS[0]], v[ENERGY_COLS[1]]
            eco2, gco2 = v[EMISSIONS_COLS[0]], v[EMISSIONS_COLS[1]]
            gtherm = g / KBTU_PER_THERM
            ecost, gcost = e*eprice, gtherm*gprice
            output_rows.append({
                'Case_ID': case['case_id'], 'Strategy': case['strategy'],
                'Hybrid_Type': case['hybrid_type'], 'Furnace_AFUE_pct': case['furnace_afue'],
                'HP_Type': case['hp_type'], 'Switchover_Temperature_F': case['switchover'],
                'Location': c['location'], 'Vintage_Year': c['vintage_year'],
                'Floor_Area_sqft': c['floor_area_sqft'], 'Year': year,
                'Annual_Electricity_kWh': e, 'Annual_Gas_kBtu': g, 'Annual_Gas_therm': gtherm,
                'Peak_Hourly_Total_Electricity_Demand_kW': v[PEAK_COLS[0]],
                'Peak_Hourly_Heating_Electricity_Demand_kW': v[PEAK_COLS[1]],
                'Electricity_Price_USD_kWh': eprice, 'Gas_Price_USD_therm': gprice,
                'Electricity_Gas_Price_Ratio': ratio, 'Grid_MOER_Multiplier': multiplier,
                'Annual_Electricity_Cost_USD': ecost, 'Annual_Gas_Cost_USD': gcost,
                'Annual_Total_Energy_Cost_USD': ecost + gcost,
                'Annual_Electric_Emissions_lbs': eco2, 'Annual_Gas_Emissions_lbs': gco2,
                'Annual_Total_Emissions_lbs': eco2 + gco2,
                'Annual_Total_Emissions_metric_ton': (eco2+gco2)/METRIC_TON_LBS,
                'Installed_Cost_USD': install, 'Lookup_Method': method,
            })
    annual_results = pd.DataFrame(output_rows)
    sums = ['Annual_Electricity_kWh', 'Annual_Gas_therm', 'Annual_Gas_kBtu',
            'Annual_Electricity_Cost_USD', 'Annual_Gas_Cost_USD', 'Annual_Total_Energy_Cost_USD',
            'Annual_Electric_Emissions_lbs', 'Annual_Gas_Emissions_lbs',
            'Annual_Total_Emissions_lbs', 'Annual_Total_Emissions_metric_ton']
    case_info = ['Case_ID', 'Strategy', 'Hybrid_Type', 'Furnace_AFUE_pct', 'HP_Type',
                 'Switchover_Temperature_F', 'Location', 'Vintage_Year', 'Floor_Area_sqft', 'Installed_Cost_USD']
    summary = annual_results.groupby('Case_ID', as_index=False)[sums].sum()
    summary = annual_results[case_info].drop_duplicates('Case_ID').merge(summary, on='Case_ID', validate='one_to_one')
    summary.rename(columns={v: 'Total_15yr_' + v.removeprefix('Annual_') for v in sums}, inplace=True)
    # Peaks are power, not energy: summarize the largest annual peak over 15 years.
    peak_summary = annual_results.groupby('Case_ID', as_index=False)[PEAK_COLS].max()
    peak_summary.rename(columns={v: 'Max_15yr_' + v for v in PEAK_COLS}, inplace=True)
    summary = summary.merge(peak_summary, on='Case_ID', validate='one_to_one')
    summary['Total_15yr_Undiscounted_Cost_Including_Installed_USD'] = (
        summary['Total_15yr_Total_Energy_Cost_USD'] + summary['Installed_Cost_USD'])
    baseline = summary.loc[summary.Case_ID == baseline_ids[0]].iloc[0]
    summary['15yr_Cost_Savings_vs_Baseline_USD'] = (
        baseline['Total_15yr_Undiscounted_Cost_Including_Installed_USD'] -
        summary['Total_15yr_Undiscounted_Cost_Including_Installed_USD'])
    summary['15yr_Emission_Reduction_vs_Baseline_lbs'] = (
        baseline['Total_15yr_Total_Emissions_lbs'] - summary['Total_15yr_Total_Emissions_lbs'])
    summary['Baseline_Case_ID'] = baseline_ids[0]
    out_dir = Path(c['output_dir'])
    out_dir.mkdir(parents=True, exist_ok=True)
    annual_results.to_csv(out_dir / 'annual_results_all_strategies.csv', index=False)
    summary.to_csv(out_dir / 'lifecycle_summary_all_strategies.csv', index=False)
    return annual_results, summary


def main():
    annual, summary = lifecycle(CONFIG)
    print(f'Generated {len(summary)} distinct HVAC cases and {len(annual)} annual records.')
    print(summary.groupby('Strategy').size().to_string())
    print(f'Results saved to: {CONFIG["output_dir"]}')


if __name__ == '__main__':
    main()
