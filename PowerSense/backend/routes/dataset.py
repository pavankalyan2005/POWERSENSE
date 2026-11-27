"""
PowerSense Dataset Management Route (GET/POST /api/dataset)
Provides dataset provenance, validation results, preview records,
and upload processing for household_energy_under_1MB.xlsx.
"""

import shutil
from pathlib import Path
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, UploadFile, File, BackgroundTasks, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
import pandas as pd

from backend.database import get_db
from backend.models import DatasetMetadata, EnergyReading
from backend.schemas import DatasetStatusResponse
from ml.dataset_validator import inspect_and_validate_dataset, VALIDATION_REPORT_PATH, PROCESSED_CSV_PATH
from ml.import_and_setup_db import initialize_database_and_import

router = APIRouter(prefix="/api/dataset", tags=["Dataset"])

DATASET_ACTION_STATE = {
    "is_processing": False,
    "progress_percent": 0.0,
    "message": "Ready"
}


@router.get("/status", response_model=DatasetStatusResponse)
def get_dataset_status(db: Session = Depends(get_db)):
    """
    Returns the real status and audited metadata of the imported dataset.
    """
    meta = db.query(DatasetMetadata).first()
    total_records = db.query(EnergyReading).count()
    households = db.query(EnergyReading.household_id).distinct().count()

    import json
    report = {}
    if VALIDATION_REPORT_PATH.exists():
        try:
            with open(VALIDATION_REPORT_PATH, "r") as f:
                report = json.load(f)
        except Exception:
            pass

    return DatasetStatusResponse(
        dataset_name=meta.dataset_name if meta else "Sampled Household Energy Data",
        source_file=meta.source_file if meta else "household_energy_under_1MB.xlsx",
        total_records=total_records,
        household_count=households,
        start_date=meta.start_date if meta else "2025-04-01",
        end_date=meta.end_date if meta else "2025-04-08",
        imported_at=meta.imported_at if meta else None,
        is_validated=report.get("status") == "VALIDATED",
        partial_dates=["2025-04-08"],
        summary_metrics=report.get("metrics"),
        benchmark_checks=report.get("benchmark_checks"),
        data_limitation_warning=(
            "Temporal coverage is restricted to 8 calendar days (2025-04-01 to 2025-04-08). "
            "April 8, 2025 contains only 1 record and is designated as a partial date. "
            "Data lacks sub-hourly (15-min or 1-hour) sequential continuity per household."
        )
    )


@router.get("/preview")
def preview_dataset(
    type: str = Query("readings", description="readings, raw, daily"),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """
    Returns sample records from the validated database.
    """
    readings = db.query(EnergyReading).order_by(EnergyReading.id).limit(limit).all()
    rows = []
    for r in readings:
        rows.append({
            "Household_ID": r.household_id,
            "Date": r.date,
            "Energy_Consumption_kWh": r.energy_consumption_kwh,
            "Household_Size": r.household_size,
            "Avg_Temperature_C": r.avg_temperature_c,
            "Has_AC": r.has_ac,
            "Peak_Hours_Usage_kWh": r.peak_hours_usage_kwh
        })

    return {
        "type": type,
        "count": len(rows),
        "data": rows
    }


@router.post("/revalidate")
def revalidate_dataset(background_tasks: BackgroundTasks):
    """
    Re-runs dataset inspection, validation checks, and database synchronization.
    """
    def _task():
        DATASET_ACTION_STATE["is_processing"] = True
        DATASET_ACTION_STATE["message"] = "Validating dataset..."
        try:
            inspect_and_validate_dataset()
            initialize_database_and_import(force_reimport=True)
            DATASET_ACTION_STATE["message"] = "Dataset re-validated and imported successfully."
        except Exception as e:
            DATASET_ACTION_STATE["message"] = f"Validation failed: {str(e)}"
        finally:
            DATASET_ACTION_STATE["is_processing"] = False

    background_tasks.add_task(_task)
    return {
        "status": "STARTED",
        "message": "Dataset validation and import task started in background."
    }


@router.post("/upload")
async def upload_dataset_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    POST /api/dataset/upload
    Handles uploading and ingestion of Excel or CSV energy dataset files.
    - Validates file format and schema
    - Ingests records with duplicate suppression (INSERT OR IGNORE)
    - Updates DatasetMetadata
    - Returns updated counts and audit statistics
    """
    if not file.filename.endswith((".xlsx", ".xls", ".csv")):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Please upload an Excel (.xlsx, .xls) or CSV file."
        )

    upload_dir = Path(__file__).resolve().parent.parent.parent / "data"
    upload_dir.mkdir(parents=True, exist_ok=True)
    destination = upload_dir / file.filename

    with open(destination, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        # Validate dataset
        df, report = inspect_and_validate_dataset(destination)

        # Ingest records safely with duplicate prevention
        now = datetime.utcnow()
        readings_data = []
        for row in df.itertuples(index=False):
            readings_data.append({
                "household_id": str(row.Household_ID),
                "date": str(row.Date),
                "energy_consumption_kwh": float(row.Energy_Consumption_kWh),
                "household_size": int(row.Household_Size),
                "avg_temperature_c": float(row.Avg_Temperature_C),
                "has_ac": str(row.Has_AC),
                "peak_hours_usage_kwh": float(row.Peak_Hours_Usage_kWh),
                "source_file": file.filename,
                "created_at": now
            })

        from backend.database import engine
        from sqlalchemy import text
        chunk_size = 5000
        with engine.begin() as conn:
            for i in range(0, len(readings_data), chunk_size):
                chunk = readings_data[i:i + chunk_size]
                stmt = text("""
                    INSERT OR IGNORE INTO energy_readings 
                    (household_id, date, energy_consumption_kwh, household_size, avg_temperature_c, has_ac, peak_hours_usage_kwh, source_file, created_at)
                    VALUES (:household_id, :date, :energy_consumption_kwh, :household_size, :avg_temperature_c, :has_ac, :peak_hours_usage_kwh, :source_file, :created_at)
                """)
                conn.execute(stmt, chunk)

        # Update metadata
        total_records = db.query(EnergyReading).count()
        household_count = db.query(func.count(func.distinct(EnergyReading.household_id))).scalar() or 0
        min_date = db.query(func.min(EnergyReading.date)).scalar()
        max_date = db.query(func.max(EnergyReading.date)).scalar()

        meta = db.query(DatasetMetadata).first()
        if not meta:
            meta = DatasetMetadata(
                dataset_name=file.filename,
                source_file=file.filename,
                total_records=total_records,
                household_count=household_count,
                start_date=min_date,
                end_date=max_date,
                imported_at=now
            )
            db.add(meta)
        else:
            meta.source_file = file.filename
            meta.total_records = total_records
            meta.household_count = household_count
            meta.start_date = min_date
            meta.end_date = max_date
            meta.imported_at = now
        db.commit()

        return {
            "status": "SUCCESS",
            "message": f"Successfully imported {file.filename}. Database now contains {total_records:,} verified records across {household_count:,} households.",
            "total_records": total_records,
            "household_count": household_count,
            "date_range": {
                "start_date": min_date,
                "end_date": max_date
            },
            "validation_report": report
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Dataset validation or ingestion failed: {str(e)}"
        )
