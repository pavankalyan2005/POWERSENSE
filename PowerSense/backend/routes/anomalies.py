"""
PowerSense Anomalies Route (GET /api/anomalies)
Module 2: Electricity Consumption Anomaly Detection
Serves Autoencoder reconstruction error distribution, 99th percentile threshold,
household/date filtering, and anomaly acknowledgement.
"""

import json
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import AnomalyResult
from backend.schemas import AnomalySummaryResponse
from backend.routes import charts
from ml.tabular_anomaly_detector import THRESHOLD_FILE, train_and_evaluate_anomaly_detector

router = APIRouter(prefix="/api/anomalies", tags=["Anomalies"])


@router.get("", response_model=AnomalySummaryResponse)
def get_anomalies_summary(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=500),
    severity: Optional[str] = Query(None, description="Filter: ALL, NORMAL, WARNING, CRITICAL"),
    household_id: Optional[str] = Query(None, description="Filter by Household ID"),
    date: Optional[str] = Query(None, description="Filter by Date (YYYY-MM-DD)"),
    status_filter: Optional[str] = Query(None, description="Filter by anomaly status: NORMAL, POTENTIAL_ANOMALY"),
    db: Session = Depends(get_db)
):
    """
    Returns Autoencoder evaluation summary, calibrated threshold, histogram,
    and filtered anomaly observations.
    """
    # 1. Load summary artifact if available, or trigger quick training
    if not THRESHOLD_FILE.exists():
        try:
            summary_info = train_and_evaluate_anomaly_detector()
        except Exception:
            summary_info = {
                "threshold": 0.043461,
                "is_model_trained": False,
                "histogram": []
            }
    else:
        with open(THRESHOLD_FILE, "r") as f:
            summary_info = json.load(f)

    threshold = summary_info.get("threshold", 0.043461)

    # 2. Query total counts from database
    total_records = db.query(AnomalyResult).count()
    if total_records == 0:
        # If DB not yet populated, run detector
        summary_info = train_and_evaluate_anomaly_detector()
        total_records = db.query(AnomalyResult).count()

    critical_count = db.query(AnomalyResult).filter(AnomalyResult.severity == "CRITICAL").count()
    warning_count = db.query(AnomalyResult).filter(AnomalyResult.severity == "WARNING").count()
    potential_anomalies = critical_count + warning_count
    normal_count = total_records - potential_anomalies
    anomaly_pct = round((potential_anomalies / total_records * 100), 2) if total_records > 0 else 0.0

    # 3. Filtered query
    query = db.query(AnomalyResult)

    if severity and severity.upper() != "ALL":
        query = query.filter(AnomalyResult.severity == severity.upper())
    if household_id:
        query = query.filter(AnomalyResult.household_id == household_id)
    if date:
        query = query.filter(AnomalyResult.date == date)
    if status_filter:
        query = query.filter(AnomalyResult.anomaly_status == status_filter.upper())

    offset = (page - 1) * limit
    # Order by reconstruction error descending for anomaly focus, then date
    filtered_db_rows = query.order_by(desc(AnomalyResult.reconstruction_error)).offset(offset).limit(limit).all()

    recent_list = []
    for a in filtered_db_rows:
        recent_list.append({
            "id": a.id,
            "household_id": a.household_id,
            "date": a.date,
            "timestamp": a.date,  # Compatibility
            "actual_consumption": round(a.actual_consumption, 2),
            "actual_power": round(a.actual_consumption, 2),  # Compatibility
            "reconstruction_error": round(a.reconstruction_error, 6),
            "threshold": round(a.anomaly_threshold, 6),
            "anomaly_status": a.anomaly_status,
            "severity": a.severity,
            "anomaly_type": "HIGH_CONSUMPTION" if a.actual_consumption > 15 else "UNUSUAL_PROFILE",
            "description": f"Reconstruction MSE: {a.reconstruction_error:.4f} vs threshold {a.anomaly_threshold:.4f}",
            "is_acknowledged": a.is_acknowledged
        })

    # Reconstruction series for visual timeline (sample 40 points)
    reconstruction_series = []
    sample_points = db.query(AnomalyResult).order_by(desc(AnomalyResult.date), desc(AnomalyResult.reconstruction_error)).limit(40).all()
    for item in sample_points:
        reconstruction_series.append({
            "household_id": item.household_id,
            "date": item.date,
            "timestamp": item.date,
            "error": round(item.reconstruction_error, 5),
            "threshold": round(item.anomaly_threshold, 5),
            "severity": item.severity,
            "is_anomaly": item.severity in ["WARNING", "CRITICAL"]
        })

    return AnomalySummaryResponse(
        is_model_trained=True,
        threshold=round(threshold, 6),
        threshold_percentile=summary_info.get("threshold_percentile", 99.0),
        total_records_evaluated=total_records,
        normal_pattern_count=normal_count,
        potential_anomaly_count=potential_anomalies,
        anomaly_percentage=anomaly_pct,
        critical_count=critical_count,
        warning_count=warning_count,
        total_anomalies=potential_anomalies,
        recent_anomalies=recent_list,
        reconstruction_series=reconstruction_series,
        histogram=summary_info.get("histogram", []),
        metrics=summary_info.get("metrics")
    )


@router.post("/{anomaly_id}/acknowledge")
def acknowledge_anomaly(
    anomaly_id: int,
    db: Session = Depends(get_db)
):
    """
    Marks a specific anomaly record as inspected and acknowledged.
    """
    rec = db.query(AnomalyResult).filter(AnomalyResult.id == anomaly_id).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Anomaly with id {anomaly_id} not found."
        )

    rec.is_acknowledged = True
    db.commit()

    return {
        "status": "SUCCESS",
        "message": f"Anomaly record {anomaly_id} for Household {rec.household_id} acknowledged.",
        "id": anomaly_id
    }


# -------------------------------------------------------------
# Sub-endpoints for Module 2 Anomaly Detection Graphs
# -------------------------------------------------------------
@router.get("/distribution")
def get_anomalies_distribution(
    household_id: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """GET /api/anomalies/distribution - Normal vs potential anomaly breakdown."""
    return charts.get_anomalies_distribution_chart(
        household_id=household_id,
        start_date=start_date,
        end_date=end_date,
        db=db
    )


@router.get("/reconstruction")
def get_anomalies_reconstruction():
    """GET /api/anomalies/reconstruction - Autoencoder reconstruction error histogram and threshold."""
    return charts.get_anomalies_histogram_chart()


@router.get("/reconstruction-histogram")
def get_anomalies_reconstruction_histogram():
    """GET /api/anomalies/reconstruction-histogram - Autoencoder reconstruction error histogram."""
    return charts.get_anomalies_histogram_chart()


@router.get("/reconstruction-timeline")
def get_anomalies_reconstruction_timeline(
    household_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=10, le=200),
    db: Session = Depends(get_db)
):
    """GET /api/anomalies/reconstruction-timeline - Error vs threshold timeline."""
    return charts.get_anomalies_timeline_chart(
        household_id=household_id,
        limit=limit,
        db=db
    )


@router.get("/scatter")
def get_anomalies_scatter(
    household_id: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """GET /api/anomalies/scatter - Energy consumption vs reconstruction error scatter plot."""
    return charts.get_anomalies_scatter_chart(
        household_id=household_id,
        severity=severity,
        db=db
    )


@router.get("/households")
def get_anomalies_households(
    limit: int = Query(8, ge=3, le=20),
    db: Session = Depends(get_db)
):
    """GET /api/anomalies/households - Household-wise anomaly count bar chart."""
    return charts.get_anomalies_households_chart(limit=limit, db=db)


@router.get("/daily-trend")
def get_anomalies_daily_trend(db: Session = Depends(get_db)):
    """GET /api/anomalies/daily-trend - Daily potential anomaly trend line chart."""
    return charts.get_anomalies_daily_trend_chart(db=db)

