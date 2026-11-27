"""
PowerSense Autoencoder Anomaly Detection Model
Trains on normal consumption sequences from training set,
reconstructs patterns, calculates reconstruction error (MSE),
establishes anomaly threshold using validation reconstruction errors,
and detects abnormal consumption patterns without fabricated ground-truth labels.
"""

import os
import logging
from pathlib import Path
from typing import Tuple, Dict, Any, List

import numpy as np
import joblib

logger = logging.getLogger("PowerSense.Autoencoder")

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
AUTOENCODER_MODEL_FILE = MODELS_DIR / "autoencoder_anomaly.keras"
THRESHOLD_FILE = MODELS_DIR / "anomaly_threshold.pkl"


def create_autoencoder_windows(data: np.ndarray, seq_length: int = 24) -> np.ndarray:
    """
    Creates overlapping windows of consumption patterns for autoencoder training/inference.
    Output shape: (num_samples, seq_length, num_features)
    """
    windows = []
    total_len = len(data)
    for i in range(total_len - seq_length + 1):
        windows.append(data[i : i + seq_length, :])
    return np.array(windows, dtype=np.float32)


def build_autoencoder(seq_length: int = 24, num_features: int = 7):
    """
    Builds Convolutional / Dense Deep Autoencoder for sequence reconstruction.
    Latent bottleneck compresses the temporal representation.
    """
    import tensorflow as tf
    from tensorflow.keras.models import Model
    from tensorflow.keras.layers import (
        Input, Conv1D, MaxPooling1D, UpSampling1D, Dense,
        Flatten, Reshape, Dropout, BatchNormalization
    )
    from tensorflow.keras.optimizers import Adam

    # Sequence length 24 divisible by 4 (2 pooling steps of 2)
    inputs = Input(shape=(seq_length, num_features))

    # Encoder
    x = Conv1D(32, kernel_size=3, padding="same", activation="relu")(inputs)
    x = BatchNormalization()(x)
    x = MaxPooling1D(pool_size=2)(x)  # shape: (12, 32)
    x = Conv1D(16, kernel_size=3, padding="same", activation="relu")(x)
    x = BatchNormalization()(x)
    x = MaxPooling1D(pool_size=2)(x)  # shape: (6, 16)

    # Bottleneck
    bottleneck_units = 16
    flat = Flatten()(x)
    latent = Dense(bottleneck_units, activation="relu", name="latent_space")(flat)

    # Decoder
    d = Dense(6 * 16, activation="relu")(latent)
    d = Reshape((6, 16))(d)
    d = UpSampling1D(size=2)(d)  # shape: (12, 16)
    d = Conv1D(16, kernel_size=3, padding="same", activation="relu")(d)
    d = BatchNormalization()(d)
    d = UpSampling1D(size=2)(d)  # shape: (24, 16)
    d = Conv1D(32, kernel_size=3, padding="same", activation="relu")(d)
    d = BatchNormalization()(d)

    outputs = Conv1D(num_features, kernel_size=3, padding="same", activation="linear")(d)

    autoencoder = Model(inputs=inputs, outputs=outputs, name="PowerSense_Autoencoder")
    optimizer = Adam(learning_rate=0.001)
    autoencoder.compile(optimizer=optimizer, loss="mse", metrics=["mae"])
    return autoencoder


def train_autoencoder_anomaly(
    train_data: np.ndarray,
    val_data: np.ndarray,
    test_data: np.ndarray,
    epochs: int = 15,
    batch_size: int = 64,
    seq_length: int = 24
) -> Dict[str, Any]:
    """
    Trains Autoencoder on normal historical sequences from train_data.
    Computes validation reconstruction error distribution to determine anomaly threshold.
    Saves model and threshold artifact.
    """
    import tensorflow as tf
    from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
    from ml.evaluation import evaluate_autoencoder_threshold, calculate_reconstruction_errors

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    X_train = create_autoencoder_windows(train_data, seq_length)
    X_val = create_autoencoder_windows(val_data, seq_length)
    X_test = create_autoencoder_windows(test_data, seq_length)

    logger.info(f"Autoencoder windows - Train: {X_train.shape}, Val: {X_val.shape}, Test: {X_test.shape}")

    num_features = train_data.shape[1]
    model = build_autoencoder(seq_length, num_features)
    model.summary(print_fn=logger.info)

    callbacks = [
        EarlyStopping(monitor="val_loss", patience=4, restore_best_weights=True, verbose=1),
        ModelCheckpoint(filepath=str(AUTOENCODER_MODEL_FILE), monitor="val_loss", save_best_only=True, verbose=1)
    ]

    logger.info(f"Starting Autoencoder training for {epochs} epochs...")
    history = model.fit(
        X_train, X_train,
        validation_data=(X_val, X_val),
        epochs=epochs,
        batch_size=batch_size,
        callbacks=callbacks,
        verbose=1
    )

    logger.info("Computing reconstruction errors on validation set to establish anomaly threshold...")
    val_recon = model.predict(X_val, batch_size=batch_size)
    val_errors = calculate_reconstruction_errors(X_val, val_recon)

    threshold_info = evaluate_autoencoder_threshold(val_errors, percentile=98.5)
    chosen_threshold = threshold_info["threshold"]
    logger.info(f"Established anomaly threshold: {chosen_threshold} ({threshold_info})")

    # Save threshold
    joblib.dump(threshold_info, THRESHOLD_FILE)
    logger.info(f"Saved threshold metadata to {THRESHOLD_FILE}")

    # Evaluate on test set
    logger.info("Evaluating reconstruction on test set...")
    test_recon = model.predict(X_test, batch_size=batch_size)
    test_errors = calculate_reconstruction_errors(X_test, test_recon)

    anomalies_detected = int(np.sum(test_errors > chosen_threshold))
    pct_anomalies = (anomalies_detected / len(test_errors)) * 100.0

    logger.info(f"Test Set Evaluation: {anomalies_detected:,} of {len(test_errors):,} windows flagged ({pct_anomalies:.2f}%)")

    train_loss = [float(x) for x in history.history["loss"]]
    val_loss = [float(x) for x in history.history["val_loss"]]

    # Save final model
    model.save(str(AUTOENCODER_MODEL_FILE))

    return {
        "model_file": str(AUTOENCODER_MODEL_FILE),
        "threshold_file": str(THRESHOLD_FILE),
        "threshold_info": threshold_info,
        "test_results": {
            "total_test_samples": len(test_errors),
            "anomalies_detected": anomalies_detected,
            "anomaly_rate_percent": round(pct_anomalies, 2),
            "mean_test_error": round(float(np.mean(test_errors)), 6),
            "max_test_error": round(float(np.max(test_errors)), 6)
        },
        "training_history": {
            "loss": train_loss,
            "val_loss": val_loss,
            "epochs_trained": len(train_loss)
        }
    }


def classify_anomaly_severity(
    error: float,
    threshold: float,
    current_kw: float,
    baseline_kw: float
) -> Dict[str, Any]:
    """
    Classifies anomaly severity and identifies anomaly category:
    - NORMAL: error <= threshold
    - WARNING: threshold < error <= 1.5 * threshold
    - CRITICAL: error > 1.5 * threshold
    Categorizes the physical pattern:
    - Unusually high electricity consumption
    - Sudden consumption increase
    - Unexpected consumption drop
    - Abnormal power usage pattern
    """
    if error <= threshold:
        return {
            "severity": "NORMAL",
            "is_anomaly": False,
            "error": round(float(error), 6),
            "threshold": round(float(threshold), 6),
            "type": "NORMAL",
            "message": "Electricity consumption is within normal operating baseline."
        }

    # Determine severity
    ratio = error / max(1e-6, threshold)
    severity = "CRITICAL" if ratio >= 1.5 else "WARNING"

    # Determine anomaly nature
    delta_kw = current_kw - baseline_kw
    if current_kw > 4.5 or (baseline_kw > 0 and current_kw > 2.5 * baseline_kw):
        anomaly_type = "HIGH_CONSUMPTION"
        msg = f"Unusually high electricity consumption detected ({current_kw:.2f} kW)."
    elif delta_kw > 2.0:
        anomaly_type = "SUDDEN_SPIKE"
        msg = f"Sudden consumption increase detected (Spike of +{delta_kw:.2f} kW)."
    elif current_kw < 0.1 and baseline_kw > 1.5:
        anomaly_type = "UNEXPECTED_DROP"
        msg = f"Unexpected consumption drop detected during typical peak hours ({current_kw:.2f} kW)."
    else:
        anomaly_type = "ABNORMAL_PATTERN"
        msg = f"Abnormal power usage pattern identified (Reconstruction error {error:.4f} > threshold {threshold:.4f})."

    return {
        "severity": severity,
        "is_anomaly": True,
        "error": round(float(error), 6),
        "threshold": round(float(threshold), 6),
        "ratio": round(float(ratio), 2),
        "type": anomaly_type,
        "message": msg
    }
