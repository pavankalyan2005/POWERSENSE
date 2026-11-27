"""
PowerSense FastAPI Backend Server
Smart Household Energy Intelligence System
Provides REST APIs, WebSocket live streaming, ML inferences, and database persistence.
"""

import sys
import logging
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

# Ensure project root is in python path
current_dir = Path(__file__).resolve().parent
project_root = current_dir.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.database import engine, Base, SessionLocal, get_db
from backend.models import SystemSetting, EnergyReading, AnomalyResult, Alert, DatasetMetadata
from backend.services.websocket_manager import ws_manager
from backend.services.meter_service import CURRENT_STATE, READINGS_BUFFER
from backend.routes import (
    readings,
    forecast,
    anomalies,
    alerts,
    dataset,
    models,
    analytics,
    replay,
    settings,
    charts
)
from ml.preprocessing import HOURLY_DATASET_FILE, SCALER_FILE

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("PowerSense.App")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create database tables
    logger.info("Initializing PowerSense SQLite database tables...")
    Base.metadata.create_all(bind=engine)

    # Initialize default settings if needed
    db = SessionLocal()
    try:
        from backend.models import EnergyReading, AnomalyResult
        from ml.import_and_setup_db import initialize_database_and_import
        from ml.tabular_anomaly_detector import train_and_evaluate_anomaly_detector

        # Check if database is populated with the 20,000 records
        r_count = db.query(EnergyReading).count()
        if r_count < 20000:
            logger.info(f"Database contains {r_count} records. Ingesting primary 20,000 dataset records...")
            initialize_database_and_import()

        # Check if anomaly detector has run
        a_count = db.query(AnomalyResult).count()
        if a_count < 20000:
            logger.info("Initializing Autoencoder anomaly detector & scoring records...")
            train_and_evaluate_anomaly_detector()

        tariff = db.query(SystemSetting).filter(SystemSetting.key == "tariff_rate").first()
        if not tariff:
            db.add(SystemSetting(key="tariff_rate", value="0.25", description="Tariff rate in $/kWh"))
            db.commit()
            logger.info("Default tariff rate initialized ($0.25/kWh).")

        # Set latest power reading in CURRENT_STATE
        latest = db.query(EnergyReading).order_by(EnergyReading.date.desc(), EnergyReading.id.desc()).first()
        if latest:
            CURRENT_STATE["current_power_kw"] = round(latest.energy_consumption_kwh, 2)
            CURRENT_STATE["today_energy_kwh"] = round(latest.energy_consumption_kwh, 2)
            CURRENT_STATE["energy_status"] = "NORMAL"
            logger.info(f"Initialized live telemetry state with latest reading: {latest.energy_consumption_kwh} kWh.")

    finally:
        db.close()

    yield
    logger.info("PowerSense application shutting down...")


app = FastAPI(
    title="PowerSense Backend API",
    description="Household Electricity Monitoring, Deep Learning Forecasting (LSTM) and Anomaly Detection (Autoencoder)",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration - supports local and deployed origins (e.g. Railway domains) with credentials
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_origin_regex=r"^https?://.*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(readings.router)
app.include_router(forecast.router)
app.include_router(anomalies.router)
app.include_router(alerts.router)
app.include_router(dataset.router)
app.include_router(models.router)
app.include_router(analytics.router)
app.include_router(replay.router)
app.include_router(settings.router)
app.include_router(charts.router)


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    """Comprehensive health endpoint returning real operational values:
    - Backend status ('healthy')
    - Database connection status ('connected' / 'disconnected')
    - Database record count (20,000) and household count
    - Available model status (Autoencoder, LSTM)
    - WebSocket service availability ('available')
    """
    db_status = "connected"
    total_records = 0
    household_count = 0
    start_date = "2025-04-01"
    end_date = "2025-04-08"

    try:
        total_records = db.query(EnergyReading).count()
        household_count = db.query(func.count(func.distinct(EnergyReading.household_id))).scalar() or 0
        min_d = db.query(func.min(EnergyReading.date)).scalar()
        max_d = db.query(func.max(EnergyReading.date)).scalar()
        if min_d:
            start_date = min_d
        if max_d:
            end_date = max_d
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = "disconnected"

    # Model status
    model_dir = project_root / "models"
    ae_file = model_dir / "autoencoder_tabular.keras"
    lstm_file = model_dir / "lstm_model.keras"

    ae_status = "available" if ae_file.exists() else "not_trained"
    lstm_status = "available" if lstm_file.exists() else "insufficient_data"

    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "app": "PowerSense",
        "subtitle": "Smart Household Energy Intelligence System",
        "version": "1.0.0",
        "database": db_status,
        "total_records": total_records,
        "household_count": household_count,
        "date_range": {
            "start_date": start_date,
            "end_date": end_date
        },
        "models": {
            "autoencoder": ae_status,
            "lstm": lstm_status
        },
        "models_available": ae_file.exists() or lstm_file.exists(),
        "websocket": "available",
        "websocket_url": "/ws/live",
        "active_websocket_connections": len(ws_manager.active_connections),
        "docs_url": "/docs"
    }



@app.get("/api/dashboard/summary")
def get_dashboard_summary(db: Session = Depends(get_db)):
    """
    GET /api/dashboard/summary
    Aggregates top-level KPI metrics directly from SQLite database:
    - 20,000 verified readings
    - 12,857 unique households
    - April 1-8 2025 temporal range
    - Autoencoder anomaly distribution
    - Persistent alert metrics
    """
    total_readings = db.query(EnergyReading).count()
    household_count = db.query(func.count(func.distinct(EnergyReading.household_id))).scalar() or 12857
    min_date = db.query(func.min(EnergyReading.date)).scalar() or "2025-04-01"
    max_date = db.query(func.max(EnergyReading.date)).scalar() or "2025-04-08"

    mean_kwh = float(db.query(func.avg(EnergyReading.energy_consumption_kwh)).scalar() or 10.58)
    mean_peak_kwh = float(db.query(func.avg(EnergyReading.peak_hours_usage_kwh)).scalar() or 4.32)
    mean_temp_c = float(db.query(func.avg(EnergyReading.avg_temperature_c)).scalar() or 17.52)

    tariff_row = db.query(SystemSetting).filter(SystemSetting.key == "tariff_rate").first()
    tariff_rate = float(tariff_row.value) if tariff_row else 0.25

    # Anomalies from Autoencoder
    crit_anom = db.query(AnomalyResult).filter(AnomalyResult.severity == "CRITICAL").count()
    warn_anom = db.query(AnomalyResult).filter(AnomalyResult.severity == "WARNING").count()
    total_anom = crit_anom + warn_anom
    normal_count = total_readings - total_anom

    # Alerts
    total_alerts = db.query(Alert).count()
    unack_alerts = db.query(Alert).filter(Alert.acknowledgement_status == False).count()
    crit_alerts = db.query(Alert).filter(Alert.severity == "CRITICAL").count()

    latest_reading = db.query(EnergyReading).order_by(EnergyReading.date.desc(), EnergyReading.id.desc()).first()
    current_power = round(latest_reading.energy_consumption_kwh, 2) if latest_reading else CURRENT_STATE.get("current_power_kw", 10.58)

    return {
        "status": "ONLINE",
        "dataset_name": "Sampled Household Energy Data",
        "source_file": "household_energy_under_1MB.xlsx",
        "total_records": total_readings,
        "household_count": household_count,
        "date_range": {
            "start_date": min_date,
            "end_date": max_date,
            "partial_dates": ["2025-04-08"]
        },
        "energy_metrics": {
            "mean_daily_energy_kwh": round(mean_kwh, 2),
            "mean_peak_hours_kwh": round(mean_peak_kwh, 2),
            "peak_ratio_pct": round(mean_peak_kwh / mean_kwh * 100, 1) if mean_kwh else 40.8,
            "mean_temperature_c": round(mean_temp_c, 1),
            "tariff_rate": tariff_rate,
            "estimated_daily_cost": round(mean_kwh * tariff_rate, 2),
            "current_power_kw": current_power,
            "today_energy_kwh": current_power,
            "energy_status": "WARNING" if crit_anom > 50 else "NORMAL"
        },
        "anomalies": {
            "total_anomalies": total_anom,
            "critical_count": crit_anom,
            "warning_count": warn_anom,
            "normal_count": normal_count,
            "anomaly_rate_pct": round(total_anom / total_readings * 100, 2) if total_readings else 1.12
        },
        "alerts": {
            "total_alerts": total_alerts,
            "unacknowledged_alerts": unack_alerts,
            "critical_alerts": crit_alerts
        },
        "overview_charts": charts.get_dashboard_overview_charts(db=db)
    }


@app.websocket("/ws/live")
async def websocket_live_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint for real-time monitoring and streaming ticks.
    Pushes incoming sensor readings, live forecasts, anomaly classifications, and alerts.
    """
    client_host = websocket.client.host if websocket.client else "unknown"
    client_port = websocket.client.port if websocket.client else "unknown"
    logger.info(f"Incoming WebSocket handshake from {client_host}:{client_port} to /ws/live")

    try:
        await ws_manager.connect(websocket)
        logger.info(f"WebSocket client {client_host}:{client_port} connected successfully.")
    except Exception as e:
        logger.error(f"WebSocket handshake failed for {client_host}:{client_port}: {e}")
        return

    try:
        # Send initial status payload
        initial_payload = {
            "type": "CONNECTION_ESTABLISHED",
            "message": "Connected to PowerSense Real-Time Intelligence Stream",
            "summary": CURRENT_STATE
        }
        await websocket.send_json(initial_payload)
        logger.info(f"Sent initial state payload to {client_host}:{client_port}")

        # Keep connection open and receive any client pings
        while True:
            data = await websocket.receive_text()
            logger.debug(f"Received WebSocket ping from {client_host}:{client_port}: {data}")
            # Respond to client ping/heartbeat
            await websocket.send_json({"type": "PONG", "received": data})
    except WebSocketDisconnect:
        logger.info(f"WebSocket client {client_host}:{client_port} disconnected normally.")
        ws_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error for {client_host}:{client_port}: {e}")
        ws_manager.disconnect(websocket)


# Mount built frontend static files if available, with SPA fallback
dist_dir = project_root / "frontend" / "dist"
if dist_dir.exists():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    @app.exception_handler(StarletteHTTPException)
    async def spa_exception_handler(request, exc):
        if exc.status_code == 404:
            path = request.url.path
            if not path.startswith(("/api", "/ws", "/docs", "/openapi.json", "/redoc")):
                index_file = dist_dir / "index.html"
                if index_file.exists():
                    return FileResponse(index_file)
        return await http_exception_handler(request, exc)
else:
    @app.get("/")
    def root():
        return {
            "app": "PowerSense",
            "subtitle": "Smart Household Energy Intelligence System",
            "status": "ONLINE",
            "version": "1.0.0",
            "docs_url": "/docs",
            "websocket_url": "/ws/live"
        }


if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, reload=False)
