import math
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timezone
from app.db.models import Lecture, CaptureRun, Snapshot, SnapshotMatch, Enrollment, AttendanceRecord, FaceEmbedding, Room
from app.core.errors import AppError
import uuid

def finalize_lecture(db: Session, lecture_id: uuid.UUID):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if not lecture: raise AppError(code="resource.not_found", message="Lecture not found", status_code=404)
    
    # Idempotency: Agar pehle se finalized hai, toh kuch na karo
    if lecture.status == "finalized":
        return {"lecture_id": lecture.id, "status": "finalized", "message": "Already finalized"}

    run = db.query(CaptureRun).filter(CaptureRun.lecture_id == lecture.id).first()
    if not run: raise AppError(code="lecture.no_agent", message="No capture run found", status_code=409)
    
    # 1. Get usable snapshots
    ok_snapshots = db.query(Snapshot).filter(Snapshot.run_id == run.id, Snapshot.status == 'ok').all()
    captured = len(ok_snapshots)
    
    # 2. Rule 5: Below 6 snapshots, manual mode
    is_manual = captured < 6
    
    # 3. Coverage Check (Calculated HERE from raw snapshots)
    face_counts = sorted([s.face_count for s in ok_snapshots])
    median_faces = 0
    if face_counts:
        mid = len(face_counts) // 2
        median_faces = (face_counts[mid] if len(face_counts) % 2 != 0 else (face_counts[mid-1] + face_counts[mid]) / 2.0)
    
    room = db.query(Room).filter(Room.id == lecture.room_id).first()
    enrollments = db.query(Enrollment).filter(Enrollment.offering_id == lecture.offering_id, Enrollment.is_active == True).all()
    roster_size = len(enrollments)
    
    coverage_ok = False
    if not is_manual and room.coverage_ok:
        # 20% floor rule (Document Section 2.6 Rule 6)
        if median_faces >= 1 and median_faces >= math.ceil(0.20 * roster_size):
            coverage_ok = True

    # 4. Get seen counts per student
    seen_counts = {}
    if not is_manual:
        matches = db.query(SnapshotMatch.student_id, func.count(SnapshotMatch.id)).join(Snapshot).filter(
            Snapshot.run_id == run.id, Snapshot.status == 'ok'
        ).group_by(SnapshotMatch.student_id).all()
        seen_counts = {str(sid): count for sid, count in matches}

    # 5. Enrolled students with Face Data
    has_face_data = {str(sid[0]) for sid in db.query(FaceEmbedding.student_id).filter(FaceEmbedding.tenant_id == lecture.tenant_id).all()}

    # 6. Build Attendance Records
    for enr in enrollments:
        existing_record = db.query(AttendanceRecord).filter(AttendanceRecord.lecture_id == lecture.id, AttendanceRecord.enrollment_id == enr.id).first()
        if existing_record: continue

        status, source, ai_zone = None, None, None
        seen = seen_counts.get(str(enr.student_id), 0)
        
        if is_manual:
            ai_zone = 'manual'
        elif str(enr.student_id) not in has_face_data:
            ai_zone = 'no_face_data'
        elif seen * 100 >= 75 * captured:  # Strict Integer Math
            ai_zone = 'confirmed'
            status, source = 'present', 'ai'
        elif seen * 100 >= 40 * captured:  # Strict Integer Math
            ai_zone = 'partial'
        else:
            ai_zone = 'not_seen'
            if coverage_ok:
                status, source = 'absent', 'ai'
            # Agar coverage_ok false hai, toh status NULL (Needs Review) rahega

        db.add(AttendanceRecord(
            tenant_id=lecture.tenant_id, lecture_id=lecture.id, enrollment_id=enr.id,
            student_id=enr.student_id, status=status, source=source, ai_zone=ai_zone,
            seen=seen if not is_manual else 0, captured=captured if not is_manual else 0
        ))

    # 7. Update Run and Lecture
    run.coverage_ok = coverage_ok
    run.status = "closed"
    run.closed_at = datetime.now(timezone.utc)
    lecture.status = "finalized"
    lecture.capture_mode = 'manual' if is_manual else 'ai'
    lecture.finalized_at = datetime.now(timezone.utc)
    
    db.flush() # Note: Commit endpoint mein hoga
    return {"lecture_id": lecture.id, "status": "finalized", "captured": captured, "coverage_ok": coverage_ok}