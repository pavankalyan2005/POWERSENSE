"""
PowerSense Evaluation Metrics Module
Computes MAE, RMSE, MAPE (handling zero actual values safely),
and Autoencoder reconstruction error statistics.
"""

import numpy as np
from typing import Dict, Any


def calculate_mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Mean Absolute Error."""
    return float(np.mean(np.abs(y_true - y_pred)))


def calculate_rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Root Mean Squared Error."""
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def calculate_mape(y_true: np.ndarray, y_pred: np.ndarray, epsilon: float = 0.05) -> float:
    """
    Mean Absolute Percentage Error.
    Properly handles zero or near-zero actual values by applying a minimum denominator threshold (epsilon),
    avoiding division by zero or unrealistic blowups.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    
    # Where y_true is extremely small or zero, use epsilon to normalize percentage calculation
    denominator = np.where(np.abs(y_true) < epsilon, epsilon, np.abs(y_true))
    abs_pct_errors = np.abs((y_true - y_pred) / denominator) * 100.0
    return float(np.mean(abs_pct_errors))


def evaluate_forecast(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """
    Computes all forecast evaluation metrics: MAE, RMSE, MAPE.
    """
    mae = calculate_mae(y_true, y_pred)
    rmse = calculate_rmse(y_true, y_pred)
    mape = calculate_mape(y_true, y_pred)
    
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "mape": round(mape, 2)
    }


def calculate_reconstruction_errors(x_original: np.ndarray, x_reconstructed: np.ndarray) -> np.ndarray:
    """
    Computes Mean Squared Error (MSE) across features for each sample.
    """
    # Mean over features axis
    mse_per_sample = np.mean(np.power(x_original - x_reconstructed, 2), axis=-1)
    if mse_per_sample.ndim > 1:
        # If input was 3D (samples, window, features), average over window
        mse_per_sample = np.mean(mse_per_sample, axis=-1)
    return mse_per_sample


def evaluate_autoencoder_threshold(recon_errors_val: np.ndarray, percentile: float = 98.0) -> Dict[str, float]:
    """
    Computes statistical threshold based on validation reconstruction error.
    Combines mean + 3*std and percentile to ensure robust separation of normal patterns from outliers.
    """
    mean_err = float(np.mean(recon_errors_val))
    std_err = float(np.std(recon_errors_val))
    pct_err = float(np.percentile(recon_errors_val, percentile))
    
    # Threshold chosen as max(percentile, mean + 3*std)
    statistical_threshold = mean_err + 3.0 * std_err
    chosen_threshold = float(max(statistical_threshold, pct_err))
    
    return {
        "mean_reconstruction_error": round(mean_err, 6),
        "std_reconstruction_error": round(std_err, 6),
        "percentile_threshold": round(pct_err, 6),
        "threshold": round(chosen_threshold, 6),
        "max_normal_error": round(float(np.max(recon_errors_val)), 6)
    }
