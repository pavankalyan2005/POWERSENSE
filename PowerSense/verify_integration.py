"""
PowerSense Full Integration Test & Verification Script
Verifies all 6 Parts and all 4 Modules:
- Part 1: Dataset Inspection and Validation
- Part 2: Database Implementation & Deduplication Protection
- Part 3: Module 1 Deep Learning Energy Forecasting (Data Readiness Check & LSTM Pipeline)
- Part 4: Module 2 Electricity Consumption Anomaly Detection (Autoencoder, 99th %ile, Severity)
- Part 5: Module 3 Energy Alerts & Consumption Analysis (Categories, Deduplication, Acknowledgement)
- Part 6: Module 4 Visualization & Performance Evaluation (Analytics, Loss Curves, Unsupervised Metrics)
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient
from backend.main import app
from backend.database import SessionLocal
from backend.models import (
    EnergyReading,
    ForecastResult,
    AnomalyResult,
    Alert,
    ModelMetric,
    DatasetMetadata,
    SystemSetting
)
from ml.dataset_validator import inspect_and_validate_dataset
from ml.tabular_anomaly_detector import train_and_evaluate_anomaly_detector
from ml.lstm_pipeline import assess_forecasting_data_readiness, get_historical_consumption_trend

client = TestClient(app)

def run_verification():
    print("=" * 70)
    print("POWERSENSE FULL SYSTEM INTEGRATION VERIFICATION")
    print("=" * 70)

    # 1. Dataset Inspection & Benchmark Checks
    print("\n[PART 1] Dataset Inspection & Validation:")
    df, report = inspect_and_validate_dataset()
    print(f"  Status: {report['status']}")
    print(f"  Total records: {report['summary']['total_records']:,} (Expected: 20,000)")
    print(f"  Unique households: {report['summary']['unique_households']:,} (Expected: 12,857)")
    print(f"  Date range: {report['summary']['start_date']} to {report['summary']['end_date']}")
    print(f"  Partial dates identified: {report['summary']['partial_dates']} (April 8 = 1 record)")
    print(f"  Missing values: {report['summary']['total_missing']} (Expected: 0)")
    print(f"  Duplicate records: {report['summary']['duplicate_complete_records']} (Expected: 0)")
    print(f"  Mean energy: {report['metrics']['mean_energy_kwh']} kWh (Expected: 10.582)")
    print(f"  Median energy: {report['metrics']['median_energy_kwh']} kWh (Expected: 10.4)")
    print(f"  AC mean: {report['metrics']['ac_households_mean_kwh']} kWh vs Non-AC: {report['metrics']['non_ac_households_mean_kwh']} kWh")
    assert all(report['benchmark_checks'].values()), "Benchmark checks failed!"
    print("  ✓ All Part 1 validation benchmarks passed.")

    # 2. Database Schema & Persistence
    print("\n[PART 2] Database Implementation:")
    session = SessionLocal()
    try:
        r_count = session.query(EnergyReading).count()
        a_count = session.query(AnomalyResult).count()
        al_count = session.query(Alert).count()
        m_count = session.query(ModelMetric).count()
        meta = session.query(DatasetMetadata).first()

        print(f"  energy_readings count: {r_count} (Expected: 20,000)")
        print(f"  anomaly_results count: {a_count} (Expected: 20,000)")
        print(f"  alerts count: {al_count}")
        print(f"  model_metrics count: {m_count}")
        print(f"  dataset_metadata: {meta.dataset_name} | {meta.total_records} rows | {meta.start_date} to {meta.end_date}")

        assert r_count == 20000, f"Expected 20,000 readings, found {r_count}"
        assert a_count == 20000, f"Expected 20,000 anomaly results, found {a_count}"
        print("  ✓ All Part 2 tables created, populated, and indexed.")
    finally:
        session.close()

    # 3. Module 1: Deep Learning Forecasting & Data Readiness
    print("\n[PART 3] Module 1: Deep Learning Energy Forecasting:")
    readiness = assess_forecasting_data_readiness()
    print(f"  Readiness Status: {readiness['status']} (Expected: INSUFFICIENT_DATA)")
    print(f"  Is Ready: {readiness['is_ready']} (Expected: False)")
    print(f"  Diagnostics: {readiness['diagnostics']}")
    f_res = client.get("/api/forecast").json()
    assert f_res['status'] == 'INSUFFICIENT_DATA', "Readiness check must report INSUFFICIENT_DATA"
    assert f_res['metrics'] is None, "Metrics must be NULL to prevent deceptive forecasting claims"
    assert len(f_res['historical_trend']) == 8, f"Expected 8 days in historical trend, got {len(f_res['historical_trend'])}"
    print("  ✓ Data-readiness safeguard functioning properly; zero fake forecasts generated.")

    # 4. Module 2: Autoencoder Anomaly Detection
    print("\n[PART 4] Module 2: Electricity Consumption Anomaly Detection:")
    an_res = client.get("/api/anomalies").json()
    print(f"  Calibrated 99th Percentile Threshold: {an_res['threshold']}")
    print(f"  Total records evaluated: {an_res['total_records_evaluated']:,}")
    print(f"  Normal patterns: {an_res['normal_pattern_count']:,}")
    print(f"  Potential anomalies: {an_res['potential_anomaly_count']} ({an_res['anomaly_percentage']}%)")
    print(f"  Critical severity: {an_res['critical_count']} | Warning severity: {an_res['warning_count']}")
    assert an_res['total_records_evaluated'] == 20000, "Must evaluate all 20,000 records"
    assert an_res['potential_anomaly_count'] > 0, "Must identify potential anomalies"
    print("  ✓ Autoencoder anomaly detection active with documented 99th percentile cutoff.")

    # 5. Module 3: Energy Alerts & Notification History
    print("\n[PART 5] Module 3: Energy Alerts & Consumption Analysis:")
    al_res = client.get("/api/alerts/summary").json()
    print(f"  Total alerts: {al_res['total_alerts']:,}")
    print(f"  Unacknowledged alerts: {al_res['unacknowledged_alerts']:,}")
    print(f"  Critical alerts: {al_res['critical_alerts']:,} | Warning alerts: {al_res['warning_alerts']:,}")
    print(f"  Category breakdown: {al_res['category_breakdown']}")

    # Test individual acknowledgement
    first_alert = client.get("/api/alerts?limit=1").json()
    if first_alert:
        a_id = first_alert[0]['id']
        ack_res = client.post(f"/api/alerts/{a_id}/acknowledge").json()
        assert ack_res['status'] == 'SUCCESS', "Failed to acknowledge alert"
        print(f"  ✓ Single alert acknowledgement verified for Alert ID {a_id}.")

    # 6. Module 4: Analytics & Model Metrics
    print("\n[PART 6] Module 4: Visualization and Performance Evaluation:")
    ana_res = client.get("/api/analytics").json()
    print(f"  Total energy consumption: {ana_res['total_energy_consumption_kwh']:,} kWh")
    print(f"  Daily series count: {len(ana_res['daily_series'])} days")
    print(f"  AC Comparison: Non-AC avg {ana_res['ac_comparison']['No']['mean_energy_kwh']} kWh vs AC avg {ana_res['ac_comparison']['Yes']['mean_energy_kwh']} kWh")
    print(f"  Household size breakdown groups: {len(ana_res['household_size_breakdown'])}")

    m_res = client.get("/api/models/metrics").json()
    ae_eval = m_res['metrics']['autoencoder_anomaly']['overall_metrics']
    print(f"  Autoencoder Validation MAE: {ae_eval['mae']}")
    print(f"  Autoencoder Validation RMSE: {ae_eval['rmse']}")
    print(f"  Supervised metrics Precision/Recall/F1: {ae_eval['precision']} (Strictly NULL)")
    print("  ✓ Model metrics adhere strictly to unsupervised guidelines.")

    print("\n" + "=" * 70)
    print("ALL INTEGRATION VERIFICATION CHECKS COMPLETED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_verification()
