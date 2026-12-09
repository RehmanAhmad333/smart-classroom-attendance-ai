from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.db.session import get_db
from app.db.models import EdgeAgent, CaptureRun, Lecture, FaceEmbedding, Snapshot, SnapshotMatch
from app.api.deps import get_current_agent # <--- Authentication wapas import ho gaya
from app.core.errors import AppError
from app.schemas.edge import SnapshotBatchRequest, CompleteRequest
import uuid
from app.schemas.edge import EnrollRequest
from app.db.models import FaceEmbedding, Student


router = APIRouter(prefix="/edge", tags=["Edge Agent"])

# ---------------------------------------------------------
# 1. HEARTBEAT (Edge Agent check-in)
# ---------------------------------------------------------
@router.post("/heartbeat", operation_id="edge_heartbeat")
def heartbeat(current_agent: EdgeAgent = Depends(get_current_agent), db: Session = Depends(get_db)): # <--- Auth wapas
    current_agent.last_seen_at = datetime.now(timezone.utc)
    db.commit()
    
    assigned_run = db.query(CaptureRun).join(Lecture).filter(
        Lecture.room_id == current_agent.room_id,
        Lecture.status == "running",
        CaptureRun.agent_id == current_agent.id
    ).first()
    
    run_data = None
    if assigned_run:
        lecture = db.query(Lecture).filter(Lecture.id == assigned_run.lecture_id).first()
        run_data = {
            "run_id": str(assigned_run.id),
            "lecture_id": str(assigned_run.lecture_id),
            "starts_at": lecture.starts_at.isoformat(),
            "ends_at": lecture.ends_at.isoformat(),
            "capture_interval_s": lecture.capture_interval_s,
            "expected_snapshots": assigned_run.expected_snapshots,
            "min_confidence": 0.42
        }
    return {"server_time": datetime.now(timezone.utc).isoformat(), "poll_after_s": 2, "assigned_run": run_data}

# ---------------------------------------------------------
# 2. ACK (Edge Agent accepts the run)
# ---------------------------------------------------------
@router.post("/runs/{run_id}/ack", operation_id="edge_run_ack")
def ack_run(run_id: uuid.UUID, current_agent: EdgeAgent = Depends(get_current_agent), db: Session = Depends(get_db)): # <--- Auth wapas
    run = db.query(CaptureRun).filter(CaptureRun.id == run_id, CaptureRun.agent_id == current_agent.id).first()
    if not run: raise AppError(code="edge.run_mismatch", message="Run mismatch", status_code=403)
        
    lecture = db.query(Lecture).filter(Lecture.id == run.lecture_id).first()
    if datetime.now(timezone.utc) >= lecture.ends_at:
        raise AppError(code="edge.run_expired", message="Window closed", status_code=409)
        
    run.status = "running"
    db.commit()
    return {"ok": True, "run": {"run_id": str(run.id), "ends_at": lecture.ends_at.isoformat()}}

# ---------------------------------------------------------
# 3. GALLERY
# ---------------------------------------------------------
@router.get("/runs/{run_id}/gallery", operation_id="edge_get_gallery")
def get_gallery(run_id: uuid.UUID, current_agent: EdgeAgent = Depends(get_current_agent), db: Session = Depends(get_db)): # <--- Auth wapas
    run = db.query(CaptureRun).filter(CaptureRun.id == run_id, CaptureRun.agent_id == current_agent.id).first()
    if not run: raise AppError(code="edge.run_mismatch", message="Run mismatch", status_code=403)
    
    embeddings = db.query(FaceEmbedding).filter(FaceEmbedding.tenant_id == current_agent.tenant_id).all()
    return {"model": "sface-r100", "dim": 128, "vectors": [{"student_id": str(e.student_id), "vector": e.vector} for e in embeddings]}

# ---------------------------------------------------------
# 4. SNAPSHOTS
# ---------------------------------------------------------
@router.post("/runs/{run_id}/snapshots", operation_id="edge_snapshot_ingest")
def ingest_snapshots(run_id: uuid.UUID, req: SnapshotBatchRequest, current_agent: EdgeAgent = Depends(get_current_agent), db: Session = Depends(get_db)): # <--- Auth wapas
    run = db.query(CaptureRun).filter(CaptureRun.id == run_id, CaptureRun.agent_id == current_agent.id).first()
    if not run or run.status == "closed": raise AppError(code="edge.run_closed", message="Run is closed", status_code=409)

    lecture = db.query(Lecture).filter(Lecture.id == run.lecture_id).first()
    accepted, duplicates = [], []

    for snap in req.snapshots:
        if snap.captured_at > lecture.ends_at: continue 
        existing = db.query(Snapshot).filter(Snapshot.run_id == run_id, Snapshot.client_seq == snap.client_seq).first()
        if existing:
            duplicates.append(snap.client_seq)
            continue
            
        new_snap = Snapshot(
            tenant_id=run.tenant_id, run_id=run_id, client_seq=snap.client_seq,
            captured_at=snap.captured_at, status=snap.status, failure_reason=snap.failure_reason, 
            face_count=snap.face_count, low_quality_faces=snap.low_quality_faces,
            other_class_faces=snap.other_class_faces, unknown_faces=snap.unknown_faces, teacher_faces=snap.teacher_faces
        )
        db.add(new_snap)
        db.flush()
        for match in snap.matches:
            db.add(SnapshotMatch(tenant_id=run.tenant_id, snapshot_id=new_snap.id, student_id=match.student_id, similarity=match.similarity))
        accepted.append(snap.client_seq)
        
    db.commit()
    return {"accepted": accepted, "duplicates": duplicates, "rejected": []}

# ---------------------------------------------------------
# 5. COMPLETE
# ---------------------------------------------------------
@router.post("/runs/{run_id}/complete", operation_id="edge_run_complete")
def complete_run(run_id: uuid.UUID, req: CompleteRequest, current_agent: EdgeAgent = Depends(get_current_agent), db: Session = Depends(get_db)): # <--- Auth wapas
    run = db.query(CaptureRun).filter(CaptureRun.id == run_id, CaptureRun.agent_id == current_agent.id).first()
    if not run: raise AppError(code="edge.run_mismatch", message="Run mismatch", status_code=403)
    
    run.median_faces_detected = req.median_faces_detected
    run.status = "closed"
    run.closed_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}


@router.post("/enroll", operation_id="edge_enroll_face")
def enroll_face(req: EnrollRequest, current_agent: EdgeAgent = Depends(get_current_agent), db: Session = Depends(get_db)):
    # 1. Check if student exists
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise AppError(code="resource.not_found", message="Student not found", status_code=404)

    # 2. Save or Update Embedding
    existing = db.query(FaceEmbedding).filter(FaceEmbedding.student_id == req.student_id).first()
    if existing:
        existing.vector = req.vector
    else:
        db.add(FaceEmbedding(
            tenant_id=student.tenant_id, 
            student_id=student.id,
            model="sface-r100", 
            dim=128, 
            vector=req.vector
        ))
    
    db.commit()
    return {"ok": True, "message": f"Enrolled {student.roll_no} successfully"}