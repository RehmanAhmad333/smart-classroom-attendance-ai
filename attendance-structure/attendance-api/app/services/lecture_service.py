from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.db.models import Lecture, CaptureRun, EdgeAgent
from app.core.errors import AppError
from app.services.finalize_service import finalize_lecture # Yeh import zaroori hai
import uuid

def start_lecture(db: Session, lecture_id: uuid.UUID) -> dict:
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if not lecture: 
        raise AppError(code="resource.not_found", message="Lecture not found", status_code=404)
        
    if lecture.status != "scheduled": 
        raise AppError(code="lecture.invalid_state", message=f"Lecture is {lecture.status}, not scheduled", status_code=409)

    now = datetime.now(timezone.utc)
    if now >= lecture.ends_at: 
        raise AppError(code="lecture.window_closed", message="Lecture window has already closed", status_code=409)

    time_left = (lecture.ends_at - now).total_seconds()
    expected = int(time_left // lecture.capture_interval_s) + 1

    agent = db.query(EdgeAgent).filter(EdgeAgent.room_id == lecture.room_id, EdgeAgent.is_active == True).first()
    if not agent: 
        raise AppError(code="lecture.no_agent", message="The capture laptop is not connected to this room", status_code=409)

    try:
        run = CaptureRun(
            tenant_id=lecture.tenant_id, 
            lecture_id=lecture.id, 
            agent_id=agent.id, 
            expected_snapshots=expected,
            status="queued"
        )
        db.add(run)
        lecture.status = "running"
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(code="lecture.already_running", message="A lecture is already running in this room or offering.", status_code=409)

    return {"lecture_id": lecture.id, "status": "running", "run_id": run.id, "expected_snapshots": expected}


def stop_lecture(db: Session, lecture_id: uuid.UUID) -> dict:
    # YEH WALA USE KAREIN
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if not lecture: raise AppError(code="resource.not_found", message="Lecture not found", status_code=404)
    if lecture.status != "running": raise AppError(code="lecture.invalid_state", message="Lecture not running", status_code=409)

    result = finalize_lecture(db, lecture_id)
    db.commit()
    return result