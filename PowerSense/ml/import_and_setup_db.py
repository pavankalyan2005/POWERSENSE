"""
PowerSense Database Setup & Dataset Ingestion
Initializes SQLite database with exact schema and ingests 20,000 validated readings
with deduplication protection (UniqueConstraint on household_id and date).
"""

import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
from sqlalchemy import text

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import engine, SessionLocal, Base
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


def initialize_database_and_import(force_reimport: bool = False):
    """
    Creates tables if not present, and ingests the 20,000 Excel records
    without inserting duplicates.
    """
    print("Creating/updating database tables...")
    Base.metadata.create_all(bind=engine)

    session = SessionLocal()
    try:
        # Check current reading count
        existing_count = session.query(EnergyReading).count()
        print(f"Existing records in energy_readings: {existing_count}")

        if existing_count == 20000 and not force_reimport:
            print("Database already contains exactly 20,000 records. Skipping bulk re-insertion.")
        else:
            if force_reimport and existing_count > 0:
                print("Force re-import requested. Clearing existing energy_readings...")
                session.query(EnergyReading).delete()
                session.commit()

            print("Validating dataset from Excel...")
            df, report = inspect_and_validate_dataset()

            print("Ingesting records into SQLite energy_readings table...")
            # Use SQLite INSERT OR IGNORE via raw query or chunks for performance
            readings_data = []
            now = datetime.utcnow()
            for row in df.itertuples(index=False):
                readings_data.append({
                    "household_id": str(row.Household_ID),
                    "date": str(row.Date),
                    "energy_consumption_kwh": float(row.Energy_Consumption_kWh),
                    "household_size": int(row.Household_Size),
                    "avg_temperature_c": float(row.Avg_Temperature_C),
                    "has_ac": str(row.Has_AC),
                    "peak_hours_usage_kwh": float(row.Peak_Hours_Usage_kWh),
                    "source_file": "household_energy_under_1MB.xlsx",
                    "created_at": now
                })

            # Bulk insert in chunks of 5000 using OR IGNORE
            chunk_size = 5000
            total_inserted = 0
            with engine.begin() as conn:
                for i in range(0, len(readings_data), chunk_size):
                    chunk = readings_data[i:i + chunk_size]
                    stmt = text("""
                        INSERT OR IGNORE INTO energy_readings 
                        (household_id, date, energy_consumption_kwh, household_size, avg_temperature_c, has_ac, peak_hours_usage_kwh, source_file, created_at)
                        VALUES (:household_id, :date, :energy_consumption_kwh, :household_size, :avg_temperature_c, :has_ac, :peak_hours_usage_kwh, :source_file, :created_at)
                    """)
                    conn.execute(stmt, chunk)
                    total_inserted += len(chunk)

            final_count = session.query(EnergyReading).count()
            print(f"Total records in energy_readings after ingestion: {final_count}")

        # Update or Insert DatasetMetadata
        meta = session.query(DatasetMetadata).filter(DatasetMetadata.source_file == "household_energy_under_1MB.xlsx").first()
        if not meta:
            meta = DatasetMetadata(
                dataset_name="Sampled Household Energy Data",
                source_file="household_energy_under_1MB.xlsx",
                total_records=20000,
                household_count=12857,
                start_date="2025-04-01",
                end_date="2025-04-08",
                imported_at=datetime.utcnow()
            )
            session.add(meta)
        else:
            meta.total_records = 20000
            meta.household_count = 12857
            meta.start_date = "2025-04-01"
            meta.end_date = "2025-04-08"
            meta.imported_at = datetime.utcnow()

        # Initialize Default Settings if missing
        settings_defaults = {
            "tariff_rate": "0.25",
            "anomaly_percentile_threshold": "99.0",
            "high_consumption_limit_kwh": "18.0",
            "peak_ratio_limit": "0.65"
        }
        for k, v in settings_defaults.items():
            existing_s = session.query(SystemSetting).filter(SystemSetting.key == k).first()
            if not existing_s:
                session.add(SystemSetting(key=k, value=v, description=f"Default setting for {k}"))

        session.commit()
        print("Dataset metadata and system settings successfully registered.")

    finally:
        session.close()


if __name__ == "__main__":
    initialize_database_and_import()
