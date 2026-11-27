"""
PowerSense Energy Alerts Route (GET /api/alerts)
Module 3: Energy Alert and Consumption Analysis
Serves persistent alerts generated from Autoencoder reconstruction anomalies and consumption rules,
with filtering by severity, status, household ID, and date.
"""

from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import Alert
from backend.schemas import AlertResponse
from backend.routes import charts

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


@router.get("", response_model=List[AlertResponse])
def get_alerts(
    severity: Optional[str] = Query(None, description="Filter: WARNING, CRITICAL, or ALL"),
    is_acknowledged: Optional[bool] = Query(None, description="Filter by acknowledgement status"),
    household_id: Optional[str] = Query(None, description="Filter by Household ID"),
    alert_type: Optional[str] = Query(None, description="Filter: UNUSUAL_CONSUMPTION, HIGH_PEAK_USAGE, REPEATED_ANOMALY, CONSUMPTION_LIMIT_EXCEEDED"),
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db)
):
    """
    Retrieves energy alerts with filtering, sorting, and pagination.
    """
    query = db.query(Alert)

    if severity and severity.upper() != "ALL":
        query = query.filter(Alert.severity == severity.upper())
    if is_acknowledged is not None:
        query = query.filter(Alert.acknowledgement_status == is_acknowledged)
    if household_id:
        query = query.filter(Alert.household_id == household_id)
    if alert_type and alert_type.upper() != "ALL":
        query = query.filter(Alert.alert_type == alert_type.upper())
    if start_date:
        query = query.filter(Alert.created_at >= start_date)
    if end_date:
        query = query.filter(Alert.created_at <= end_date)

    offset = (page - 1) * limit
    alerts = query.order_by(desc(Alert.created_at), desc(Alert.id)).offset(offset).limit(limit).all()

    # Format for response
    responses = []
    for a in alerts:
        responses.append(AlertResponse(
            id=a.id,
            household_id=a.household_id,
            alert_type=a.alert_type,
            message=a.message,
            severity=a.severity,
            alert_level=a.severity,  # Compatibility
            created_at=a.created_at,
            timestamp=a.created_at,  # Compatibility
            acknowledgement_status=a.acknowledgement_status,
            is_acknowledged=a.acknowledgement_status  # Compatibility
        ))

    return responses


@router.get("/summary")
def get_alerts_summary(db: Session = Depends(get_db)):
    """
    Returns aggregate alert statistics for dashboard KPI cards.
    """
    total = db.query(Alert).count()
    unack = db.query(Alert).filter(Alert.acknowledgement_status == False).count()
    critical = db.query(Alert).filter(Alert.severity == "CRITICAL").count()
    warning = db.query(Alert).filter(Alert.severity == "WARNING").count()

    # Category breakdown
    categories = {}
    cat_rows = db.query(Alert.alert_type).all()
    for (ct,) in cat_rows:
        categories[ct] = categories.get(ct, 0) + 1

    return {
        "total_alerts": total,
        "unacknowledged_alerts": unack,
        "critical_alerts": critical,
        "warning_alerts": warning,
        "category_breakdown": categories
    }


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db)
):
    """
    Acknowledges a specific alert.
    """
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with id {alert_id} not found."
        )

    alert.acknowledgement_status = True
    db.commit()

    return {
        "status": "SUCCESS",
        "message": f"Alert {alert_id} for Household {alert.household_id} acknowledged.",
        "id": alert_id
    }


@router.post("/generate")
def generate_alerts_from_detections(db: Session = Depends(get_db)):
    """
    Evaluates current energy readings and anomaly results to generate operational alerts.
    Includes strict deduplication to avoid inserting duplicates on refresh.
    """
    from backend.models import EnergyReading, AnomalyResult

    new_alerts_count = 0

    # 1. Unusual consumption alerts from AnomalyResult
    anomalies = db.query(AnomalyResult).filter(AnomalyResult.severity != "NORMAL").all()
    for anom in anomalies:
        existing = db.query(Alert).filter(
            Alert.household_id == anom.household_id,
            Alert.alert_type == "UNUSUAL_CONSUMPTION",
            Alert.message.contains(anom.date)
        ).first()
        if not existing:
            alert = Alert(
                household_id=anom.household_id,
                alert_type="UNUSUAL_CONSUMPTION",
                message=f"Potential consumption anomaly on {anom.date}: Reconstruction error {anom.reconstruction_error:.4f} exceeded threshold {anom.anomaly_threshold:.4f}.",
                severity=anom.severity,
                acknowledgement_status=False
            )
            db.add(alert)
            new_alerts_count += 1

    # 2. Consumption limit alerts (>= 18 kWh)
    high_readings = db.query(EnergyReading).filter(EnergyReading.energy_consumption_kwh >= 18.0).all()
    for r in high_readings:
        existing = db.query(Alert).filter(
            Alert.household_id == r.household_id,
            Alert.alert_type == "CONSUMPTION_LIMIT_EXCEEDED",
            Alert.message.contains(r.date)
        ).first()
        if not existing:
            alert = Alert(
                household_id=r.household_id,
                alert_type="CONSUMPTION_LIMIT_EXCEEDED",
                message=f"High consumption of {r.energy_consumption_kwh:.1f} kWh on {r.date} approached meter limit.",
                severity="CRITICAL" if r.energy_consumption_kwh >= 19.5 else "WARNING",
                acknowledgement_status=False
            )
            db.add(alert)
            new_alerts_count += 1

    db.commit()
    total = db.query(Alert).count()
    return {
        "status": "SUCCESS",
        "new_alerts_generated": new_alerts_count,
        "total_alerts": total,
        "message": f"Generated {new_alerts_count} new alerts with zero duplicates (Total: {total})."
    }


@router.post("/acknowledge-all")
def acknowledge_all_alerts(db: Session = Depends(get_db)):
    """
    Acknowledges all pending alerts in bulk.
    """
    updated_count = db.query(Alert).filter(Alert.acknowledgement_status == False).update({
        "acknowledgement_status": True
    })
    db.commit()

    return {
        "status": "SUCCESS",
        "acknowledged_count": updated_count,
        "message": f"All {updated_count} active alerts have been acknowledged."
    }


# -------------------------------------------------------------
# Sub-endpoints for Module 3 Alert & Consumption Analysis Graphs
# -------------------------------------------------------------
@router.get("/severity")
def get_alerts_severity(
    household_id: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """GET /api/alerts/severity - Alert severity donut chart (CRITICAL vs WARNING)."""
    return charts.get_alerts_severity_chart(household_id=household_id, db=db)


@router.get("/trend")
def get_alerts_trend(db: Session = Depends(get_db)):
    """GET /api/alerts/trend - Daily alert generation trend line chart."""
    return charts.get_alerts_trend_chart(db=db)


@router.get("/households")
def get_alerts_households(
    limit: int = Query(10, ge=3, le=25),
    db: Session = Depends(get_db)
):
    """GET /api/alerts/households - Household-wise alert count bar chart."""
    return charts.get_alerts_households_chart(limit=limit, db=db)


@router.get("/categories")
def get_alerts_categories(db: Session = Depends(get_db)):
    """GET /api/alerts/categories - Energy consumption by alert category bar chart."""
    return charts.get_alerts_categories_chart(db=db)


@router.get("/peak-comparison")
def get_alerts_peak_comparison(
    limit: int = Query(10, ge=3, le=20),
    db: Session = Depends(get_db)
):
    """GET /api/alerts/peak-comparison - Peak-hour vs total consumption for top alerted households."""
    return charts.get_alerts_peak_comparison_chart(limit=limit, db=db)


@router.get("/status")
def get_alerts_status(db: Session = Depends(get_db)):
    """GET /api/alerts/status - Acknowledged vs pending review donut chart."""
    return charts.get_alerts_status_chart(db=db)

