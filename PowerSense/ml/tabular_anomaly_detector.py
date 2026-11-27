"""
PowerSense Autoencoder Anomaly Detection Engine
Unsupervised Neural Autoencoder trained on 5 operational features:
- Energy_Consumption_kWh
- Household_Size
- Avg_Temperature_C
- Has_AC (encoded: 1.0 Yes, 0.0 No)
- Peak_Hours_Usage_kWh

Features:
- Leak-free household splitting (GroupShuffleSplit on Household_ID)
- StandardScaler fitted on training partition only
- Bottleneck latent representation
- Threshold calibrated on validation reconstruction errors at documented 99.0th percentile
- Full database persistence into anomaly_results, alerts, and model_metrics
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple

import numpy as np
import pandas as pd
import joblib

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import SessionLocal, engine
from backend.models import EnergyReading, AnomalyResult, Alert, ModelMetric, SystemSetting

logger = logging.getLogger("PowerSense.AnomalyDetector")

MODELS_DIR = PROJECT_ROOT / "models"
REPORTS_DIR = PROJECT_ROOT / "reports"
MODELS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

AUTOENCODER_MODEL_FILE = MODELS_DIR / "autoencoder_tabular.keras"
SCALER_FILE = MODELS_DIR / "scaler_tabular.pkl"
THRESHOLD_FILE = MODELS_DIR / "anomaly_threshold_info.json"

FEATURE_COLS = [
    "Energy_Consumption_kWh",
    "Household_Size",
    "Avg_Temperature_C",
    "Has_AC_num",
    "Peak_Hours_Usage_kWh"
]


def build_tabular_autoencoder(input_dim: int = 5):
    """
    Constructs symmetric compression/expansion Autoencoder with bottleneck.
    """
    import tensorflow as tf
    from tensorflow.keras.models import Model
    from tensorflow.keras.layers import Input, Dense, BatchNormalization, Dropout
    from tensorflow.keras.optimizers import Adam

    inputs = Input(shape=(input_dim,), name="input_features")
    # Encoder
    x = Dense(16, activation="relu", name="enc_1")(inputs)
    x = BatchNormalization(name="bn_1")(x)
    x = Dense(8, activation="relu", name="enc_2")(x)
    
    # Latent Bottleneck (4 dimensions)
    latent = Dense(4, activation="relu", name="latent_bottleneck")(x)
    
    # Decoder
    d = Dense(8, activation="relu", name="dec_1")(latent)
    d = BatchNormalization(name="bn_2")(d)
    d = Dense(16, activation="relu", name="dec_2")(d)
    outputs = Dense(input_dim, activation="linear", name="reconstructed_features")(d)

    autoencoder = Model(inputs=inputs, outputs=outputs, name="PowerSense_Tabular_Autoencoder")
    autoencoder.compile(optimizer=Adam(learning_rate=0.005), loss="mse", metrics=["mae"])
    return autoencoder


def train_and_evaluate_anomaly_detector(
    percentile_threshold: float = 99.0,
    force_retrain: bool = False
) -> Dict[str, Any]:
    """
    Executes leak-free training, threshold calibration, inference across all 20,000 records,
    and populates anomaly_results, alerts, and model_metrics.
    """
    session = SessionLocal()
    try:
        # Check if already trained & populated
        existing_anomalies_count = session.query(AnomalyResult).count()
        if existing_anomalies_count == 20000 and not force_retrain and THRESHOLD_FILE.exists():
            print("Anomaly results already computed and stored. Loading existing metrics...")
            with open(THRESHOLD_FILE, "r") as f:
                return json.load(f)

        print("Fetching readings from database for Autoencoder modeling...")
        readings = session.query(EnergyReading).order_by(EnergyReading.id).all()
        if not readings:
            raise ValueError("No records found in energy_readings table. Please run database import first.")

        records = []
        for r in readings:
            records.append({
                "household_id": r.household_id,
                "date": r.date,
                "Energy_Consumption_kWh": r.energy_consumption_kwh,
                "Household_Size": r.household_size,
                "Avg_Temperature_C": r.avg_temperature_c,
                "Has_AC": r.has_ac,
                "Has_AC_num": 1.0 if r.has_ac == "Yes" else 0.0,
                "Peak_Hours_Usage_kWh": r.peak_hours_usage_kwh
            })
        df = pd.DataFrame(records)

        # 1. Leak-Free Split by Household
        from sklearn.model_selection import GroupShuffleSplit
        from sklearn.preprocessing import StandardScaler

        print("Partitioning data by household (80% train, 20% val)...")
        gss = GroupShuffleSplit(n_splits=1, train_size=0.8, random_state=42)
        train_idx, val_idx = next(gss.split(df, groups=df["household_id"]))

        train_df = df.iloc[train_idx]
        val_df = df.iloc[val_idx]

        # Verify zero overlap
        overlap = set(train_df["household_id"]).intersection(set(val_df["household_id"]))
        assert len(overlap) == 0, "Data leakage detected: Household overlap in splits!"

        # 2. Scaler fitted exclusively on train_df
        print("Fitting StandardScaler exclusively on training partition...")
        scaler = StandardScaler()
        X_train = scaler.fit_transform(train_df[FEATURE_COLS])
        X_val = scaler.transform(val_df[FEATURE_COLS])
        X_all = scaler.transform(df[FEATURE_COLS])

        joblib.dump({
            "scaler": scaler,
            "feature_cols": FEATURE_COLS
        }, SCALER_FILE)

        # 3. Train Autoencoder
        print("Training Deep Tabular Autoencoder for 15 epochs...")
        ae = build_tabular_autoencoder(input_dim=len(FEATURE_COLS))
        history = ae.fit(
            X_train, X_train,
            validation_data=(X_val, X_val),
            epochs=15,
            batch_size=64,
            verbose=0
        )
        ae.save(AUTOENCODER_MODEL_FILE)

        # 4. Calibration on Validation Set
        print("Computing validation reconstruction errors and calibrating threshold...")
        val_preds = ae.predict(X_val, verbose=0)
        val_recon_errors = np.mean(np.square(X_val - val_preds), axis=1)
        val_mae = float(np.mean(np.abs(X_val - val_preds)))
        val_rmse = float(np.sqrt(np.mean(np.square(X_val - val_preds))))

        # Calibrated Percentile Threshold (e.g. 99.0th percentile)
        threshold = float(np.percentile(val_recon_errors, percentile_threshold))
        print(f"Calibrated Anomaly Threshold ({percentile_threshold}th percentile): {threshold:.6f}")

        # 5. Full Dataset Scoring
        print("Computing reconstruction errors for all 20,000 records...")
        all_preds = ae.predict(X_all, verbose=0)
        all_recon_errors = np.mean(np.square(X_all - all_preds), axis=1)

        df["reconstruction_error"] = all_recon_errors
        df["anomaly_threshold"] = threshold

        # Severity Classification
        # NORMAL: <= threshold
        # WARNING: threshold < error <= 1.5 * threshold
        # CRITICAL: error > 1.5 * threshold
        warning_cutoff = threshold
        critical_cutoff = 1.5 * threshold

        def classify_severity(err):
            if err <= warning_cutoff:
                return "NORMAL", "NORMAL"
            elif err <= critical_cutoff:
                return "POTENTIAL_ANOMALY", "WARNING"
            else:
                return "POTENTIAL_ANOMALY", "CRITICAL"

        classifications = [classify_severity(e) for e in all_recon_errors]
        df["anomaly_status"] = [c[0] for c in classifications]
        df["severity"] = [c[1] for c in classifications]

        # 6. Database Insertion into anomaly_results
        print("Writing anomaly results to SQLite database...")
        session.query(AnomalyResult).delete()
        session.commit()

        anomaly_records = []
        for row in df.itertuples(index=False):
            anomaly_records.append({
                "household_id": str(row.household_id),
                "date": str(row.date),
                "actual_consumption": float(row.Energy_Consumption_kWh),
                "reconstruction_error": float(row.reconstruction_error),
                "anomaly_threshold": float(row.anomaly_threshold),
                "anomaly_status": str(row.anomaly_status),
                "severity": str(row.severity),
                "model_version": "Autoencoder_Tabular_v1.0",
                "is_acknowledged": False
            })

        # Insert in chunks of 5000
        chunk_size = 5000
        from sqlalchemy import text
        with engine.begin() as conn:
            for i in range(0, len(anomaly_records), chunk_size):
                chunk = anomaly_records[i:i + chunk_size]
                stmt = text("""
                    INSERT INTO anomaly_results 
                    (household_id, date, actual_consumption, reconstruction_error, anomaly_threshold, anomaly_status, severity, model_version, is_acknowledged)
                    VALUES (:household_id, :date, :actual_consumption, :reconstruction_error, :anomaly_threshold, :anomaly_status, :severity, :model_version, :is_acknowledged)
                """)
                conn.execute(stmt, chunk)

        # 7. Generate Alerts (Module 3)
        print("Generating alerts based on anomalies, peak consumption, and thresholds...")
        session.query(Alert).delete()
        session.commit()

        alerts_to_insert = []
        now = datetime.utcnow()

        # Rule 1: Autoencoder Anomalies
        anomalies_df = df[df["anomaly_status"] == "POTENTIAL_ANOMALY"]
        for row in anomalies_df.itertuples(index=False):
            alerts_to_insert.append({
                "household_id": str(row.household_id),
                "alert_type": "UNUSUAL_CONSUMPTION",
                "message": (
                    f"Household {row.household_id} exhibited unusual energy consumption on {row.date} "
                    f"({row.Energy_Consumption_kWh:.2f} kWh). Autoencoder reconstruction error "
                    f"({row.reconstruction_error:.4f}) exceeded the 99th percentile threshold ({threshold:.4f})."
                ),
                "severity": str(row.severity),
                "created_at": now,
                "acknowledgement_status": False
            })

        # Rule 2: High Peak Hours Usage (>= 7.0 kWh or peak ratio >= 0.65)
        high_peak_df = df[(df["Peak_Hours_Usage_kWh"] >= 7.0) | ((df["Peak_Hours_Usage_kWh"] / df["Energy_Consumption_kWh"]) >= 0.65)]
        for row in high_peak_df.itertuples(index=False):
            ratio = (row.Peak_Hours_Usage_kWh / row.Energy_Consumption_kWh) if row.Energy_Consumption_kWh > 0 else 0
            alerts_to_insert.append({
                "household_id": str(row.household_id),
                "alert_type": "HIGH_PEAK_USAGE",
                "message": (
                    f"High peak-hour demand of {row.Peak_Hours_Usage_kWh:.2f} kWh ({ratio * 100:.1f}% of daily usage) "
                    f"recorded on {row.date} for Household {row.household_id}."
                ),
                "severity": "WARNING" if row.Peak_Hours_Usage_kWh < 8.5 else "CRITICAL",
                "created_at": now,
                "acknowledgement_status": False
            })

        # Rule 3: Consumption Limit Exceeded (>= 18.0 kWh)
        limit_df = df[df["Energy_Consumption_kWh"] >= 18.0]
        for row in limit_df.itertuples(index=False):
            alerts_to_insert.append({
                "household_id": str(row.household_id),
                "alert_type": "CONSUMPTION_LIMIT_EXCEEDED",
                "message": (
                    f"Consumption limit exceeded: Household {row.household_id} consumed {row.Energy_Consumption_kWh:.2f} kWh "
                    f"on {row.date}, approaching meter maximum capacity (20.0 kWh)."
                ),
                "severity": "CRITICAL",
                "created_at": now,
                "acknowledgement_status": False
            })

        # Rule 4: Repeated Anomalies across dates (Households with >= 2 anomalies)
        repeat_counts = anomalies_df["household_id"].value_counts()
        repeat_households = repeat_counts[repeat_counts >= 2].index.tolist()
        for hh in repeat_households:
            cnt = int(repeat_counts[hh])
            alerts_to_insert.append({
                "household_id": str(hh),
                "alert_type": "REPEATED_ANOMALY",
                "message": (
                    f"Persistent abnormal behavior: Household {hh} recorded {cnt} potential anomalies "
                    f"across the 8-day monitoring window. Recommended for physical meter inspection."
                ),
                "severity": "CRITICAL",
                "created_at": now,
                "acknowledgement_status": False
            })

        # De-duplicate alerts by (household_id, alert_type, message)
        unique_alerts_dict = {}
        for a in alerts_to_insert:
            k = (a["household_id"], a["alert_type"], a["message"])
            if k not in unique_alerts_dict:
                unique_alerts_dict[k] = a
        clean_alerts = list(unique_alerts_dict.values())

        with engine.begin() as conn:
            for i in range(0, len(clean_alerts), chunk_size):
                chunk = clean_alerts[i:i + chunk_size]
                stmt = text("""
                    INSERT INTO alerts 
                    (household_id, alert_type, message, severity, created_at, acknowledgement_status)
                    VALUES (:household_id, :alert_type, :message, :severity, :created_at, :acknowledgement_status)
                """)
                conn.execute(stmt, chunk)

        # 8. Record Model Metrics into model_metrics table
        print("Recording unsupervised model evaluation metrics...")
        session.query(ModelMetric).filter(ModelMetric.model_name == "Autoencoder_Tabular_Anomaly").delete()
        metric_rec = ModelMetric(
            model_name="Autoencoder_Tabular_Anomaly",
            mae=round(val_mae, 6),
            rmse=round(val_rmse, 6),
            mape=None,        # Supervised metric left null as required
            precision=None,   # Supervised metric left null as required
            recall=None,      # Supervised metric left null as required
            f1_score=None,    # Supervised metric left null as required
            training_date=datetime.utcnow(),
            evaluation_date=datetime.utcnow(),
            evaluation_status="EVALUATED_UNSUPERVISED"
        )
        session.add(metric_rec)
        session.commit()

        # Summary Metrics for UI
        total_eval = len(df)
        pot_anomalies_count = int((df["anomaly_status"] == "POTENTIAL_ANOMALY").sum())
        normal_count = total_eval - pot_anomalies_count
        anomaly_pct = float(round((pot_anomalies_count / total_eval) * 100, 2))
        crit_count = int((df["severity"] == "CRITICAL").sum())
        warn_count = int((df["severity"] == "WARNING").sum())

        # Error distribution histogram bins
        hist_counts, bin_edges = np.histogram(all_recon_errors, bins=25)
        histogram_data = []
        for i in range(len(hist_counts)):
            histogram_data.append({
                "bin_start": round(float(bin_edges[i]), 4),
                "bin_end": round(float(bin_edges[i+1]), 4),
                "label": f"{bin_edges[i]:.3f}-{bin_edges[i+1]:.3f}",
                "count": int(hist_counts[i]),
                "is_above_threshold": bool(bin_edges[i] >= threshold)
            })

        summary_result = {
            "is_model_trained": True,
            "model_version": "Autoencoder_Tabular_v1.0",
            "threshold": round(threshold, 6),
            "threshold_percentile": percentile_threshold,
            "total_records_evaluated": total_eval,
            "normal_pattern_count": normal_count,
            "potential_anomaly_count": pot_anomalies_count,
            "anomaly_percentage": anomaly_pct,
            "critical_count": crit_count,
            "warning_count": warn_count,
            "metrics": {
                "val_mae": round(val_mae, 6),
                "val_rmse": round(val_rmse, 6),
                "supervised_metrics_status": "NULL (Ground-truth labels unavailable for unsupervised operational dataset)"
            },
            "training_history": {
                "loss": [float(x) for x in history.history["loss"]],
                "val_loss": [float(x) for x in history.history["val_loss"]]
            },
            "histogram": histogram_data
        }

        with open(THRESHOLD_FILE, "w") as f:
            json.dump(summary_result, f, indent=2)

        print("Autoencoder training, scoring, alerts, and metrics successfully committed to database.")
        return summary_result

    finally:
        session.close()


if __name__ == "__main__":
    train_and_evaluate_anomaly_detector(force_retrain=True)
