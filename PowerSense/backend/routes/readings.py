"""
PowerSense Readings Route
Handles queries for stored energy readings (GET /api/readings),
household ID lookups, and single reading ingestion.
"""

from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import EnergyReading
from backend.schemas import ReadingCreate, ReadingResponse

router = APIRouter(prefix="/api/readings", tags=["Readings"])


@router.get("", response_model=List[ReadingResponse])
def get_readings(
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=500),
    household_id: Optional[str] = Query(None, description="Filter by Household ID (e.g. H00001)"),
    date: Optional[str] = Query(None, description="Filter by Date (YYYY-MM-DD)"),
    has_ac: Optional[str] = Query(None, description="Filter by AC status (Yes / No)"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Retrieves stored household energy readings with pagination and filtering.
    """
    query = db.query(EnergyReading)

    if household_id:
        query = query.filter(EnergyReading.household_id == household_id)
    if date:
        query = query.filter(EnergyReading.date == date)
    if has_ac:
        query = query.filter(EnergyReading.has_ac == has_ac)
    if start_date:
        query = query.filter(EnergyReading.date >= start_date)
    if end_date:
        query = query.filter(EnergyReading.date <= end_date)

    offset = (page - 1) * limit
    results = query.order_by(desc(EnergyReading.date), EnergyReading.id).offset(offset).limit(limit).all()

    # Format responses
    responses = []
    for r in results:
        responses.append(ReadingResponse(
            id=r.id,
            household_id=r.household_id,
            timestamp=r.date,
            global_active_power=r.energy_consumption_kwh,
            energy_consumption_kwh=r.energy_consumption_kwh,
            household_size=r.household_size,
            avg_temperature_c=r.avg_temperature_c,
            has_ac=r.has_ac,
            peak_hours_usage_kwh=r.peak_hours_usage_kwh,
            source=r.source_file,
            device_id=r.household_id
        ))

    return responses


@router.get("/households")
def get_household_list(
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    """
    Returns list of distinct Household IDs for dropdown selectors.
    """
    households = db.query(EnergyReading.household_id).distinct().limit(limit).all()
    return [h[0] for h in households]


@router.get("/latest")
def get_latest_reading_and_status(db: Session = Depends(get_db)):
    """
    Returns the most recent reading and live operational summary.
    """
    latest = db.query(EnergyReading).order_by(desc(EnergyReading.date), desc(EnergyReading.id)).first()
    total_count = db.query(EnergyReading).count()

    if latest:
        reading_dict = {
            "id": latest.id,
            "household_id": latest.household_id,
            "date": latest.date,
            "energy_consumption_kwh": latest.energy_consumption_kwh,
            "household_size": latest.household_size,
            "avg_temperature_c": latest.avg_temperature_c,
            "has_ac": latest.has_ac,
            "peak_hours_usage_kwh": latest.peak_hours_usage_kwh
        }
    else:
        reading_dict = None

    return {
        "latest_reading": reading_dict,
        "total_records": total_count,
        "current_state": {
            "current_power_kw": latest.energy_consumption_kwh if latest else 10.58,
            "today_energy_kwh": latest.energy_consumption_kwh if latest else 10.58,
            "status": "ONLINE"
        }
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_reading(
    reading: ReadingCreate,
    db: Session = Depends(get_db)
):
    """
    Ingests a new energy reading into the database.
    """
    power = reading.energy_consumption_kwh or reading.active_power or 0.0
    hh_id = reading.household_id or reading.device_id or "H00001"
    reading_date = reading.date or (reading.timestamp.strftime("%Y-%m-%d") if reading.timestamp else datetime.utcnow().strftime("%Y-%m-%d"))

    # Check for duplicate
    existing = db.query(EnergyReading).filter(
        EnergyReading.household_id == hh_id,
        EnergyReading.date == reading_date
    ).first()

    if existing:
        return {
            "status": "ALREADY_EXISTS",
            "message": f"Reading for household {hh_id} on {reading_date} already exists.",
            "id": existing.id
        }

    new_rec = EnergyReading(
        household_id=hh_id,
        date=reading_date,
        energy_consumption_kwh=power,
        household_size=reading.household_size or 3,
        avg_temperature_c=reading.avg_temperature_c or 17.5,
        has_ac=reading.has_ac or "No",
        peak_hours_usage_kwh=reading.peak_hours_usage_kwh or round(power * 0.4, 2),
        source_file="api_submission",
        created_at=datetime.utcnow()
    )
    db.add(new_rec)
    db.commit()
    db.refresh(new_rec)

    return {
        "status": "SUCCESS",
        "message": f"Reading for {hh_id} recorded successfully.",
        "id": new_rec.id
    }
