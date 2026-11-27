"""
PowerSense Pydantic Request & Response Schemas
Defines structured data contracts for Readings, Forecasting, Anomalies, Alerts, Analytics, and Model Metrics.
"""

from datetime import datetime
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field


# -------------------------------------------------------------
# 1. READINGS SCHEMAS
# -------------------------------------------------------------
class EnergyReadingItem(BaseModel):
    id: int
    household_id: str
    date: str
    energy_consumption_kwh: float
    household_size: int
    avg_temperature_c: float
    has_ac: str
    peak_hours_usage_kwh: float
    source_file: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ReadingResponse(BaseModel):
    # Compatibility model with existing frontend types
    id: int
    household_id: Optional[str] = "H00001"
    timestamp: str
    global_active_power: float
    energy_consumption_kwh: Optional[float] = None
    household_size: Optional[int] = None
    avg_temperature_c: Optional[float] = None
    has_ac: Optional[str] = None
    peak_hours_usage_kwh: Optional[float] = None
    source: Optional[str] = "dataset"
    device_id: Optional[str] = "H00001"

    class Config:
        from_attributes = True


class ReadingCreate(BaseModel):
    household_id: Optional[str] = "H00001"
    device_id: Optional[str] = "SMART_METER_01"
    date: Optional[str] = None
    timestamp: Optional[datetime] = None
    active_power: Optional[float] = None
    energy_consumption_kwh: Optional[float] = None
    household_size: Optional[int] = 3
    avg_temperature_c: Optional[float] = 18.0
    has_ac: Optional[str] = "Yes"
    peak_hours_usage_kwh: Optional[float] = None


# -------------------------------------------------------------
# 2. FORECASTING SCHEMAS
# -------------------------------------------------------------
class ForecastReadiness(BaseModel):
    is_ready: bool
    status: str
    message: str
    diagnostics: Optional[Dict[str, Any]] = None
    requirements: Optional[List[str]] = None


class ForecastResponse(BaseModel):
    status: str
    is_model_trained: bool
    readiness: Optional[ForecastReadiness] = None
    current_power_kw: float = 0.0
    horizons: Dict[str, Optional[float]]  # "1h", "6h", "24h"
    total_predicted_24h_kwh: float = 0.0
    hourly_forecast: List[Dict[str, Any]] = []
    historical_vs_predicted: List[Dict[str, Any]] = []
    historical_trend: List[Dict[str, Any]] = []
    metrics: Optional[Dict[str, Any]] = None


# -------------------------------------------------------------
# 3. ANOMALY SCHEMAS
# -------------------------------------------------------------
class AnomalyItem(BaseModel):
    id: int
    household_id: str
    date: str
    actual_consumption: float
    reconstruction_error: float
    anomaly_threshold: float
    anomaly_status: str
    severity: str
    model_version: str
    is_acknowledged: bool = False

    class Config:
        from_attributes = True


class AnomalySummaryResponse(BaseModel):
    is_model_trained: bool
    threshold: float
    threshold_percentile: Optional[float] = 99.0
    total_records_evaluated: int
    normal_pattern_count: int
    potential_anomaly_count: int
    anomaly_percentage: float
    critical_count: int
    warning_count: int
    total_anomalies: int  # Compatibility alias
    recent_anomalies: List[Dict[str, Any]]
    reconstruction_series: List[Dict[str, Any]]
    histogram: Optional[List[Dict[str, Any]]] = None
    metrics: Optional[Dict[str, Any]] = None


# -------------------------------------------------------------
# 4. ALERT SCHEMAS
# -------------------------------------------------------------
class AlertResponse(BaseModel):
    id: int
    household_id: str
    alert_type: str
    message: str
    severity: str
    alert_level: Optional[str] = None  # Compatibility alias for severity
    created_at: datetime
    timestamp: Optional[datetime] = None  # Compatibility alias
    acknowledgement_status: bool
    is_acknowledged: Optional[bool] = None

    class Config:
        from_attributes = True


class AlertSummaryResponse(BaseModel):
    total_alerts: int
    unacknowledged_alerts: int
    critical_alerts: int
    warning_alerts: int
    alerts: List[Dict[str, Any]]


# -------------------------------------------------------------
# 5. MODEL TRAINING & METRICS SCHEMAS
# -------------------------------------------------------------
class ModelTrainRequest(BaseModel):
    epochs: int = Field(default=15, ge=1, le=100)
    batch_size: int = Field(default=64, ge=16, le=512)
    percentile_threshold: float = Field(default=99.0, ge=90.0, le=99.9)
    force_retrain: bool = False


class ModelMetricsResponse(BaseModel):
    models: List[Dict[str, Any]]
    metrics: Dict[str, Any]


# -------------------------------------------------------------
# 6. DATASET METADATA SCHEMAS
# -------------------------------------------------------------
class DatasetStatusResponse(BaseModel):
    dataset_name: str
    source_file: str
    total_records: int
    household_count: int
    start_date: Optional[str]
    end_date: Optional[str]
    imported_at: Optional[datetime]
    is_validated: bool
    partial_dates: List[str] = ["2025-04-08"]
    summary_metrics: Optional[Dict[str, Any]] = None
    benchmark_checks: Optional[Dict[str, Any]] = None
    data_limitation_warning: str


# -------------------------------------------------------------
# 7. SYSTEM SETTINGS SCHEMAS
# -------------------------------------------------------------
class SettingsUpdate(BaseModel):
    tariff_rate: Optional[float] = None
    default_replay_speed: Optional[float] = None
    critical_threshold_ratio: Optional[float] = None
    anomaly_percentile_threshold: Optional[float] = None
    high_consumption_limit_kwh: Optional[float] = None

class SystemSettingsUpdate(SettingsUpdate):
    pass


# -------------------------------------------------------------
# 8. REPLAY SCHEMAS
# -------------------------------------------------------------
class ReplayStartRequest(BaseModel):
    speed: float = Field(default=1.0, ge=0.1, le=60.0)
    start_index: int = Field(default=0, ge=0)


class ReplayStatusResponse(BaseModel):
    is_running: bool
    is_paused: bool
    speed: float
    current_index: int
    total_records: int = 0
    total_available_rows: Optional[int] = None
    current_timestamp: Optional[str] = None
    current_power_kw: Optional[float] = None


