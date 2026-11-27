"""
PowerSense Anomaly Detection Inference Service
Loads trained Autoencoder and validation threshold to detect anomalies
in electricity consumption patterns.
"""

import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import pandas as pd
import joblib

from ml.autoencoder import classify_anomaly_severity

logger = logging.getLogger("PowerSense.DetectAnomalies")

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
AUTOENCODER_MODEL_FILE = MODELS_DIR / "autoencoder_anomaly.keras"
THRESHOLD_FILE = MODELS_DIR / "anomaly_threshold.pkl"
SCALER_FILE = MODELS_DIR / "scaler.pkl"

_autoencoder_model = None
_threshold_info = None
_scaler_dict = None


def is_anomaly_model_ready() -> bool:
    """Checks whether Autoencoder model and threshold file exist."""
    return AUTOENCODER_MODEL_FILE.exists() and THRESHOLD_FILE.exists() and SCALER_FILE.exists()


def get_anomaly_artifacts():
    """Lazy loader for autoencoder and threshold artifacts."""
    global _autoencoder_model, _threshold_info, _scaler_dict
    if _autoencoder_model is None or _threshold_info is None or _scaler_dict is None:
        if not is_anomaly_model_ready():
            raise FileNotFoundError("Autoencoder anomaly model has not been trained yet.")
        
        import tensorflow as tf
        logger.info(f"Loading Autoencoder model from {AUTOENCODER_MODEL_FILE}...")
        _autoencoder_model = tf.keras.models.load_model(str(AUTOENCODER_MODEL_FILE))
        logger.info(f"Loading Threshold from {THRESHOLD_FILE}...")
        _threshold_info = joblib.load(THRESHOLD_FILE)
        logger.info(f"Loading Scaler from {SCALER_FILE}...")
        _scaler_dict = joblib.load(SCALER_FILE)
    return _autoencoder_model, _threshold_info, _scaler_dict


def detect_consumption_anomaly(
    recent_readings: np.ndarray,
    timestamp_str: Optional[str] = None
) -> Dict[str, Any]:
    """
    Evaluates sequence of recent readings (24 time steps).
    Computes reconstruction error via Autoencoder, compares to threshold,
    and returns anomaly classification.
    """
    model, threshold_info, scaler_dict = get_anomaly_artifacts()
    scaler = scaler_dict["scaler"]
    features = scaler_dict["features"]
    num_features = len(features)
    threshold = float(threshold_info["threshold"])

    if len(recent_readings) < 24:
        raise ValueError(f"Need 24 time steps of history for pattern analysis, got {len(recent_readings)}")

    # Take latest 24 steps
    window_raw = recent_readings[-24:, :num_features]
    current_kw = float(window_raw[-1, 0])
    baseline_kw = float(np.mean(window_raw[:-1, 0]))

    # Scale
    window_scaled = scaler.transform(window_raw)
    input_tensor = np.expand_dims(window_scaled, axis=0)  # (1, 24, num_features)

    # Reconstruct
    reconstructed = model.predict(input_tensor, verbose=0)[0]  # (24, num_features)

    # Calculate reconstruction error (MSE across features and time)
    diff = window_scaled - reconstructed
    mse_error = float(np.mean(np.square(diff)))

    # Per-step reconstruction error for visualization
    step_errors = np.mean(np.square(diff), axis=1).tolist()

    # Classification
    result = classify_anomaly_severity(
        error=mse_error,
        threshold=threshold,
        current_kw=current_kw,
        baseline_kw=baseline_kw
    )

    result["timestamp"] = timestamp_str or pd.Timestamp.now().isoformat()
    result["current_kw"] = round(current_kw, 3)
    result["baseline_kw"] = round(baseline_kw, 3)
    result["step_errors"] = [round(float(e), 5) for e in step_errors]
    result["threshold_details"] = threshold_info

    return result
