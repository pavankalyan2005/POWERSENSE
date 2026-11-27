"""
PowerSense System Settings Route
Manages tariff rates, replay preferences, and alert sensitivities.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import SystemSetting
from backend.schemas import SettingsUpdate
from backend.services.meter_service import CURRENT_STATE

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    """
    Returns current system configurations.
    """
    settings_records = db.query(SystemSetting).all()
    settings_dict = {s.key: s.value for s in settings_records}

    tariff = float(settings_dict.get("tariff_rate", CURRENT_STATE["tariff_rate"]))
    default_speed = float(settings_dict.get("default_replay_speed", 1.0))
    threshold_multiplier = float(settings_dict.get("critical_threshold_ratio", 1.5))

    return {
        "tariff_rate": tariff,
        "default_replay_speed": default_speed,
        "critical_threshold_ratio": threshold_multiplier,
        "smart_meter_endpoint": "/api/readings",
        "websocket_endpoint": "/ws/live",
        "device_id_default": "HOUSEHOLD_01"
    }


@router.post("")
def update_settings(update: SettingsUpdate, db: Session = Depends(get_db)):
    """
    Updates system parameters.
    """
    if update.tariff_rate is not None:
        rec = db.query(SystemSetting).filter(SystemSetting.key == "tariff_rate").first()
        if not rec:
            rec = SystemSetting(key="tariff_rate", value=str(update.tariff_rate), description="Tariff rate in $/kWh")
            db.add(rec)
        else:
            rec.value = str(update.tariff_rate)
        CURRENT_STATE["tariff_rate"] = update.tariff_rate

    if update.default_replay_speed is not None:
        rec = db.query(SystemSetting).filter(SystemSetting.key == "default_replay_speed").first()
        if not rec:
            rec = SystemSetting(key="default_replay_speed", value=str(update.default_replay_speed))
            db.add(rec)
        else:
            rec.value = str(update.default_replay_speed)

    if update.critical_threshold_ratio is not None:
        rec = db.query(SystemSetting).filter(SystemSetting.key == "critical_threshold_ratio").first()
        if not rec:
            rec = SystemSetting(key="critical_threshold_ratio", value=str(update.critical_threshold_ratio))
            db.add(rec)
        else:
            rec.value = str(update.critical_threshold_ratio)

    db.commit()
    return get_settings(db)
