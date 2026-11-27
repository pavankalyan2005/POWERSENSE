"""
PowerSense Prediction Service
Loads trained LSTM model and scaler to perform multi-horizon forecasting:
+1 hour, +6 hours, +12 hours, +24 hours.
"""

import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import pandas as pd
import joblib

logger = logging.getLogger("PowerSense.Predict")

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
LSTM_MODEL_FILE = MODELS_DIR / "lstm_forecasting.keras"
SCALER_FILE = MODELS_DIR / "scaler.pkl"

_lstm_model = None
_scaler_dict = None


def is_forecasting_model_ready() -> bool:
    """Checks whether the LSTM forecasting model and scaler are available on disk."""
    return LSTM_MODEL_FILE.exists() and SCALER_FILE.exists()


def get_forecasting_artifacts():
    """Lazy loader for model and scaler."""
    global _lstm_model, _scaler_dict
    if _lstm_model is None or _scaler_dict is None:
        if not is_forecasting_model_ready():
            raise FileNotFoundError("LSTM forecasting model has not been trained yet.")
        
        import tensorflow as tf
        logger.info(f"Loading LSTM model from {LSTM_MODEL_FILE}...")
        _lstm_model = tf.keras.models.load_model(str(LSTM_MODEL_FILE))
        logger.info(f"Loading Scaler from {SCALER_FILE}...")
        _scaler_dict = joblib.load(SCALER_FILE)
    return _lstm_model, _scaler_dict


def predict_next_horizons(
    recent_readings: np.ndarray,
    start_timestamp: Optional[pd.Timestamp] = None
) -> Dict[str, Any]:
    """
    Takes 24 time steps of recent readings with shape (24, num_features).
    Returns multi-horizon predictions: 1h, 6h, 12h, 24h, plus full 24-step forecast array.
    """
    model, scaler_dict = get_forecasting_artifacts()
    scaler = scaler_dict["scaler"]
    features = scaler_dict["features"]
    num_features = len(features)

    if len(recent_readings) < 24:
        raise ValueError(f"Need at least 24 time steps of lookback history, got {len(recent_readings)}")

    # Take the latest 24 steps
    window_raw = recent_readings[-24:, :num_features]
    window_scaled = scaler.transform(window_raw)
    
    # Reshape for LSTM: (1, 24, num_features)
    input_tensor = np.expand_dims(window_scaled, axis=0)

    # Predict
    pred_scaled = model.predict(input_tensor, verbose=0)[0]  # shape (24,)

    # Inverse transform target (Global_active_power is feature 0)
    dummy = np.zeros((24, num_features))
    dummy[:, 0] = pred_scaled
    pred_kw = scaler.inverse_transform(dummy)[:, 0]

    # Clip negative predictions to 0
    pred_kw = np.maximum(0.0, pred_kw)

    # Generate timestamps if start_timestamp is given
    timestamps = []
    if start_timestamp is not None:
        timestamps = [(start_timestamp + pd.Timedelta(hours=i+1)).isoformat() for i in range(24)]
    else:
        timestamps = [f"+{i+1}h" for i in range(24)]

    # Forecast series
    hourly_forecast = []
    for i in range(24):
        hourly_forecast.append({
            "step": i + 1,
            "horizon": f"+{i+1}h",
            "timestamp": timestamps[i],
            "predicted_kw": round(float(pred_kw[i]), 3),
            "predicted_kwh": round(float(pred_kw[i] * 1.0), 3)  # 1 hour at this power
        })

    # Summary horizons
    h1 = float(pred_kw[0])
    h6 = float(pred_kw[5])
    h12 = float(pred_kw[11])
    h24 = float(pred_kw[23])
    total_24h_kwh = float(np.sum(pred_kw))

    return {
        "status": "SUCCESS",
        "current_lookback_steps": 24,
        "horizons": {
            "1h": round(h1, 3),
            "6h": round(h6, 3),
            "12h": round(h12, 3),
            "24h": round(h24, 3)
        },
        "total_predicted_24h_kwh": round(total_24h_kwh, 2),
        "hourly_forecast": hourly_forecast
    }
