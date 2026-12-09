from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
import uuid

class AttendanceRowResponse(BaseModel):
    enrollment_id: uuid.UUID
    student_id: uuid.UUID
    roll_no: str
    full_name: str
    status: Optional[str] = None
    source: Optional[str] = None
    ai_zone: Optional[str] = None
    seen: Optional[int] = None
    captured: Optional[int] = None
    version: int
    needs_review: bool

class AttendanceSummaryResponse(BaseModel):
    roster: int
    present: int
    absent: int
    leave: int
    unresolved: int

class LectureAttendanceResponse(BaseModel):
    lecture_id: uuid.UUID
    status: str
    capture_mode: str
    thresholds: dict
    summary: AttendanceSummaryResponse
    rows: List[AttendanceRowResponse]

class AttendanceEditRequest(BaseModel):
    status: str = Field(..., pattern="^(present|absent|leave)$")
    version: int = Field(..., ge=1)
    reason: Optional[str] = Field(None, max_length=200)