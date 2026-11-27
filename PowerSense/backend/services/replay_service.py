"""
PowerSense Historical Real-Time Replay Service
Replays historical UCI measurements as a live stream at adjustable speeds.
Feeds each tick to MeterService for live LSTM forecasting and Autoencoder anomaly detection.
Clearly identified as 'HISTORICAL DATA REPLAY'.
"""

import os
import asyncio
import logging
from pathlib import Path
from typing import Optional, Dict, Any
import pandas as pd

from backend.services.meter_service import process_incoming_reading
from ml.preprocessing import CLEANED_DATASET_FILE, HOURLY_DATASET_FILE

logger = logging.getLogger("PowerSense.ReplayService")


class HistoricalReplayService:
    def __init__(self):
        self.is_running: bool = False
        self.is_paused: bool = False
        self.speed: float = 1.0  # multiplier: 1.0 = 1 sec per step; 10.0 = 0.1 sec per step
        self.current_index: int = 0
        self.total_rows: int = 0
        self.current_timestamp: Optional[str] = None
        self._task: Optional[asyncio.Task] = None
        self._df: Optional[pd.DataFrame] = None

    def load_dataset(self) -> bool:
        """Loads dataset from cleaned or hourly processed CSV."""
        target_file = None
        if CLEANED_DATASET_FILE.exists():
            target_file = CLEANED_DATASET_FILE
        elif HOURLY_DATASET_FILE.exists():
            target_file = HOURLY_DATASET_FILE
        else:
            logger.warning("No processed dataset found to replay.")
            return False

        logger.info(f"Loading replay dataset from {target_file}...")
        # Load up to 50,000 rows for memory efficiency during replay
        df = pd.read_csv(target_file, nrows=50000)
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.sort_values(by="timestamp").reset_index(drop=True)
        self._df = df
        self.total_rows = len(df)
        logger.info(f"Replay dataset loaded with {self.total_rows:,} records.")
        return True

    def get_status(self) -> Dict[str, Any]:
        return {
            "is_running": self.is_running,
            "is_paused": self.is_paused,
            "speed": self.speed,
            "current_index": self.current_index,
            "current_timestamp": self.current_timestamp,
            "total_records": self.total_rows,
            "total_available_rows": self.total_rows
        }

    async def start(self, speed: float = 1.0, start_index: int = 0) -> Dict[str, Any]:
        """Starts replay stream task."""
        if self._df is None or len(self._df) == 0:
            success = self.load_dataset()
            if not success:
                raise FileNotFoundError("Cannot start replay: No processed dataset found. Download or preprocess first.")

        if self.is_running:
            self.stop()
            await asyncio.sleep(0.1)

        self.speed = max(0.1, min(100.0, speed))
        self.current_index = min(start_index, self.total_rows - 1)
        self.is_running = True
        self.is_paused = False

        self._task = asyncio.create_task(self._replay_loop())
        logger.info(f"Replay started at speed {self.speed}x from index {self.current_index}")
        return self.get_status()

    def pause(self) -> Dict[str, Any]:
        if self.is_running:
            self.is_paused = True
            logger.info("Replay paused.")
        return self.get_status()

    def resume(self) -> Dict[str, Any]:
        if self.is_running:
            self.is_paused = False
            logger.info("Replay resumed.")
        return self.get_status()

    def stop(self) -> Dict[str, Any]:
        self.is_running = False
        self.is_paused = False
        if self._task and not self._task.done():
            self._task.cancel()
        logger.info("Replay stopped.")
        return self.get_status()

    def set_speed(self, speed: float):
        self.speed = max(0.1, min(100.0, speed))
        logger.info(f"Replay speed adjusted to {self.speed}x")

    async def _replay_loop(self):
        """Asynchronous stream pump."""
        try:
            while self.is_running and self.current_index < self.total_rows:
                if self.is_paused:
                    await asyncio.sleep(0.3)
                    continue

                row = self._df.iloc[self.current_index]
                ts_str = str(row.get("timestamp", ""))
                self.current_timestamp = ts_str

                reading_payload = {
                    "timestamp": ts_str,
                    "active_power": float(row.get("Global_active_power", 0.0)),
                    "reactive_power": float(row.get("Global_reactive_power", 0.05)),
                    "voltage": float(row.get("Voltage", 230.0)),
                    "current": float(row.get("Global_intensity", 1.0)),
                    "sub_metering_1": float(row.get("Sub_metering_1", 0.0)),
                    "sub_metering_2": float(row.get("Sub_metering_2", 0.0)),
                    "sub_metering_3": float(row.get("Sub_metering_3", 0.0)),
                    "device_id": "UCI_HISTORICAL_REPLAY"
                }

                # Push reading to processing and WebSocket broadcast
                await process_incoming_reading(reading_payload, source="replay")

                self.current_index += 1

                # Delay inversely proportional to speed (base 1.0s / speed)
                delay = max(0.01, 1.0 / self.speed)
                await asyncio.sleep(delay)

            logger.info("Replay stream completed end of dataset.")
            self.is_running = False

        except asyncio.CancelledError:
            logger.info("Replay task cancelled.")
        except Exception as e:
            logger.error(f"Error in replay loop: {e}", exc_info=True)
            self.is_running = False


replay_service = HistoricalReplayService()
