import pandas as pd
import numpy as np
import json

df = pd.read_excel('DATASET.xlsx')

stats = {}

# 1. Overall stats
stats['total_records'] = int(len(df))
stats['total_households'] = int(df['household_id'].nunique())
stats['total_energy_kwh'] = float(df['energy_consumption_kwh'].sum())
stats['total_peak_kwh'] = float(df['peak_hours_usage_kwh'].sum())
stats['mean_energy_kwh'] = float(df['energy_consumption_kwh'].mean())
stats['std_energy_kwh'] = float(df['energy_consumption_kwh'].std())
stats['median_energy_kwh'] = float(df['energy_consumption_kwh'].median())
stats['min_energy_kwh'] = float(df['energy_consumption_kwh'].min())
stats['max_energy_kwh'] = float(df['energy_consumption_kwh'].max())

stats['mean_peak_kwh'] = float(df['peak_hours_usage_kwh'].mean())
stats['std_peak_kwh'] = float(df['peak_hours_usage_kwh'].std())
stats['median_peak_kwh'] = float(df['peak_hours_usage_kwh'].median())
stats['min_peak_kwh'] = float(df['peak_hours_usage_kwh'].min())
stats['max_peak_kwh'] = float(df['peak_hours_usage_kwh'].max())

stats['mean_temp_c'] = float(df['avg_temperature_c'].mean())
stats['std_temp_c'] = float(df['avg_temperature_c'].std())
stats['min_temp_c'] = float(df['avg_temperature_c'].min())
stats['max_temp_c'] = float(df['avg_temperature_c'].max())

df['peak_ratio'] = df['peak_hours_usage_kwh'] / df['energy_consumption_kwh']
stats['mean_peak_ratio'] = float(df['peak_ratio'].mean())

# 2. AC Breakdown
ac_grp = df.groupby('has_ac').agg(
    count=('household_id', 'count'),
    mean_energy=('energy_consumption_kwh', 'mean'),
    std_energy=('energy_consumption_kwh', 'std'),
    total_energy=('energy_consumption_kwh', 'sum'),
    mean_peak=('peak_hours_usage_kwh', 'mean'),
    total_peak=('peak_hours_usage_kwh', 'sum')
).to_dict(orient='index')
stats['ac_breakdown'] = ac_grp

# 3. Household Size Breakdown
size_grp = df.groupby('household_size').agg(
    count=('household_id', 'count'),
    mean_energy=('energy_consumption_kwh', 'mean'),
    std_energy=('energy_consumption_kwh', 'std'),
    total_energy=('energy_consumption_kwh', 'sum'),
    mean_peak=('peak_hours_usage_kwh', 'mean'),
    mean_temp=('avg_temperature_c', 'mean')
).to_dict(orient='index')
stats['household_size_breakdown'] = size_grp

# 4. Household Size x AC
size_ac_df = df.groupby(['household_size', 'has_ac'])['energy_consumption_kwh'].agg(['mean', 'count']).reset_index()
stats['size_by_ac'] = size_ac_df.to_dict(orient='records')

# 5. Date-wise Trend
date_grp = df.groupby(df['date'].dt.strftime('%Y-%m-%d')).agg(
    records=('household_id', 'count'),
    total_energy_kwh=('energy_consumption_kwh', 'sum'),
    mean_energy_kwh=('energy_consumption_kwh', 'mean'),
    total_peak_kwh=('peak_hours_usage_kwh', 'sum'),
    mean_peak_kwh=('peak_hours_usage_kwh', 'mean'),
    mean_temp_c=('avg_temperature_c', 'mean')
).to_dict(orient='index')
stats['date_trend'] = date_grp

# 6. Correlations
df['ac_code'] = (df['has_ac'] == 'Yes').astype(int)
corr = df[['energy_consumption_kwh', 'household_size', 'avg_temperature_c', 'peak_hours_usage_kwh', 'ac_code']].corr().round(4).to_dict()
stats['correlations'] = corr

# 7. Anomaly / Outlier Counts
q1_e = df['energy_consumption_kwh'].quantile(0.25)
q3_e = df['energy_consumption_kwh'].quantile(0.75)
iqr_e = q3_e - q1_e
upper_bound_e = q3_e + 1.5 * iqr_e
lower_bound_e = max(0, q1_e - 1.5 * iqr_e)

stats['outlier_threshold_upper'] = float(upper_bound_e)
stats['outlier_count_upper'] = int((df['energy_consumption_kwh'] > upper_bound_e).sum())
stats['max_capacity_reached_20kwh'] = int((df['energy_consumption_kwh'] >= 20.0).sum())
stats['low_consumption_under_1kwh'] = int((df['energy_consumption_kwh'] <= 1.0).sum())
stats['critical_peak_usage_over_8kwh'] = int((df['peak_hours_usage_kwh'] >= 8.0).sum())

# 8. Cost calculations ($0.25/kWh standard tariff)
tariff = 0.25
stats['tariff_rate'] = tariff
stats['total_cost_usd'] = float(stats['total_energy_kwh'] * tariff)
stats['mean_daily_cost_per_hh'] = float(stats['mean_energy_kwh'] * tariff)
stats['ac_daily_cost_avg'] = float(ac_grp['Yes']['mean_energy'] * tariff)
stats['non_ac_daily_cost_avg'] = float(ac_grp['No']['mean_energy'] * tariff)

# 9. Temperature ranges
df['temp_bracket'] = pd.cut(df['avg_temperature_c'], bins=[10, 14, 17, 20, 23, 26], labels=['10-14C', '14-17C', '17-20C', '20-23C', '23-26C'])
temp_grp = df.groupby('temp_bracket', observed=False).agg(
    count=('household_id', 'count'),
    mean_energy=('energy_consumption_kwh', 'mean'),
    mean_peak=('peak_hours_usage_kwh', 'mean')
).to_dict(orient='index')
stats['temperature_bracket_breakdown'] = temp_grp

with open('dataset_analysis_output.json', 'w') as f:
    json.dump(stats, f, indent=2, default=str)

print("Analysis successfully written to dataset_analysis_output.json")
