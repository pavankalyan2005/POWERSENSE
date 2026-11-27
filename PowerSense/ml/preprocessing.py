"""
PowerSense Data Preprocessing Module
Official Dataset: Individual Household Electric Power Consumption (UCI ID: 235)
Preserves original raw data, handles missing values ('?'), time-series interpolation,
generates hourly and daily aggregations, and performs chronological train/val/test splits (70/15/15)
with leak-free scaler fitting.
"""

import os
import sys
import zipfile
import urllib.request
import logging
from pathlib import Path
from typing import Tuple, Dict, Any, Optional

import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler
import joblib

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("PowerSense.Preprocessing")

# Base paths relative to project root
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"

RAW_DATASET_FILE = DATA_RAW_DIR / "household_power_consumption.txt"
CLEANED_DATASET_FILE = DATA_PROCESSED_DIR / "household_energy_cleaned.csv"
HOURLY_DATASET_FILE = DATA_PROCESSED_DIR / "household_energy_hourly.csv"
DAILY_DATASET_FILE = DATA_PROCESSED_DIR / "household_energy_daily.csv"
SCALER_FILE = MODELS_DIR / "scaler.pkl"

NUMERIC_COLUMNS = [
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3"
]

UCI_ZIP_URL = "https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip"


def ensure_directories():
    """Ensure all required directories exist."""
    DATA_RAW_DIR.mkdir(parents=True, exist_ok=True)
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def download_uci_dataset(progress_callback=None) -> bool:
    """
    Downloads the official UCI Individual Household Electric Power Consumption dataset.
    Preserves original dataset in data/raw/household_power_consumption.txt.
    Tries direct archive download first, then ucimlrepo package as fallback.
    """
    ensure_directories()
    if RAW_DATASET_FILE.exists() and RAW_DATASET_FILE.stat().st_size > 10_000_000:
        logger.info(f"Raw dataset already exists at {RAW_DATASET_FILE} ({RAW_DATASET_FILE.stat().st_size / (1024*1024):.2f} MB)")
        return True

    logger.info("Attempting direct download of UCI dataset zip archive...")
    zip_path = DATA_RAW_DIR / "household_power_consumption.zip"

    try:
        def reporthook(block_num, block_size, total_size):
            if total_size > 0 and progress_callback:
                percent = min(100.0, (block_num * block_size / total_size) * 100)
                progress_callback(percent, f"Downloading: {percent:.1f}%")

        urllib.request.urlretrieve(UCI_ZIP_URL, zip_path, reporthook=reporthook if progress_callback else None)
        logger.info(f"Zip archive downloaded successfully ({zip_path.stat().st_size / (1024*1024):.2f} MB). Extracting...")

        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # Look for the .txt file in archive
            txt_files = [f for f in zip_ref.namelist() if f.endswith(".txt")]
            if txt_files:
                target_name = txt_files[0]
                zip_ref.extract(target_name, DATA_RAW_DIR)
                extracted_file = DATA_RAW_DIR / target_name
                if extracted_file != RAW_DATASET_FILE:
                    if RAW_DATASET_FILE.exists():
                        RAW_DATASET_FILE.unlink()
                    extracted_file.rename(RAW_DATASET_FILE)
            else:
                zip_ref.extractall(DATA_RAW_DIR)

        if zip_path.exists():
            zip_path.unlink()  # remove temp zip, keep raw txt

        if RAW_DATASET_FILE.exists() and RAW_DATASET_FILE.stat().st_size > 10_000_000:
            logger.info(f"Extracted original dataset to {RAW_DATASET_FILE} ({RAW_DATASET_FILE.stat().st_size / (1024*1024):.2f} MB)")
            return True

    except Exception as e:
        logger.warning(f"Direct zip download failed: {e}. Trying ucimlrepo fallback...")

    # Fallback to ucimlrepo
    try:
        from ucimlrepo import fetch_ucirepo
        logger.info("Fetching dataset via ucimlrepo package (ID: 235)...")
        dataset = fetch_ucirepo(id=235)
        # Features and targets dataframe
        X = dataset.data.features
        # Save preserved original text format
        X.to_csv(RAW_DATASET_FILE, sep=';', index=False)
        logger.info(f"Dataset retrieved via ucimlrepo and preserved at {RAW_DATASET_FILE}")
        return True
    except Exception as e:
        logger.error(f"ucimlrepo fallback also failed: {e}")

    logger.error("Failed to automatically download dataset. Please place 'household_power_consumption.txt' manually into data/raw/ or upload via dashboard.")
    return False


def load_raw_dataset(limit_rows: Optional[int] = None) -> pd.DataFrame:
    """
    Reads the original semicolon-separated TXT dataset.
    Handles '?' missing values, parses dates and times.
    """
    if not RAW_DATASET_FILE.exists():
        raise FileNotFoundError(f"Raw dataset file not found at {RAW_DATASET_FILE}. Please download or upload first.")

    logger.info(f"Loading raw dataset from {RAW_DATASET_FILE}...")
    # Semicolon separated, '?' as NaN
    df = pd.read_csv(
        RAW_DATASET_FILE,
        sep=';',
        na_values=['?', ' ?', '? ', 'NA', ''],
        low_memory=False,
        nrows=limit_rows
    )
    logger.info(f"Raw data loaded: {len(df):,} rows, {len(df.columns)} columns.")
    return df


def preprocess_data(limit_rows: Optional[int] = None) -> Dict[str, Any]:
    """
    Executes full preprocessing pipeline:
    1. Parse and combine Date (DD/MM/YYYY) and Time (HH:MM:SS) into a timestamp.
    2. Convert numerical columns to float64.
    3. Remove duplicate timestamps.
    4. Handle missing values using time-series linear interpolation.
    5. Sort records chronologically.
    6. Generate hourly and daily aggregated datasets.
    7. Perform 70% train / 15% val / 15% test chronological split.
    8. Fit MinMaxScaler on train set only and save to models/scaler.pkl.
    9. Save processed datasets to data/processed/.
    """
    ensure_directories()
    df = load_raw_dataset(limit_rows=limit_rows)

    logger.info("Step 1 & 2: Parsing timestamps and converting numeric columns...")
    # Combine Date & Time
    # Raw format is like '16/12/2006' and '17:24:00'
    df['Datetime_str'] = df['Date'].astype(str) + ' ' + df['Time'].astype(str)
    df['timestamp'] = pd.to_datetime(df['Datetime_str'], format='%d/%m/%Y %H:%M:%S', errors='coerce')
    df = df.dropna(subset=['timestamp'])

    # Drop original separate strings and helper
    df = df.drop(columns=['Date', 'Time', 'Datetime_str'], errors='ignore')

    # Convert numeric attributes
    for col in NUMERIC_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    logger.info("Step 3 & 4: Removing duplicates and sorting chronologically...")
    df = df.drop_duplicates(subset=['timestamp'])
    df = df.sort_values(by='timestamp').reset_index(drop=True)

    logger.info("Step 5: Handling missing values via time-series interpolation...")
    # Set timestamp as index for time-series interpolation
    df = df.set_index('timestamp')
    # Linear interpolation for continuous physical power/voltage/current measurements
    df[NUMERIC_COLUMNS] = df[NUMERIC_COLUMNS].interpolate(method='time', limit_direction='both')
    # Fill any residual boundaries with forward/backward fill
    df[NUMERIC_COLUMNS] = df[NUMERIC_COLUMNS].bfill().ffill()

    # Calculate Sub_metering_4 (remainder of active power not captured in sub-metering 1, 2, 3)
    # Global_active_power is in kW. Sub_metering is in watt-hour per minute.
    # Total watt-hour in that minute = (Global_active_power * 1000) / 60
    wh_total = (df['Global_active_power'] * 1000.0) / 60.0
    sub_sum = df['Sub_metering_1'] + df['Sub_metering_2'] + df['Sub_metering_3']
    df['Sub_metering_remainder'] = np.maximum(0.0, wh_total - sub_sum)

    logger.info("Step 6: Generating hourly and daily aggregated datasets...")
    # Hourly Resampling:
    # Average power (kW), voltage (V), current (A)
    # Sum submetering active energy watt-hours per hour (Wh)
    hourly_df = pd.DataFrame()
    hourly_df['Global_active_power'] = df['Global_active_power'].resample('1h').mean()
    hourly_df['Global_reactive_power'] = df['Global_reactive_power'].resample('1h').mean()
    hourly_df['Voltage'] = df['Voltage'].resample('1h').mean()
    hourly_df['Global_intensity'] = df['Global_intensity'].resample('1h').mean()
    hourly_df['Sub_metering_1'] = df['Sub_metering_1'].resample('1h').sum()
    hourly_df['Sub_metering_2'] = df['Sub_metering_2'].resample('1h').sum()
    hourly_df['Sub_metering_3'] = df['Sub_metering_3'].resample('1h').sum()
    hourly_df['Sub_metering_remainder'] = df['Sub_metering_remainder'].resample('1h').sum()
    # Active energy consumption for the hour in kWh: average kW * 1h
    hourly_df['Energy_kWh'] = hourly_df['Global_active_power'] * 1.0
    hourly_df = hourly_df.interpolate(method='time', limit_direction='both').bfill().ffill()

    # Daily Resampling:
    daily_df = pd.DataFrame()
    daily_df['Global_active_power_mean'] = df['Global_active_power'].resample('1D').mean()
    daily_df['Global_active_power_max'] = df['Global_active_power'].resample('1D').max()
    daily_df['Global_active_power_min'] = df['Global_active_power'].resample('1D').min()
    daily_df['Voltage_mean'] = df['Voltage'].resample('1D').mean()
    daily_df['Global_intensity_mean'] = df['Global_intensity'].resample('1D').mean()
    daily_df['Sub_metering_1_Wh'] = df['Sub_metering_1'].resample('1D').sum()
    daily_df['Sub_metering_2_Wh'] = df['Sub_metering_2'].resample('1D').sum()
    daily_df['Sub_metering_3_Wh'] = df['Sub_metering_3'].resample('1D').sum()
    daily_df['Sub_metering_remainder_Wh'] = df['Sub_metering_remainder'].resample('1D').sum()
    # Daily total energy in kWh: sum of hourly Energy_kWh or mean kW * 24
    daily_df['Total_Energy_kWh'] = hourly_df['Energy_kWh'].resample('1D').sum()
    daily_df = daily_df.interpolate(method='time', limit_direction='both').bfill().ffill()

    logger.info("Step 7: Saving processed datasets to CSV...")
    # Reset index to have 'timestamp' column
    df_reset = df.reset_index()
    hourly_reset = hourly_df.reset_index()
    daily_reset = daily_df.reset_index()

    # Save hourly and daily
    hourly_reset.to_csv(HOURLY_DATASET_FILE, index=False)
    daily_reset.to_csv(DAILY_DATASET_FILE, index=False)
    logger.info(f"Saved hourly dataset: {len(hourly_reset):,} rows to {HOURLY_DATASET_FILE}")
    logger.info(f"Saved daily dataset: {len(daily_reset):,} rows to {DAILY_DATASET_FILE}")

    # For cleaned minute data, save compressed or sampled for fast query if huge, or full
    # Let's save the cleaned dataset
    # If full dataset has 2M rows, save full or top 100k for fast dashboard, or full cleaned CSV
    logger.info(f"Saving cleaned dataset to {CLEANED_DATASET_FILE}...")
    df_reset.to_csv(CLEANED_DATASET_FILE, index=False)
    logger.info(f"Saved cleaned dataset: {len(df_reset):,} rows to {CLEANED_DATASET_FILE}")

    logger.info("Step 8: Performing chronological split (70% train / 15% val / 15% test)...")
    # Hourly series is the primary resolution for forecasting and anomaly patterns
    n = len(hourly_df)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)

    train_data = hourly_df.iloc[:train_end]
    val_data = hourly_df.iloc[train_end:val_end]
    test_data = hourly_df.iloc[val_end:]

    logger.info(f"Split sizes - Train: {len(train_data):,}, Val: {len(val_data):,}, Test: {len(test_data):,}")

    logger.info("Step 9: Fitting MinMaxScaler on training data ONLY to prevent data leakage...")
    features_to_scale = [
        "Global_active_power",
        "Global_reactive_power",
        "Voltage",
        "Global_intensity",
        "Sub_metering_1",
        "Sub_metering_2",
        "Sub_metering_3"
    ]
    scaler = MinMaxScaler(feature_range=(0, 1))
    scaler.fit(train_data[features_to_scale])

    joblib.dump({
        "scaler": scaler,
        "features": features_to_scale,
        "n_features": len(features_to_scale)
    }, SCALER_FILE)
    logger.info(f"Scaler fitted and saved to {SCALER_FILE}")

    summary = {
        "total_raw_rows": len(df_reset),
        "total_hourly_rows": len(hourly_reset),
        "total_daily_rows": len(daily_reset),
        "start_timestamp": str(df_reset['timestamp'].min()),
        "end_timestamp": str(df_reset['timestamp'].max()),
        "train_rows": len(train_data),
        "val_rows": len(val_data),
        "test_rows": len(test_data),
        "features": features_to_scale,
        "status": "COMPLETED"
    }

    return summary


def get_dataset_splits(feature_cols=None) -> Tuple[np.ndarray, np.ndarray, np.ndarray, MinMaxScaler]:
    """
    Loads preprocessed hourly dataset, applies saved scaler, and returns
    (train_scaled, val_scaled, test_scaled, scaler).
    """
    if not HOURLY_DATASET_FILE.exists():
        raise FileNotFoundError("Hourly processed dataset not found. Run preprocess_data() first.")

    hourly_df = pd.read_csv(HOURLY_DATASET_FILE)
    if 'timestamp' in hourly_df.columns:
        hourly_df['timestamp'] = pd.to_datetime(hourly_df['timestamp'])
        hourly_df = hourly_df.set_index('timestamp')

    scaler_dict = joblib.load(SCALER_FILE)
    scaler = scaler_dict["scaler"]
    features = feature_cols or scaler_dict["features"]

    n = len(hourly_df)
    train_end = int(n * 0.70)
    val_end = int(n * 0.85)

    train_raw = hourly_df[features].iloc[:train_end].values
    val_raw = hourly_df[features].iloc[train_end:val_end].values
    test_raw = hourly_df[features].iloc[val_end:].values

    train_scaled = scaler.transform(train_raw)
    val_scaled = scaler.transform(val_raw)
    test_scaled = scaler.transform(test_raw)

    return train_scaled, val_scaled, test_scaled, scaler


if __name__ == "__main__":
    ensure_directories()
    logger.info("Checking dataset...")
    if not RAW_DATASET_FILE.exists():
        download_uci_dataset()
    if RAW_DATASET_FILE.exists():
        summary = preprocess_data()
        print("\nPreprocessing complete. Summary:")
        for k, v in summary.items():
            print(f"  {k}: {v}")
