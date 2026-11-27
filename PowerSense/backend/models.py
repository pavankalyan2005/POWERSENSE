"""
PowerSense SQLAlchemy Database Models
Defines relational schema for household energy readings, autoencoder anomaly results,
forecast results, alerts, model metrics, and dataset metadata.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, Float, String, Boolean, DateTime, Text, UniqueConstraint, Index
from sqlalchemy.orm import relationship

from backend.database import Base


class EnergyReading(Base):
    """
    Table: energy_readings
    Stores household electricity measurements imported from Excel or IoT streams.
    """
    __tablename__ = "energy_readings"

    id = Column(Integer, primary_key=True, index=True)
    household_id = Column(String(50), nullable=False, index=True)
    date = Column(String(20), nullable=False, index=True)  # Format: YYYY-MM-DD
    energy_consumption_kwh = Column(Float, nullable=False)
    household_size = Column(Integer, nullable=False)
    avg_temperature_c = Column(Float, nullable=False)
    has_ac = Column(String(10), nullable=False)  # "Yes" / "No"
    peak_hours_usage_kwh = Column(Float, nullable=False)
    source_file = Column(String(100), default="household_energy_under_1MB.xlsx")
    created_at = Column(DateTime, default=datetime.utcnow)

    # Unique constraint to prevent duplicate ingestion of the same household-date reading
    __table_args__ = (
        UniqueConstraint("household_id", "date", name="uq_household_date"),
        Index("ix_readings_household_date", "household_id", "date"),
    )

    # Compatibility properties for legacy views
    @property
    def timestamp(self):
        return self.date

    @property
    def global_active_power(self):
        return self.energy_consumption_kwh


class ForecastResult(Base):
    """
    Table: forecast_results
    Stores LSTM or multi-horizon load forecasting outputs.
    """
    __tablename__ = "forecast_results"

    id = Column(Integer, primary_key=True, index=True)
    household_id = Column(String(50), nullable=False, index=True)
    forecast_date = Column(String(20), nullable=False, index=True)
    predicted_consumption = Column(Float, nullable=False)
    actual_consumption = Column(Float, nullable=True)
    forecast_horizon = Column(String(20), nullable=False)  # e.g. "1-day", "24h"
    model_version = Column(String(50), nullable=False, default="LSTM_v1.0")
    evaluation_status = Column(String(50), nullable=False, default="PENDING")

    __table_args__ = (
        Index("ix_forecast_hh_date", "household_id", "forecast_date"),
    )


class AnomalyResult(Base):
    """
    Table: anomaly_results
    Stores Autoencoder reconstruction error and anomaly status for each observation.
    """
    __tablename__ = "anomaly_results"

    id = Column(Integer, primary_key=True, index=True)
    household_id = Column(String(50), nullable=False, index=True)
    date = Column(String(20), nullable=False, index=True)
    actual_consumption = Column(Float, nullable=False)
    reconstruction_error = Column(Float, nullable=False)
    anomaly_threshold = Column(Float, nullable=False)
    anomaly_status = Column(String(20), nullable=False)  # "NORMAL", "POTENTIAL_ANOMALY"
    severity = Column(String(20), nullable=False)        # "NORMAL", "WARNING", "CRITICAL"
    model_version = Column(String(50), nullable=False, default="Autoencoder_v1.0")
    is_acknowledged = Column(Boolean, default=False)

    __table_args__ = (
        UniqueConstraint("household_id", "date", name="uq_anomaly_hh_date"),
        Index("ix_anomaly_hh_date", "household_id", "date"),
        Index("ix_anomaly_severity", "severity"),
    )


class Alert(Base):
    """
    Table: alerts
    Stores actionable alerts generated from Autoencoder anomalies and consumption thresholds.
    """
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    household_id = Column(String(50), nullable=False, index=True)
    alert_type = Column(String(50), nullable=False)  # UNUSUAL_CONSUMPTION, HIGH_PEAK_USAGE, REPEATED_ANOMALY, CONSUMPTION_LIMIT_EXCEEDED
    message = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False)    # "WARNING", "CRITICAL"
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    acknowledgement_status = Column(Boolean, default=False)

    __table_args__ = (
        UniqueConstraint("household_id", "alert_type", "message", name="uq_alert_entry"),
        Index("ix_alerts_hh_status", "household_id", "acknowledgement_status"),
    )

    # Compatibility alias
    @property
    def alert_level(self):
        return self.severity

    @property
    def is_acknowledged(self):
        return self.acknowledgement_status

    @is_acknowledged.setter
    def is_acknowledged(self, val):
        self.acknowledgement_status = bool(val)


class ModelMetric(Base):
    """
    Table: model_metrics
    Stores evaluation metrics for trained models.
    Unsupported supervised metrics remain NULL.
    """
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(50), nullable=False, index=True)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    mape = Column(Float, nullable=True)
    precision = Column(Float, nullable=True)
    recall = Column(Float, nullable=True)
    f1_score = Column(Float, nullable=True)
    training_date = Column(DateTime, default=datetime.utcnow)
    evaluation_date = Column(DateTime, default=datetime.utcnow)
    evaluation_status = Column(String(50), nullable=False)


class DatasetMetadata(Base):
    """
    Table: dataset_metadata
    Tracks imported datasets, provenance, record counts, and temporal boundaries.
    """
    __tablename__ = "dataset_metadata"

    id = Column(Integer, primary_key=True, index=True)
    dataset_name = Column(String(100), default="Sampled Household Energy Data")
    source_file = Column(String(100), default="household_energy_under_1MB.xlsx")
    total_records = Column(Integer, default=0)
    household_count = Column(Integer, default=0)
    start_date = Column(String(50), nullable=True)
    end_date = Column(String(50), nullable=True)
    imported_at = Column(DateTime, default=datetime.utcnow)


class SystemSetting(Base):
    """
    Table: system_settings
    Stores operational thresholds, tariff rates, and runtime configurations.
    """
    __tablename__ = "system_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(50), unique=True, nullable=False)
    value = Column(String(255), nullable=False)
    description = Column(String(255), nullable=True)


# Aliases for backward compatibility with legacy service modules
ForecastPrediction = ForecastResult
DetectedAnomaly = AnomalyResult
EnergyAlert = Alert
ModelTrainingRecord = ModelMetric

