"""
PowerSense Historical Replay Control Route
Controls streaming replay of historical UCI records (Start, Pause, Resume, Stop, Speed).
"""

from fastapi import APIRouter, HTTPException, status
from backend.schemas import ReplayStartRequest, ReplayStatusResponse
from backend.services.replay_service import replay_service

router = APIRouter(prefix="/api/replay", tags=["Replay"])


@router.post("/start", response_model=ReplayStatusResponse)
async def start_replay(request: ReplayStartRequest):
    """
    MODE 2: HISTORICAL REAL-TIME REPLAY
    Begins streaming historical measurements over WebSocket with live ML inference.
    """
    try:
        status_info = await replay_service.start(
            speed=request.speed,
            start_index=request.start_index
        )
        return status_info
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start replay: {str(e)}"
        )


@router.post("/pause", response_model=ReplayStatusResponse)
def pause_replay():
    return replay_service.pause()


@router.post("/resume", response_model=ReplayStatusResponse)
def resume_replay():
    return replay_service.resume()


@router.post("/stop", response_model=ReplayStatusResponse)
def stop_replay():
    return replay_service.stop()


@router.get("/status", response_model=ReplayStatusResponse)
def get_replay_status():
    return replay_service.get_status()


@router.post("/speed")
def update_replay_speed(speed: float):
    replay_service.set_speed(speed)
    return replay_service.get_status()
