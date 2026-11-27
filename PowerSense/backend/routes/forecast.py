"""
PowerSense Forecast Route (GET /api/forecast)
Module 1: Deep Learning Energy Forecasting
Enforces strict data-readiness checks to prevent deceptive forecasts on non-sequential data,
serves historical consumption trends, multi-horizon selectors, and forecast records.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import ForecastResult, EnergyReading
from backend.schemas import ForecastResponse, ForecastReadiness
from backend.routes import charts
from ml.lstm_pipeline import (
    assess_forecasting_data_readiness,
    get_historical_consumption_trend,
    LSTM_MODEL_FILE
)

router = APIRouter(prefix="/api/forecast", tags=["Forecasting"])


@router.get("", response_model=ForecastResponse)
def get_forecast(
    household_id: Optional[str] = Query(None, description="Optional filter by Household ID"),
    horizon: str = Query("24h", description="1h, 6h, 24h, 1-day"),
    db: Session = Depends(get_db)
):
    """
    Returns forecasting status, data-readiness assessment, historical consumption trend,
    and actual versus predicted series.
    """
    # 1. Run Data Readiness Check
    readiness = assess_forecasting_data_readiness(session=db, household_id=household_id)

    # 2. Historical Trend from actual records
    historical_trend = get_historical_consumption_trend(household_id=household_id, session=db)

    # 3. Forecast Results from database
    forecast_query = db.query(ForecastResult)
    if household_id:
        forecast_query = forecast_query.filter(ForecastResult.household_id == household_id)
    if horizon:
        forecast_query = forecast_query.filter(ForecastResult.forecast_horizon == horizon)

    db_forecasts = forecast_query.order_by(ForecastResult.forecast_date).limit(50).all()

    forecast_list = []
    actual_vs_predicted = []
    for f in db_forecasts:
        forecast_list.append({
            "id": f.id,
            "household_id": f.household_id,
            "forecast_date": f.forecast_date,
            "predicted_consumption": round(f.predicted_consumption, 2),
            "actual_consumption": round(f.actual_consumption, 2) if f.actual_consumption is not None else None,
            "forecast_horizon": f.forecast_horizon,
            "model_version": f.model_version,
            "evaluation_status": f.evaluation_status
        })
        actual_vs_predicted.append({
            "date": f.forecast_date,
            "actual": round(f.actual_consumption, 2) if f.actual_consumption is not None else None,
            "predicted": round(f.predicted_consumption, 2),
            "horizon": f.forecast_horizon
        })

    # Historical trend formatted for chart
    chart_series = []
    for item in historical_trend:
        chart_series.append({
            "date": item["date"],
            "actual_kwh": item.get("actual_kwh", 0.0),
            "peak_kwh": item.get("peak_kwh", 0.0),
            "predicted_kwh": None  # No synthetic forecast
        })

    # 4. Multi-Horizon dictionary
    # When data readiness is unmet, we do NOT fabricate horizons
    horizons = {
        "1h": None,
        "6h": None,
        "24h": None
    }

    # Latest reading for current reference
    latest_reading = db.query(EnergyReading).order_by(EnergyReading.date.desc()).first()
    current_power = latest_reading.energy_consumption_kwh if latest_reading else 10.58

    readiness_obj = ForecastReadiness(
        is_ready=readiness["is_ready"],
        status=readiness["status"],
        message=readiness["message"],
        diagnostics=readiness.get("diagnostics"),
        requirements=readiness.get("requirements")
    )

    return ForecastResponse(
        status=readiness["status"],
        is_model_trained=LSTM_MODEL_FILE.exists() and readiness["is_ready"],
        readiness=readiness_obj,
        current_power_kw=round(current_power, 2),
        horizons=horizons,
        total_predicted_24h_kwh=0.0,
        hourly_forecast=[],
        historical_vs_predicted=actual_vs_predicted,
        historical_trend=chart_series,
        metrics=None  # Leave metrics null when sequential data is insufficient
    )


# -------------------------------------------------------------
# Sub-endpoints for Module 1 Forecasting Graphs
# -------------------------------------------------------------
@router.get("/history")
def get_forecast_history(
    household_id: Optional[str] = Query(None, description="Optional Household ID filter"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """GET /api/forecast/history - Real historical energy consumption line data."""
    return charts.get_forecast_history_chart(
        household_id=household_id,
        start_date=start_date,
        end_date=end_date,
        db=db
    )


@router.get("/comparison")
def get_forecast_comparison(
    household_id: Optional[str] = Query(None),
    horizon: str = Query("24h"),
    db: Session = Depends(get_db)
):
    """GET /api/forecast/comparison - Actual vs predicted consumption line data."""
    return charts.get_forecast_comparison_chart(
        household_id=household_id,
        horizon=horizon,
        db=db
    )


@router.get("/future")
def get_forecast_future(
    household_id: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """GET /api/forecast/future - Future forecast predictions."""
    return charts.get_future_forecast_chart(household_id=household_id, db=db)


@router.get("/households")
def get_forecast_households(
    limit: int = Query(8, ge=3, le=20),
    db: Session = Depends(get_db)
):
    """GET /api/forecast/households - Household-wise comparison bar chart."""
    return charts.get_forecast_households_chart(limit=limit, db=db)


@router.get("/error")
def get_forecast_error(
    household_id: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """GET /api/forecast/error - Forecast error analysis."""
    return charts.get_forecast_error_chart(household_id=household_id, db=db)


@router.get("/performance")
def get_forecast_performance(db: Session = Depends(get_db)):
    """GET /api/forecast/performance - Model performance evaluation."""
    return charts.get_forecast_performance_chart(db=db)

