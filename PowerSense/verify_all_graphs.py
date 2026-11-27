"""
Comprehensive Verification Script for PowerSense Chart Endpoints
Tests all 28 dedicated graph endpoints across:
- Module 1 (6 graphs)
- Module 2 (6 graphs)
- Module 3 (6 graphs)
- Module 4 (10 graphs)
- Main Dashboard (6 graphs overview)
"""

import sys
import os
from pathlib import Path

# Add project root to path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from fastapi.testclient import TestClient
from backend.main import app

def run_tests():
    client = TestClient(app)
    print("=" * 70)
    print("POWERSENSE DEDICATED GRAPHS VERIFICATION SUITE")
    print("=" * 70)

    # 1. MODULE 1
    m1_endpoints = [
        ("/api/charts/forecast/history", "Graph 1: Historical Consumption (Line)"),
        ("/api/charts/forecast/comparison", "Graph 2: Actual vs Predicted (Line)"),
        ("/api/charts/forecast/future", "Graph 3: Future Energy Forecast (Line)"),
        ("/api/charts/forecast/households", "Graph 4: Household Forecast Comparison (Bar)"),
        ("/api/charts/forecast/error", "Graph 5: Forecast Error Analysis (Bar)"),
        ("/api/charts/forecast/performance", "Graph 6: LSTM Model Performance (Bar)"),
    ]
    print("\n--- MODULE 1: DEEP LEARNING ENERGY FORECASTING (6 GRAPHS) ---")
    for ep, desc in m1_endpoints:
        res = client.get(ep)
        assert res.status_code == 200, f"Failed {ep}: {res.status_code}"
        data = res.json()
        print(f"  ✓ {desc}: status={res.status_code}, keys={list(data.keys())}")

    # 2. MODULE 2
    m2_endpoints = [
        ("/api/charts/anomalies/distribution", "Graph 1: Normal vs Potential Anomalies (Donut)"),
        ("/api/charts/anomalies/scatter", "Graph 2: Energy vs Anomaly (Scatter)"),
        ("/api/charts/anomalies/reconstruction-histogram", "Graph 3: Reconstruction Error Distribution (Histogram)"),
        ("/api/charts/anomalies/reconstruction-timeline", "Graph 4: Reconstruction Error vs Threshold (Timeline)"),
        ("/api/charts/anomalies/households", "Graph 5: Household-wise Anomaly Count (Bar)"),
        ("/api/charts/anomalies/daily-trend", "Graph 6: Daily Potential Anomaly Trend (Line)"),
    ]
    print("\n--- MODULE 2: ELECTRICITY CONSUMPTION ANOMALY DETECTION (6 GRAPHS) ---")
    for ep, desc in m2_endpoints:
        res = client.get(ep)
        assert res.status_code == 200, f"Failed {ep}: {res.status_code}"
        data = res.json()
        print(f"  ✓ {desc}: status={res.status_code}, keys={list(data.keys())}")

    # 3. MODULE 3
    m3_endpoints = [
        ("/api/charts/alerts/severity", "Graph 1: Alert Severity Distribution (Donut)"),
        ("/api/charts/alerts/trend", "Graph 2: Daily Alert Trend (Line)"),
        ("/api/charts/alerts/households", "Graph 3: Household-wise Alert Count (Bar)"),
        ("/api/charts/alerts/categories", "Graph 4: Energy by Alert Category (Bar)"),
        ("/api/charts/alerts/peak-comparison", "Graph 5: Peak-Hour vs Total Consumption (Bar)"),
        ("/api/charts/alerts/status", "Graph 6: Acknowledged vs Unacknowledged (Donut)"),
    ]
    print("\n--- MODULE 3: ENERGY ALERT AND CONSUMPTION ANALYSIS (6 GRAPHS) ---")
    for ep, desc in m3_endpoints:
        res = client.get(ep)
        assert res.status_code == 200, f"Failed {ep}: {res.status_code}"
        data = res.json()
        print(f"  ✓ {desc}: status={res.status_code}, keys={list(data.keys())}")

    # 4. MODULE 4
    m4_endpoints = [
        ("/api/charts/analytics/distribution", "Graph 1: Overall Energy Distribution (Histogram)"),
        ("/api/charts/analytics/daily", "Graph 2: Daily Average Energy Consumption (Line)"),
        ("/api/charts/analytics/households", "Graph 3: Household-wise Energy Consumption (Bar)"),
        ("/api/charts/analytics/ac-comparison", "Graph 4: AC vs Non-AC Consumption (Bar)"),
        ("/api/charts/analytics/household-size", "Graph 5: Household Size vs Energy (Bar/Scatter)"),
        ("/api/charts/analytics/temperature", "Graph 6: Temperature vs Energy (Brackets/Scatter)"),
        ("/api/charts/analytics/peak-analysis", "Graph 7: Peak-Hour Consumption Analysis (Bar)"),
        ("/api/charts/models/performance", "Graph 8: Model Performance Comparison (Bar)"),
        ("/api/charts/forecast/comparison", "Graph 9: Forecast Evaluation (Line)"),
        ("/api/charts/anomalies/reconstruction-timeline", "Graph 10: Anomaly Detection Performance (Line)"),
    ]
    print("\n--- MODULE 4: VISUALIZATION & PERFORMANCE EVALUATION (10 GRAPHS) ---")
    for ep, desc in m4_endpoints:
        res = client.get(ep)
        assert res.status_code == 200, f"Failed {ep}: {res.status_code}"
        data = res.json()
        print(f"  ✓ {desc}: status={res.status_code}, keys={list(data.keys())}")

    # 5. MAIN DASHBOARD OVERVIEW
    print("\n--- MAIN DASHBOARD: 6 DEDICATED OVERVIEW GRAPHS ---")
    res = client.get("/api/charts/dashboard/overview")
    assert res.status_code == 200, f"Failed dashboard overview: {res.status_code}"
    dash_data = res.json()
    assert "daily_energy" in dash_data, "Missing daily_energy"
    assert "household_comparison" in dash_data, "Missing household_comparison"
    assert "ac_comparison" in dash_data, "Missing ac_comparison"
    assert "anomalies_trend" in dash_data, "Missing anomalies_trend"
    assert "alerts_breakdown" in dash_data, "Missing alerts_breakdown"
    assert "forecast_overview" in dash_data, "Missing forecast_overview"
    print(f"  ✓ Graph 1: Daily Energy: {len(dash_data['daily_energy'])} items")
    print(f"  ✓ Graph 2: Household Comparison: {len(dash_data['household_comparison'])} items")
    print(f"  ✓ Graph 3: AC vs Non-AC: {len(dash_data['ac_comparison'])} items")
    print(f"  ✓ Graph 4: Anomalies Trend: {len(dash_data['anomalies_trend'])} items")
    print(f"  ✓ Graph 5: Alerts Breakdown: {len(dash_data['alerts_breakdown'])} items")
    print(f"  ✓ Graph 6: Forecast Overview: status={dash_data['forecast_overview']['status']}")

    print("\n" + "=" * 70)
    print("ALL 28 DEDICATED GRAPHS AND ENDPOINTS PASSED VERIFICATION!")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
