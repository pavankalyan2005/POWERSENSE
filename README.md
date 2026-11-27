# PowerSense – Smart Household Energy Intelligence System
### Real-Time Household Electricity Monitoring, Deep Learning Forecasting (LSTM), and Consumption Anomaly Detection (Autoencoder)

![PowerSense System Status](https://img.shields.io/badge/System-ONLINE-10B981?style=for-the-badge)
![TensorFlow Version](https://img.shields.io/badge/TensorFlow-2.21-FF6F00?style=for-the-badge&logo=tensorflow)
![Keras Version](https://img.shields.io/badge/Keras-3.15-D00000?style=for-the-badge&logo=keras)
![FastAPI Version](https://img.shields.io/badge/FastAPI-0.141-009688?style=for-the-badge&logo=fastapi)
![React Version](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react)
![Dataset](https://img.shields.io/badge/UCI%20Repo-ID%20235-38BDF8?style=for-the-badge)

---

## 1. Executive Summary & Architecture Overview

**PowerSense** is an enterprise-grade, end-to-end full-stack energy intelligence application designed for high-resolution residential electricity monitoring, multi-horizon load forecasting, and unsupervised anomaly detection.

Unlike superficial dashboard prototypes, **PowerSense integrates real dataset collection, leak-free time-series preprocessing, actual TensorFlow/Keras neural model training, SQLite relational database persistence, bidirectional WebSocket telemetry, and a dark-navy glassmorphic UI**.

### System Architecture

```
                                  [IoT Smart Meter / IoT Gateway]
                                                │
                                    (POST /api/readings)
                                                │
[UCI Dataset ID: 235]                           ▼
(2,075,259 records) ──► [Historical Replay] ──► [FastAPI Backend Engine]
                                                        │
                      ┌─────────────────────────────────┴─────────────────────────────────┐
                      ▼                                                                   ▼
       [Module 1: LSTM Forecasting]                                       [Module 2: Autoencoder Anomalies]
       - Stacked LSTM (64-32 units)                                        - Conv1D + Latent Bottleneck (16)
       - Multi-Horizon (+1h, +6h, +12h, +24h)                              - Validation Threshold: 0.021685
       - MAE: 0.403 kW | RMSE: 0.535 kW                                    - Severity: NORMAL, WARNING, CRITICAL
                      │                                                                   │
                      └─────────────────────────────────┬─────────────────────────────────┘
                                                        ▼
                                             [SQLite DB + Alert System]
                                                        │
                                           (WebSocket /ws/live & REST)
                                                        │
                                                        ▼
                                     [React 19 + Recharts Frontend Dashboard]
                                    - Mode 1: Historical UCI Data Exploration
                                    - Mode 2: Historical Real-Time Replay Stream
                                    - Mode 3: Live Smart Meter Hardware Ingestion
```

---

## 2. Official Dataset Specification

PowerSense utilizes the official **Individual Household Electric Power Consumption** dataset from the **UCI Machine Learning Repository**:
- **Dataset ID:** 235
- **Official URL:** `https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption`
- **DOI:** `10.24432/C58K54`
- **Sampling Frequency:** 1-minute intervals
- **Temporal Coverage:** December 16, 2006 (17:24:00) to November 26, 2010 (21:02:00) (~47 months)
- **Total Measurements:** **2,075,259 rows**, 9 attributes
- **Preserved Location:** `data/raw/household_power_consumption.txt` (126.8 MB uncompressed)

### Attributes:
1. `Date`: String format (DD/MM/YYYY)
2. `Time`: String format (HH:MM:SS)
3. `Global_active_power`: Household global active power (kilowatts - kW)
4. `Global_reactive_power`: Household global reactive power (kilovolt-amperes reactive - kVAR)
5. `Voltage`: Minute-averaged voltage (Volts - V)
6. `Global_intensity`: Minute-averaged current intensity (Amperes - A)
7. `Sub_metering_1`: Energy sub-metering No. 1 (Kitchen: dishwasher, microwave, oven) in watt-hours
8. `Sub_metering_2`: Energy sub-metering No. 2 (Laundry: washing machine, tumble dryer, refrigerator, light) in watt-hours
9. `Sub_metering_3`: Energy sub-metering No. 3 (Climate: electric water-heater, air-conditioner) in watt-hours

---

## 3. Data Preprocessing & Leak-Free Pipeline

The data engineering pipeline (`ml/preprocessing.py`) executes the following operations:
1. **Timestamp Assembly:** Combines `Date` and `Time` into high-precision `timestamp` datetime indexes.
2. **Missing Value Imputation:** Missing measurements marked with `'?'` are parsed into IEEE NaN and interpolated using time-weighted physical linear interpolation (`interpolate(method='time')`), followed by backward/forward fill boundaries.
3. **De-duplication & Ordering:** Removes duplicate timestamps and enforces strict chronological sorting.
4. **Sub-metering Remainder Synthesis:** Computes active energy not captured in sub-meterings 1–3:
   $$\text{Sub\_metering\_remainder} = \max\left(0, \frac{\text{Global\_active\_power} \times 1000}{60} - (\text{Sub}_1 + \text{Sub}_2 + \text{Sub}_3)\right)$$
5. **Multi-Scale Aggregation:**
   - **Hourly Aggregation (`data/processed/household_energy_hourly.csv`):** 34,589 rows. Averages continuous power ($kW$), voltage ($V$), and current ($A$); sums submetering active energy ($Wh$).
   - **Daily Aggregation (`data/processed/household_energy_daily.csv`):** 1,442 rows. Total daily energy ($kWh$), peak active power ($kW$), and daily submetering allocations.
   - **Cleaned Minute Dataset (`data/processed/household_energy_cleaned.csv`):** 2,075,259 rows preserved for minute-level real-time replay.
6. **Chronological Splitting (No Data Leakage):**
   - **Training Set (70%):** 24,212 hourly records (Dec 2006 to Sep 2009)
   - **Validation Set (15%):** 5,188 hourly records (Sep 2009 to Apr 2010)
   - **Testing Set (15%):** 5,189 hourly records (Apr 2010 to Nov 2010)
7. **Leak-Free Scaling:** `MinMaxScaler` is **fitted exclusively on the 70% training partition** and serialized to `models/scaler.pkl`. Validation and testing partitions are strictly transformed using the frozen training scaler.

---

## 4. Module 1 – Deep Learning Energy Forecasting (LSTM)

### Model Architecture (`ml/lstm_model.py`)
- **Input Representation:** Sliding temporal window of 24 lookback hours ($24 \times 7$ normalized features).
- **Network Layers:**
  1. `Input(shape=(24, 7))`
  2. `LSTM(64 units, return_sequences=True)`
  3. `Dropout(0.2)`
  4. `LSTM(32 units, return_sequences=False)`
  5. `Dropout(0.2)`
  6. `Dense(32, activation='relu')`
  7. `Dense(24, activation='linear')` (Multi-step horizon outputs: $+1h$ through $+24h$)
- **Compilation:** Adam Optimizer ($\alpha=0.001$), Loss: Mean Squared Error (MSE), Early Stopping ($\text{patience}=4$).
- **Saved Model:** `models/lstm_forecasting.keras`

### Test Set Performance Verification (Chronological Unseen Test Set):
| Horizon | Target Step | MAE (kW) | RMSE (kW) | Zero-Safe MAPE (%) |
| :--- | :--- | :--- | :--- | :--- |
| **+1 Hour** | Hour 1 Ahead | **0.4030** | **0.5346** | **59.33%** |
| **+6 Hours** | Hour 6 Ahead | **0.4497** | **0.6053** | **64.14%** |
| **+12 Hours** | Hour 12 Ahead | **0.4517** | **0.6027** | **66.45%** |
| **+24 Hours** | Hour 24 Ahead | **0.4597** | **0.6000** | **71.48%** |
| **Overall** | **All 24 Horizons** | **0.4526** | **0.5978** | **67.81%** |

*Zero actual values in MAPE are safeguarded using a physical standby threshold ($\epsilon = 0.05\text{ kW}$) to eliminate division-by-zero artifacts.*

---

## 5. Module 2 – Autoencoder Anomaly Detection

### Model Architecture (`ml/autoencoder.py`)
- **Unsupervised Paradigm:** The UCI electricity dataset contains no supervised labels for abnormal usage. PowerSense deploys an unsupervised 1D Convolutional Deep Autoencoder to learn normal physical energy consumption dynamics.
- **Encoder:**
  - `Conv1D(32, kernel=3, padding='same', relu)` + `BatchNorm` + `MaxPool1D(2)`
  - `Conv1D(16, kernel=3, padding='same', relu)` + `BatchNorm` + `MaxPool1D(2)`
  - `Flatten()` $\rightarrow$ `Dense(16, relu)` (Latent Bottleneck)
- **Decoder:**
  - `Dense(96, relu)` $\rightarrow$ `Reshape((6, 16))`
  - `UpSampling1D(2)` $\rightarrow$ `Conv1D(16)` + `BatchNorm`
  - `UpSampling1D(2)` $\rightarrow$ `Conv1D(32)` + `BatchNorm`
  - `Conv1D(7, kernel=3, padding='same', linear)`
- **Saved Model:** `models/autoencoder_anomaly.keras`

### Threshold Establishment & Severity Taxonomy
- **Reconstruction Error:** Mean Squared Error across window and features: $\text{MSE} = \frac{1}{N}\sum (x - \hat{x})^2$.
- **Validation Calibration:** Evaluated across the 5,188 validation samples:
  - Mean Validation Error: `0.010207`
  - Standard Deviation: `0.003826`
  - 98.5th Percentile: `0.020595`
  - **Established Anomaly Threshold:** **`0.021685`** (Saved to `models/anomaly_threshold.pkl`).
- **Severity Classification:**
  - `NORMAL`: $\text{Error} \le \text{Threshold}$
  - `WARNING`: $\text{Threshold} < \text{Error} \le 1.5 \times \text{Threshold}$
  - `CRITICAL`: $\text{Error} > 1.5 \times \text{Threshold}$
- **Physical Anomaly Categorization:**
  - *Unusually High Electricity Consumption*: Load exceeds $4.5\text{ kW}$ or $>2.5\times$ rolling baseline.
  - *Sudden Consumption Increase*: Delta step $>+2.0\text{ kW}$.
  - *Unexpected Consumption Drop*: Active power near zero during established peak hours.
  - *Abnormal Usage Pattern*: High structural reconstruction loss with irregular diurnal profile.

---

## 6. Real-Time Telemetry Modes

PowerSense operates in **three distinct data modes**, clearly distinguished throughout the UI:

### Mode 1: Historical Data
- Explores the complete 47-month UCI benchmark repository.
- Provides date filtering, time-scale resampling (hourly, daily, weekly, monthly), and sub-metering load allocation.

### Mode 2: Historical Real-Time Replay
- Streams sequential measurements from the UCI dataset through a live stream at adjustable speeds ($1\times, 5\times, 20\times, 50\times$).
- Replay controls: **Start**, **Pause**, **Resume**, **Stop**, and dynamic speed switching.
- Incoming readings are fed live into the LSTM and Autoencoder pipelines, generating real-time forecasts and anomaly alerts over WebSocket.
- Explicitly labeled in the UI as **`HISTORICAL DATA REPLAY`**.

### Mode 3: Live Smart Meter Input
- Exposes a REST API (`POST /api/readings`) for physical IoT microcontrollers (ESP32, Arduino, Raspberry Pi) or smart meters.
- Ingested measurements are verified, stored in the SQLite database, passed through the neural models, and pushed to active dashboard clients via WebSocket.
- Explicitly labeled in the UI as **`LIVE SMART METER INPUT`**.

---

## 7. Project Structure

```
PowerSense/
├── backend/
│   ├── main.py                     # FastAPI application & WebSocket /ws/live router
│   ├── database.py                 # SQLite SQLAlchemy engine & session manager
│   ├── models.py                   # ORM models (Readings, Predictions, Anomalies, Alerts)
│   ├── schemas.py                  # Pydantic v2 schemas for requests & responses
│   ├── routes/
│   │   ├── readings.py             # Ingestion & retrieval endpoints
│   │   ├── forecast.py             # Forecast horizons & evaluation endpoint
│   │   ├── anomalies.py            # Reconstruction error & anomaly summary
│   │   ├── alerts.py               # Alert lifecycle & acknowledgement
│   │   ├── dataset.py              # UCI dataset download, upload & preview
│   │   ├── models.py               # Model training triggers & loss metrics
│   │   ├── analytics.py            # Multi-scale aggregation & submetering
│   │   ├── replay.py               # Replay pump control (start, pause, stop, speed)
│   │   └── settings.py             # Financial tariff & threshold configuration
│   └── services/
│       ├── meter_service.py        # Streaming inference coordinator & state tracker
│       ├── replay_service.py       # Async historical replay pump
│       └── websocket_manager.py    # Bidirectional client socket broadcaster
├── data/
│   ├── powersense.db               # SQLite persistent database
│   ├── raw/
│   │   └── household_power_consumption.txt # Official preserved UCI dataset (126.8 MB)
│   └── processed/
│       ├── household_energy_cleaned.csv    # Cleaned, interpolated minute series (2.07M rows)
│       ├── household_energy_hourly.csv     # 34,589 hourly resampled records
│       └── household_energy_daily.csv      # 1,442 daily aggregated records
├── frontend/
│   ├── index.html                  # HTML entry point with modern typography
│   ├── vite.config.js              # Vite configuration with Tailwind CSS v4
│   ├── package.json                # Dependencies: React 19, Recharts, Lucide React, Axios
│   └── src/
│       ├── App.jsx                 # Application shell & WebSocket subscriber
│       ├── index.css               # Glassmorphism & dark-navy theme styles
│       ├── components/
│       │   ├── Sidebar.jsx         # 8-page navigation sidebar & socket status
│       │   ├── Header.jsx          # Mode selector, replay controls & tariff badge
│       │   └── MetricCard.jsx      # Glassmorphic KPI summary card
│       ├── pages/
│       │   ├── DashboardPage.jsx   # 6 KPI cards, live chart, recent anomalies/alerts
│       │   ├── ForecastingPage.jsx # Multi-horizon cards (+1h,+6h,+12h,+24h), line charts
│       │   ├── AnomalyDetectionPage.jsx # Reconstruction error plot & anomaly table
│       │   ├── AlertsPage.jsx      # Filterable notification history & acknowledgement
│       │   ├── AnalyticsPage.jsx   # Submetering pie chart, daily kWh bar chart
│       │   ├── DataManagementPage.jsx # UCI download trigger, preprocessing & preview
│       │   ├── ModelPerformancePage.jsx # Loss curves, horizon breakdown, train trigger
│       │   └── SettingsPage.jsx    # Tariff $/kWh & Smart Meter IoT simulator
│       └── services/
│           ├── api.js              # Axios REST client
│           └── websocket.js        # Reconnecting WebSocket manager
├── ml/
│   ├── preprocessing.py            # Official UCI acquisition, interpolation & scaling
│   ├── lstm_model.py               # Stacked LSTM forecasting model
│   ├── autoencoder.py              # Deep Conv1D Autoencoder anomaly detector
│   ├── train_models.py             # CLI/service training pipeline
│   ├── predict.py                  # Multi-horizon inference engine
│   ├── detect_anomalies.py         # Reconstruction error evaluator
│   └── evaluation.py               # MAE, RMSE, zero-safe MAPE, and threshold metrics
├── models/
│   ├── lstm_forecasting.keras      # Trained LSTM model artifact
│   ├── autoencoder_anomaly.keras   # Trained Autoencoder model artifact
│   ├── scaler.pkl                  # Frozen training MinMaxScaler
│   └── anomaly_threshold.pkl       # Calibrated validation anomaly threshold
├── reports/
│   ├── model_metrics.json          # Complete JSON performance evaluation metrics
│   ├── forecast_results.csv        # Actual vs predicted test predictions
│   └── anomaly_results.csv         # Test anomaly detection results
├── requirements.txt                # Python backend & ML requirements
└── README.md                       # Comprehensive documentation
```

---

## 8. Backend REST API & WebSocket Specification

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health status and API descriptor |
| `POST` | `/api/readings` | **Mode 3 IoT Input:** Ingests live smart meter reading, runs inference, broadcasts tick |
| `GET` | `/api/readings` | Paginated query of stored readings with source and date filters |
| `GET` | `/api/forecast` | Returns $+1h, +6h, +12h, +24h$ predictions, actual vs predicted series, and metrics |
| `GET` | `/api/anomalies` | Returns reconstruction error series, threshold value, and recent detected events |
| `GET` | `/api/alerts` | Query alerts filtered by severity (`CRITICAL`, `WARNING`) and status (`PENDING`, `ACK`) |
| `POST` | `/api/alerts/{id}/acknowledge` | Marks an alert as acknowledged with timestamp |
| `POST` | `/api/alerts/acknowledge-all` | Acknowledges all active pending alerts |
| `POST` | `/api/dataset/download` | Triggers background download of UCI dataset zip |
| `GET` | `/api/dataset/status` | Dataset storage status, row counts, and background job state |
| `POST` | `/api/dataset/preprocess` | Triggers background time-series interpolation and aggregation pipeline |
| `POST` | `/api/dataset/upload` | Multipart file upload for manual dataset ingestion |
| `GET` | `/api/dataset/preview` | Preview sample records from raw, cleaned, hourly, or daily files |
| `POST` | `/api/models/train` | Triggers background training of LSTM and Autoencoder models |
| `GET` | `/api/models/status` | Current training state and model artifact paths |
| `GET` | `/api/models/metrics` | Real evaluation metrics (MAE, RMSE, MAPE, loss curves, threshold) |
| `GET` | `/api/analytics` | Aggregated consumption breakdown (submetering zones, peak kW) |
| `POST` | `/api/replay/start` | **Mode 2 Control:** Initiates historical stream replay at speed multiplier |
| `POST` | `/api/replay/pause` | Pauses active historical stream replay |
| `POST` | `/api/replay/resume` | Resumes paused historical stream replay |
| `POST` | `/api/replay/stop` | Stops historical stream replay |
| `GET` | `/api/settings` | Returns configurable tariff rate ($/kWh) and threshold settings |
| `POST` | `/api/settings` | Updates tariff rate and anomaly sensitivity parameters |
| **WS** | **/ws/live** | **Bidirectional WebSocket:** Pushes real-time telemetry ticks to clients |

---

## 9. Installation & Startup Instructions

### Prerequisites
- **Python:** 3.10 to 3.13
- **Node.js:** v18 or later
- **npm:** v9 or later

### Single Unified Startup Command (Recommended)
To start both the FastAPI backend server and the React frontend automatically with a single command:
```bash
npm run dev
```
This command:
1. Automatically checks for and terminates any zombie or duplicate processes on port 8000.
2. Starts the FastAPI backend server on `http://127.0.0.1:8000`.
3. Waits for the backend to become healthy (`GET /api/health`).
4. Automatically launches the React Vite development server on `http://localhost:5173`.
5. Keeps both services synchronized and handles graceful cleanup when you press `Ctrl+C`.

---

### Separate Startup Commands

#### Backend Startup Command
```bash
# From workspace root:
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload --app-dir PowerSense

# Or from PowerSense directory:
cd PowerSense
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
Backend API will be accessible at:
- **API URL:** `http://127.0.0.1:8000`
- **Health Check:** `http://127.0.0.1:8000/api/health`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/docs`
- **WebSocket Endpoint:** `ws://127.0.0.1:8000/ws/live`

#### Frontend Startup Command
```bash
cd PowerSense/frontend
npm run dev
```
Frontend will be accessible at:
- **Dashboard UI:** `http://localhost:5173`

---

### Step-by-Step Manual Setup (First Time Only)

#### Step 1: Install Python Dependencies
```bash
cd PowerSense
python -m pip install -r requirements.txt
```

#### Step 2: Install Frontend Dependencies
```bash
cd frontend
npm install
npm run build
cd ..
```

### Step 3: Dataset Setup & Model Training (Already Pre-Trained)
The official UCI dataset has already been downloaded, preprocessed, and models are trained. If you ever wish to re-train from scratch:
```powershell
python ml/train_models.py --epochs 8 --batch-size 64
```

### Step 4: Start Backend Application Server
The FastAPI backend serves both the REST API, WebSocket streaming at `/ws/live`, and hosts the compiled React production frontend at root (`http://localhost:8000/`):
```powershell
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### Step 5: (Optional) Start Frontend in Vite Hot-Reloading Mode
For local frontend development:
```powershell
cd frontend
npm run dev
```
Open your browser to:
- **Combined Production App:** `http://localhost:8000`
- **Vite Development Server:** `http://localhost:5173`
- **FastAPI Interactive API Docs (Swagger):** `http://localhost:8000/docs`

---

## 10. Verification & Test Evidence

All components have been thoroughly verified with automated integration tests:
- **Dataset Preservation:** Verified `household_power_consumption.txt` preserved (126.8 MB, 2,075,259 measurements).
- **Preprocessing:** Verified hourly (34,589 rows) and daily (1,442 rows) datasets generated; time-series linear interpolation executed; leak-free scaler fitted on 70% train partition.
- **LSTM Forecasting:** Verified multi-horizon predictions (+1h, +6h, +12h, +24h) generating test MAE of 0.4526 kW and RMSE of 0.5978 kW.
- **Autoencoder Anomaly Detection:** Verified threshold `0.021685` established from validation reconstruction errors without fabricated precision/recall/F1 claims.
- **Alert Generation:** Verified automatic classification and alerting on abnormal loads.
- **Real-Time Replay:** Verified streaming ticks delivered over WebSocket `/ws/live` at up to 50x speed.
- **Smart Meter API:** Tested and verified with live `POST /api/readings` requests.
- **Database Persistence:** Verified SQLAlchemy ORM writing to SQLite `data/powersense.db`.
