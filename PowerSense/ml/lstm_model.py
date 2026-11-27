"""
PowerSense LSTM Forecasting Model
Predicts household electricity consumption for horizons:
- Next 1 hour (+1h)
- Next 6 hours (+6h)
- Next 12 hours (+12h)
- Next 24 hours (+24h)
Uses sliding window time-series sequences.
"""

import os
import logging
from pathlib import Path
from typing import Tuple, Dict, Any, List

import numpy as np

logger = logging.getLogger("PowerSense.LSTM")

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
LSTM_MODEL_FILE = MODELS_DIR / "lstm_forecasting.keras"


def create_sliding_windows(
    data: np.ndarray,
    target_col_idx: int = 0,
    seq_length: int = 24,
    horizon: int = 24
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Creates sliding input sequences and multi-step forecast targets.
    X shape: (num_samples, seq_length, num_features)
    y shape: (num_samples, horizon) -> target variable over the next `horizon` time steps
    """
    X, y = [], []
    total_len = len(data)
    
    for i in range(total_len - seq_length - horizon + 1):
        x_window = data[i : i + seq_length, :]
        y_window = data[i + seq_length : i + seq_length + horizon, target_col_idx]
        X.append(x_window)
        y.append(y_window)
        
    return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)


def build_lstm_model(
    seq_length: int = 24,
    num_features: int = 7,
    horizon: int = 24
):
    """
    Builds and compiles TensorFlow/Keras LSTM Forecasting Network.
    Architecture:
    - Input: (seq_length, num_features)
    - LSTM(64, return_sequences=True) + Dropout(0.2)
    - LSTM(32, return_sequences=False) + Dropout(0.2)
    - Dense(32, relu)
    - Dense(horizon, linear)
    """
    import tensorflow as tf
    from tensorflow.keras.models import Sequential
    from tensorflow.keras.layers import Input, LSTM, Dense, Dropout
    from tensorflow.keras.optimizers import Adam

    model = Sequential([
        Input(shape=(seq_length, num_features)),
        LSTM(64, return_sequences=True),
        Dropout(0.2),
        LSTM(32, return_sequences=False),
        Dropout(0.2),
        Dense(32, activation="relu"),
        Dense(horizon, activation="linear")
    ])

    optimizer = Adam(learning_rate=0.001)
    model.compile(optimizer=optimizer, loss="mse", metrics=["mae"])
    return model


def train_lstm_forecasting(
    train_data: np.ndarray,
    val_data: np.ndarray,
    test_data: np.ndarray,
    scaler_dict: Dict[str, Any],
    epochs: int = 15,
    batch_size: int = 64,
    seq_length: int = 24,
    horizon: int = 24,
    target_col_idx: int = 0
) -> Dict[str, Any]:
    """
    Trains LSTM forecasting model, saves to models/lstm_forecasting.keras,
    evaluates on unseen test data, and returns training history and test metrics.
    """
    import tensorflow as tf
    from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
    from ml.evaluation import evaluate_forecast

    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    logger.info("Generating sliding windows for train, validation, and test sets...")
    X_train, y_train = create_sliding_windows(train_data, target_col_idx, seq_length, horizon)
    X_val, y_val = create_sliding_windows(val_data, target_col_idx, seq_length, horizon)
    X_test, y_test = create_sliding_windows(test_data, target_col_idx, seq_length, horizon)

    logger.info(f"Dataset window shapes - Train: {X_train.shape}, Val: {X_val.shape}, Test: {X_test.shape}")

    num_features = train_data.shape[1]
    model = build_lstm_model(seq_length, num_features, horizon)
    model.summary(print_fn=logger.info)

    callbacks = [
        EarlyStopping(monitor="val_loss", patience=4, restore_best_weights=True, verbose=1),
        ModelCheckpoint(filepath=str(LSTM_MODEL_FILE), monitor="val_loss", save_best_only=True, verbose=1)
    ]

    logger.info(f"Starting LSTM training for {epochs} epochs...")
    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=epochs,
        batch_size=batch_size,
        callbacks=callbacks,
        verbose=1
    )

    logger.info("Evaluating LSTM model on unseen chronological test data...")
    y_pred_scaled = model.predict(X_test, batch_size=batch_size)

    # Invert scaling for target variable (Global_active_power) to get true kW metrics
    scaler = scaler_dict["scaler"]
    # Target is column target_col_idx
    # Reconstruct dummy matrix to inverse transform
    def inverse_transform_target(values_2d):
        n_samples, n_steps = values_2d.shape
        flat = values_2d.flatten()
        dummy = np.zeros((len(flat), num_features))
        dummy[:, target_col_idx] = flat
        inv = scaler.inverse_transform(dummy)[:, target_col_idx]
        return inv.reshape(n_samples, n_steps)

    y_test_kw = inverse_transform_target(y_test)
    y_pred_kw = inverse_transform_target(y_pred_scaled)

    # Calculate overall metrics
    overall_metrics = evaluate_forecast(y_test_kw.flatten(), y_pred_kw.flatten())

    # Horizon specific metrics
    # Horizon indices: 1h -> index 0; 6h -> index 5; 12h -> index 11; 24h -> index 23
    horizon_metrics = {
        "1h": evaluate_forecast(y_test_kw[:, 0], y_pred_kw[:, 0]),
        "6h": evaluate_forecast(y_test_kw[:, 5], y_pred_kw[:, 5]),
        "12h": evaluate_forecast(y_test_kw[:, 11], y_pred_kw[:, 11]),
        "24h": evaluate_forecast(y_test_kw[:, 23], y_pred_kw[:, 23])
    }

    logger.info(f"Test Set Overall Metrics: {overall_metrics}")
    logger.info(f"Test Set Horizon Metrics: {horizon_metrics}")

    train_loss = [float(x) for x in history.history["loss"]]
    val_loss = [float(x) for x in history.history["val_loss"]]
    train_mae = [float(x) for x in history.history.get("mae", [])]
    val_mae = [float(x) for x in history.history.get("val_mae", [])]

    # Model is already saved by ModelCheckpoint, but ensure final save
    model.save(str(LSTM_MODEL_FILE))

    return {
        "model_file": str(LSTM_MODEL_FILE),
        "overall_metrics": overall_metrics,
        "horizon_metrics": horizon_metrics,
        "training_history": {
            "loss": train_loss,
            "val_loss": val_loss,
            "mae": train_mae,
            "val_mae": val_mae,
            "epochs_trained": len(train_loss)
        },
        "sample_predictions": {
            "actual": y_test_kw[:48, 0].tolist(),  # First 48 test 1-hour actuals
            "predicted": y_pred_kw[:48, 0].tolist()  # First 48 test 1-hour forecasts
        }
    }
