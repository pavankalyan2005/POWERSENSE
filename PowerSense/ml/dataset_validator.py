"""
PowerSense Dataset Inspection & Validation Module
Performs comprehensive data auditing on household_energy_under_1MB.xlsx:
- Validates columns, data types, and date ranges
- Checks missing values, complete duplicates, and household-date duplicates
- Validates non-negativity and domain rules (Peak <= Total)
- Verifies reference statistical benchmarks
- Preserves raw source and generates cleaned dataset artifact
"""

import os
from pathlib import Path
from typing import Dict, Any, Tuple
import pandas as pd
import numpy as np

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_EXCEL_PATH = DATA_DIR / "household_energy_under_1MB.xlsx"
# Fallback if in root
if not RAW_EXCEL_PATH.exists():
    ROOT_EXCEL = BASE_DIR.parent / "household_energy_under_1MB.xlsx"
    if ROOT_EXCEL.exists():
        RAW_EXCEL_PATH = ROOT_EXCEL

PROCESSED_CSV_PATH = DATA_DIR / "processed" / "household_energy_under_1MB_cleaned.csv"
VALIDATION_REPORT_PATH = BASE_DIR / "reports" / "dataset_validation_report.json"

EXPECTED_COLUMNS = [
    "Household_ID",
    "Date",
    "Energy_Consumption_kWh",
    "Household_Size",
    "Avg_Temperature_C",
    "Has_AC",
    "Peak_Hours_Usage_kWh"
]

REFERENCE_BENCHMARKS = {
    "total_records": 20000,
    "unique_households": 12857,
    "start_date": "2025-04-01",
    "end_date": "2025-04-08",
    "missing_values": 0,
    "duplicate_complete_records": 0,
    "duplicate_household_date_pairs": 0,
    "mean_energy_kwh": 10.582,
    "median_energy_kwh": 10.4,
    "min_energy_kwh": 0.5,
    "max_energy_kwh": 20.0,
    "mean_household_size": 3.49,
    "mean_temperature_c": 17.52,
    "mean_peak_usage_kwh": 4.324,
    "ac_mean_energy_kwh": 12.55,
    "non_ac_mean_energy_kwh": 8.66
}


def inspect_and_validate_dataset(excel_path: Path = None) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Reads, audits, and validates the primary Excel dataset.
    Returns cleaned DataFrame and validation results dictionary.
    """
    if excel_path is None:
        excel_path = RAW_EXCEL_PATH

    if not Path(excel_path).exists():
        raise FileNotFoundError(f"Target Excel dataset not found at: {excel_path}")

    # 1. Read Excel file & inspect sheets
    xl = pd.ExcelFile(excel_path)
    sheet_names = xl.sheet_names
    target_sheet = sheet_names[0]
    df = pd.read_excel(excel_path, sheet_name=target_sheet)

    # 2. Check column conformance
    actual_columns = df.columns.tolist()
    missing_cols = [c for c in EXPECTED_COLUMNS if c not in actual_columns]
    if missing_cols:
        raise ValueError(f"Dataset missing required columns: {missing_cols}")

    # Standardize column order
    df = df[EXPECTED_COLUMNS].copy()

    # 3. Clean and standardize types
    df["Household_ID"] = df["Household_ID"].astype(str).str.strip()
    df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
    df["Energy_Consumption_kWh"] = pd.to_numeric(df["Energy_Consumption_kWh"], errors="coerce")
    df["Household_Size"] = pd.to_numeric(df["Household_Size"], errors="coerce").astype(int)
    df["Avg_Temperature_C"] = pd.to_numeric(df["Avg_Temperature_C"], errors="coerce")
    df["Has_AC"] = df["Has_AC"].astype(str).str.strip().str.capitalize()
    df["Peak_Hours_Usage_kWh"] = pd.to_numeric(df["Peak_Hours_Usage_kWh"], errors="coerce")

    # 4. Audit missing and duplicate values
    missing_counts = df.isnull().sum().to_dict()
    total_missing = int(sum(missing_counts.values()))
    duplicate_complete = int(df.duplicated().sum())
    duplicate_hh_date = int(df.duplicated(subset=["Household_ID", "Date"]).sum())

    # 5. Domain rule violations
    negative_energy = int((df["Energy_Consumption_kWh"] < 0).sum())
    negative_size = int((df["Household_Size"] <= 0).sum())
    negative_peak = int((df["Peak_Hours_Usage_kWh"] < 0).sum())
    peak_exceeds_total = int((df["Peak_Hours_Usage_kWh"] > df["Energy_Consumption_kWh"]).sum())

    # 6. Statistical aggregates
    total_records = len(df)
    unique_households = int(df["Household_ID"].nunique())
    start_date = str(df["Date"].min())
    end_date = str(df["Date"].max())

    date_counts = df["Date"].value_counts().sort_index().to_dict()
    partial_dates = [d for d, cnt in date_counts.items() if cnt < 500]  # April 8 has 1 record

    mean_energy = float(round(df["Energy_Consumption_kWh"].mean(), 3))
    median_energy = float(round(df["Energy_Consumption_kWh"].median(), 3))
    min_energy = float(df["Energy_Consumption_kWh"].min())
    max_energy = float(df["Energy_Consumption_kWh"].max())

    mean_size = float(round(df["Household_Size"].mean(), 2))
    mean_temp = float(round(df["Avg_Temperature_C"].mean(), 2))
    mean_peak = float(round(df["Peak_Hours_Usage_kWh"].mean(), 3))

    ac_means = df.groupby("Has_AC")["Energy_Consumption_kWh"].mean().round(2).to_dict()
    ac_mean_val = float(ac_means.get("Yes", 0.0))
    non_ac_mean_val = float(ac_means.get("No", 0.0))

    # 7. Validation against reference benchmarks
    benchmark_checks = {
        "records_match": total_records == REFERENCE_BENCHMARKS["total_records"],
        "households_match": unique_households == REFERENCE_BENCHMARKS["unique_households"],
        "date_range_match": (start_date == REFERENCE_BENCHMARKS["start_date"] and end_date == REFERENCE_BENCHMARKS["end_date"]),
        "zero_missing": total_missing == 0,
        "zero_duplicates": duplicate_complete == 0 and duplicate_hh_date == 0,
        "mean_energy_match": abs(mean_energy - REFERENCE_BENCHMARKS["mean_energy_kwh"]) < 0.01,
        "median_energy_match": abs(median_energy - REFERENCE_BENCHMARKS["median_energy_kwh"]) < 0.01,
        "ac_mean_match": abs(ac_mean_val - REFERENCE_BENCHMARKS["ac_mean_energy_kwh"]) < 0.05,
        "non_ac_mean_match": abs(non_ac_mean_val - REFERENCE_BENCHMARKS["non_ac_mean_energy_kwh"]) < 0.05,
        "zero_negative_consumption": negative_energy == 0,
        "zero_peak_exceeds_total": peak_exceeds_total == 0
    }

    all_passed = all(benchmark_checks.values())

    report = {
        "status": "VALIDATED" if all_passed else "FAILED",
        "file_name": Path(excel_path).name,
        "sheets": sheet_names,
        "columns": EXPECTED_COLUMNS,
        "summary": {
            "total_records": total_records,
            "unique_households": unique_households,
            "start_date": start_date,
            "end_date": end_date,
            "partial_dates": partial_dates,
            "date_counts": date_counts,
            "missing_values": missing_counts,
            "total_missing": total_missing,
            "duplicate_complete_records": duplicate_complete,
            "duplicate_household_date_pairs": duplicate_hh_date,
            "negative_consumption_records": negative_energy,
            "peak_exceeds_total_records": peak_exceeds_total
        },
        "metrics": {
            "mean_energy_kwh": mean_energy,
            "median_energy_kwh": median_energy,
            "min_energy_kwh": min_energy,
            "max_energy_kwh": max_energy,
            "mean_household_size": mean_size,
            "mean_temperature_c": mean_temp,
            "mean_peak_usage_kwh": mean_peak,
            "ac_households_mean_kwh": ac_mean_val,
            "non_ac_households_mean_kwh": non_ac_mean_val
        },
        "benchmark_checks": benchmark_checks,
        "data_limitation_warning": (
            "Temporal coverage is restricted to 8 calendar days (2025-04-01 to 2025-04-08). "
            "April 8, 2025 contains only 1 record and is designated as a partial date. "
            "Data lacks sub-hourly (15-min or 1-hour) sequential continuity per household."
        )
    }

    # 8. Save cleaned dataset
    PROCESSED_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED_CSV_PATH, index=False)

    # Also save report
    VALIDATION_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    import json
    with open(VALIDATION_REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2)

    return df, report


if __name__ == "__main__":
    df, report = inspect_and_validate_dataset()
    print("=== PowerSense Dataset Validation ===")
    print("Status:", report["status"])
    print(f"Total Records: {report['summary']['total_records']:,}")
    print(f"Unique Households: {report['summary']['unique_households']:,}")
    print(f"Date Range: {report['summary']['start_date']} to {report['summary']['end_date']}")
    print(f"Mean Energy: {report['metrics']['mean_energy_kwh']} kWh (AC: {report['metrics']['ac_households_mean_kwh']} kWh, Non-AC: {report['metrics']['non_ac_households_mean_kwh']} kWh)")
    print(f"Benchmark Checks Passed: {all(report['benchmark_checks'].values())}")
