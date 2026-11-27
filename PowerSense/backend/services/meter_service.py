"""
PowerSense Meter Ingestion & Inference Service
Processes real-time readings from Smart Meters (IoT) or Historical Replay,
runs live LSTM forecasting & Autoencoder anomaly detection, generates alerts,
and persists records into SQLite database.
"""

import os
import logging
from datetime import datetime, timezone
from collections import deque
from typing import Dict, Any, Optional, List
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.database import SessionLocal
from backend.models import EnergyReading, ForecastPrediction, DetectedAnomaly, EnergyAlert, SystemSetting
from backend.services.websocket_manager import ws_manager
from ml.predict import is_forecasting_model_ready, predict_next_horizons
from ml.detect_anomalies import is_anomaly_model_ready, detect_consumption_anomaly

logger = logging.getLogger("PowerSense.MeterService")

# Buffer storing recent readings: stores up to 100 historical readings for sliding window
READINGS_BUFFER = deque(maxlen=200)

# In-memory aggregated summary for fast dashboard access
CURRENT_STATE = {
    "current_power_kw": 0.0,
    "voltage": 230.0,
    "current_amps": 0.0,
    "today_energy_kwh": 0.0,
    "predicted_24h_kwh": 0.0,
    "estimated_cost": 0.0,
    "total_anomalies": 0,
    "energy_status": "NORMAL",
    "last_timestamp": None,
    "mode": "IDLE",  # "HISTORICAL", "REPLAY", "SMART_METER"
    "tariff_rate": 0.25  # default $0.25 / kWh
}


def get_tariff_rate(db: Session) -> float:
    """Gets configurable tariff rate from system settings or default."""
    try:
        setting = db.query(SystemSetting).filter(SystemSetting.key == "tariff_rate").first()
        if setting and setting.value:
            return float(setting.value)
    except Exception:
        pass
    return CURRENT_STATE["tariff_rate"]


async def process_incoming_reading(
    reading_data: Dict[str, Any],
    source: str = "smart_meter",
    db: Optional[Session] = None
) -> Dict[str, Any]:
    """
    Ingests one reading, performs ML predictions, records alerts and anomalies,
    updates state, and broadcasts tick via WebSocket.
    """
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    try:
        # 1. Parse fields
        ts = reading_data.get("timestamp")
        if isinstance(ts, str):
            try:
                timestamp = pd.to_datetime(ts).to_pydatetime()
            except Exception:
                timestamp = datetime.utcnow()
        elif isinstance(ts, datetime):
            timestamp = ts
        else:
            timestamp = datetime.utcnow()

        active_power = float(reading_data.get("active_power", reading_data.get("Global_active_power", 0.0)))
        reactive_power = float(reading_data.get("reactive_power", reading_data.get("Global_reactive_power", 0.08)))
        voltage = float(reading_data.get("voltage", reading_data.get("Voltage", 230.0)))
        intensity = float(reading_data.get("current", reading_data.get("Global_intensity", active_power * 1000.0 / max(1.0, voltage))))
        sub1 = float(reading_data.get("sub_metering_1", reading_data.get("Sub_metering_1", 0.0)))
        sub2 = float(reading_data.get("sub_metering_2", reading_data.get("Sub_metering_2", 0.0)))
        sub3 = float(reading_data.get("sub_metering_3", reading_data.get("Sub_metering_3", 0.0)))
        device_id = str(reading_data.get("device_id", "HOUSEHOLD_01"))

        # 2. Persist Reading
        db_reading = EnergyReading(
            timestamp=timestamp,
            global_active_power=active_power,
            global_reactive_power=reactive_power,
            voltage=voltage,
            global_intensity=intensity,
            sub_metering_1=sub1,
            sub_metering_2=sub2,
            sub_metering_3=sub3,
            source=source,
            device_id=device_id
        )
        db.add(db_reading)
        db.commit()
        db.refresh(db_reading)

        # 3. Append to feature buffer
        # Features: [Global_active_power, Global_reactive_power, Voltage, Global_intensity, Sub_metering_1, Sub_metering_2, Sub_metering_3]
        features_vector = [active_power, reactive_power, voltage, intensity, sub1, sub2, sub3]
        READINGS_BUFFER.append(features_vector)

        # 4. ML Model Inferences
        forecast_result = None
        anomaly_result = None
        alert_record = None

        buffer_len = len(READINGS_BUFFER)

        # 4.1 LSTM Forecasting
        if is_forecasting_model_ready() and buffer_len >= 24:
            try:
                buf_arr = np.array(list(READINGS_BUFFER), dtype=np.float32)
                forecast_result = predict_next_horizons(buf_arr, start_timestamp=pd.Timestamp(timestamp))

                # Save 24h predictions to db
                if forecast_result and "hourly_forecast" in forecast_result:
                    for item in forecast_result["hourly_forecast"]:
                        pred_record = ForecastPrediction(
                            target_timestamp=pd.to_datetime(item["timestamp"]).to_pydatetime(),
                            horizon_hours=item["step"],
                            predicted_power=item["predicted_kw"]
                        )
                        db.add(pred_record)
                    db.commit()
            except Exception as e:
                logger.error(f"Error during live LSTM forecasting: {e}")

        # 4.2 Autoencoder Anomaly Detection
        if is_anomaly_model_ready() and buffer_len >= 24:
            try:
                buf_arr = np.array(list(READINGS_BUFFER), dtype=np.float32)
                anomaly_result = detect_consumption_anomaly(buf_arr, timestamp_str=timestamp.isoformat())

                if anomaly_result and anomaly_result.get("is_anomaly"):
                    # Record anomaly in DB
                    db_anomaly = DetectedAnomaly(
                        timestamp=timestamp,
                        actual_power=active_power,
                        baseline_power=anomaly_result.get("baseline_kw", active_power),
                        reconstruction_error=anomaly_result.get("error", 0.0),
                        threshold=anomaly_result.get("threshold", 0.0),
                        severity=anomaly_result.get("severity", "WARNING"),
                        anomaly_type=anomaly_result.get("type", "ABNORMAL_PATTERN"),
                        description=anomaly_result.get("message", "Abnormal consumption detected.")
                    )
                    db.add(db_anomaly)
                    db.commit()
                    db.refresh(db_anomaly)

                    # Trigger Alert
                    alert_record = EnergyAlert(
                        timestamp=timestamp,
                        alert_level=db_anomaly.severity,
                        message=db_anomaly.description,
                        anomaly_id=db_anomaly.id,
                        is_acknowledged=False
                    )
                    db.add(alert_record)
                    db.commit()
                    db.refresh(alert_record)
            except Exception as e:
                logger.error(f"Error during live Autoencoder anomaly detection: {e}")

        # 5. Update Current State & Costs
        tariff = get_tariff_rate(db)
        CURRENT_STATE["current_power_kw"] = round(active_power, 3)
        CURRENT_STATE["voltage"] = round(voltage, 1)
        CURRENT_STATE["current_amps"] = round(intensity, 2)
        CURRENT_STATE["last_timestamp"] = timestamp.isoformat()
        CURRENT_STATE["mode"] = "HISTORICAL_REPLAY" if source == "replay" else "LIVE_SMART_METER"
        
        # Accumulate estimated daily kWh (assuming 1-minute delta: kW * (1/60) h)
        energy_increment = active_power * (1.0 / 60.0)
        CURRENT_STATE["today_energy_kwh"] = round(CURRENT_STATE["today_energy_kwh"] + energy_increment, 3)
        CURRENT_STATE["estimated_cost"] = round(CURRENT_STATE["today_energy_kwh"] * tariff, 2)

        if forecast_result and "total_predicted_24h_kwh" in forecast_result:
            CURRENT_STATE["predicted_24h_kwh"] = forecast_result["total_predicted_24h_kwh"]

        if anomaly_result and anomaly_result.get("is_anomaly"):
            CURRENT_STATE["total_anomalies"] += 1
            CURRENT_STATE["energy_status"] = anomaly_result.get("severity", "WARNING")
        else:
            CURRENT_STATE["energy_status"] = "NORMAL"

        # 6. WebSocket Broadcast Payload
        tick_payload = {
            "type": "LIVE_TICK",
            "source": source,
            "mode_label": "HISTORICAL DATA REPLAY" if source == "replay" else "LIVE SMART METER INPUT",
            "reading": {
                "id": db_reading.id,
                "timestamp": timestamp.isoformat(),
                "active_power": active_power,
                "reactive_power": reactive_power,
                "voltage": voltage,
                "current": intensity,
                "sub_metering_1": sub1,
                "sub_metering_2": sub2,
                "sub_metering_3": sub3,
                "source": source,
                "device_id": device_id
            },
            "forecast": forecast_result,
            "anomaly": anomaly_result,
            "alert": {
                "id": alert_record.id,
                "level": alert_record.alert_level,
                "message": alert_record.message
            } if alert_record else None,
            "summary": dict(CURRENT_STATE)
        }

        # Broadcast asynchronously to all connected frontends
        await ws_manager.broadcast(tick_payload)
        return tick_payload

    finally:
        if close_db:
            db.close()
