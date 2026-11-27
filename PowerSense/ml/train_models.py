"""
PowerSense Model Training Pipeline
Orchestrates training for both:
1. LSTM Multi-horizon Electricity Forecasting Model
2. Autoencoder Consumption Anomaly Detection Model
Outputs:
- models/lstm_forecasting.keras
- models/autoencoder_anomaly.keras
- models/scaler.pkl
- models/anomaly_threshold.pkl
- reports/model_metrics.json
- reports/forecast_results.csv
- reports/anomaly_results.csv
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Dict, Any

import pandas as pd
import numpy as np

# Adjust sys.path to allow running directly
current_dir = Path(__file__).resolve().parent
project_dir = current_dir.parent
if str(project_dir) not in sys.path:
    sys.path.insert(0, str(project_dir))

from ml.preprocessing import (
    ensure_directories,
    download_uci_dataset,
    preprocess_data,
    get_dataset_splits,
    RAW_DATASET_FILE,
    HOURLY_DATASET_FILE,
    SCALER_FILE
)
from ml.lstm_model import train_lstm_forecasting
from ml.autoencoder import train_autoencoder_anomaly

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("PowerSense.TrainPipeline")

REPORTS_DIR = project_dir / "reports"
METRICS_JSON_FILE = REPORTS_DIR / "model_metrics.json"
FORECAST_RESULTS_CSV = REPORTS_DIR / "forecast_results.csv"
ANOMALY_RESULTS_CSV = REPORTS_DIR / "anomaly_results.csv"


def run_full_training(
    epochs: int = 15,
    batch_size: int = 64,
    force_preprocess: bool = False,
    progress_callback=None
) -> Dict[str, Any]:
    """
    Complete end-to-end training pipeline.
    """
    ensure_directories()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if progress_callback:
        progress_callback(5, "Verifying UCI dataset...")

    # Step 1: Ensure dataset is downloaded
    if not RAW_DATASET_FILE.exists():
        logger.info("Dataset not found. Initiating official UCI dataset download...")
        success = download_uci_dataset(progress_callback=lambda p, m: progress_callback(5 + p * 0.15, m) if progress_callback else None)
        if not success:
            raise FileNotFoundError("Could not download UCI dataset. Please place 'household_power_consumption.txt' in data/raw/")

    # Step 2: Ensure preprocessed data exists
    if force_preprocess or not HOURLY_DATASET_FILE.exists() or not SCALER_FILE.exists():
        if progress_callback:
            progress_callback(20, "Preprocessing dataset, interpolating missing values, generating hourly/daily aggregations...")
        logger.info("Running preprocessing pipeline...")
        prep_summary = preprocess_data()
    else:
        logger.info("Processed datasets already exist. Loading splits...")

    if progress_callback:
        progress_callback(30, "Loading chronological 70/15/15 dataset splits...")

    import joblib
    scaler_dict = joblib.load(SCALER_FILE)
    train_scaled, val_scaled, test_scaled, scaler = get_dataset_splits()

    logger.info(f"Splits loaded: Train {train_scaled.shape}, Val {val_scaled.shape}, Test {test_scaled.shape}")

    # Step 3: Train LSTM Forecasting Model
    if progress_callback:
        progress_callback(40, f"Training LSTM Deep Learning Forecasting Model ({epochs} epochs)...")
    logger.info(">>> MODULE 1: Training LSTM Forecasting Model <<<")
    
    lstm_results = train_lstm_forecasting(
        train_data=train_scaled,
        val_data=val_scaled,
        test_data=test_scaled,
        scaler_dict=scaler_dict,
        epochs=epochs,
        batch_size=batch_size
    )

    if progress_callback:
        progress_callback(70, f"Training Autoencoder Anomaly Detection Model ({epochs} epochs)...")
    logger.info(">>> MODULE 2: Training Autoencoder Anomaly Detection Model <<<")

    # Step 4: Train Autoencoder Anomaly Detection Model
    autoencoder_results = train_autoencoder_anomaly(
        train_data=train_scaled,
        val_data=val_scaled,
        test_data=test_scaled,
        epochs=epochs,
        batch_size=batch_size
    )

    if progress_callback:
        progress_callback(90, "Saving evaluation reports and performance metrics...")

    # Step 5: Save reports
    # 5.1 Model metrics JSON
    metrics_summary = {
        "status": "TRAINED",
        "timestamp": pd.Timestamp.now().isoformat(),
        "lstm_forecasting": {
            "overall_metrics": lstm_results["overall_metrics"],
            "horizon_metrics": lstm_results["horizon_metrics"],
            "training_history": lstm_results["training_history"],
            "model_path": "models/lstm_forecasting.keras"
        },
        "autoencoder_anomaly": {
            "threshold_info": autoencoder_results["threshold_info"],
            "test_evaluation": autoencoder_results["test_results"],
            "training_history": autoencoder_results["training_history"],
            "model_path": "models/autoencoder_anomaly.keras"
        }
    }

    with open(METRICS_JSON_FILE, "w") as f:
        json.dump(metrics_summary, f, indent=2)
    logger.info(f"Model metrics saved to {METRICS_JSON_FILE}")

    # 5.2 Forecast results CSV
    forecast_df = pd.DataFrame(lstm_results["sample_predictions"])
    forecast_df.to_csv(FORECAST_RESULTS_CSV, index=False)
    logger.info(f"Forecast test results saved to {FORECAST_RESULTS_CSV}")

    # 5.3 Anomaly test results CSV
    test_res_df = pd.DataFrame([autoencoder_results["test_results"]])
    test_res_df.to_csv(ANOMALY_RESULTS_CSV, index=False)
    logger.info(f"Anomaly test results saved to {ANOMALY_RESULTS_CSV}")

    if progress_callback:
        progress_callback(100, "Model training complete!")

    logger.info("Training pipeline finished successfully.")
    return metrics_summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PowerSense Model Training Pipeline")
    parser.add_argument("--epochs", type=int, default=12, help="Number of epochs to train (default: 12)")
    parser.add_argument("--batch-size", type=int, default=64, help="Batch size (default: 64)")
    parser.add_argument("--force-preprocess", action="store_true", help="Force dataset download and preprocessing")
    args = parser.parse_args()

    results = run_full_training(
        epochs=args.epochs,
        batch_size=args.batch_size,
        force_preprocess=args.force_preprocess
    )
    print("\nTraining Finished. Summary:")
    print(json.dumps(results, indent=2))
