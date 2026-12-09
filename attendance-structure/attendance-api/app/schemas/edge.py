from pydantic import BaseModel, Field
from typing import List, Optional
import uuid
from datetime import datetime

class SnapshotMatch(BaseModel):
    student_id: uuid.UUID
    similarity: float = Field(..., ge=-1, le=1)

class SnapshotItem(BaseModel):
    client_seq: int = Field(..., ge=1, le=1000)
    captured_at: datetime
    status: str = Field(..., pattern="^(ok|failed)$")
    failure_reason: Optional[str] = None
    face_count: int = Field(..., ge=0)
    low_quality_faces: int = Field(default=0, ge=0)
    other_class_faces: int = Field(default=0, ge=0)
    unknown_faces: int = Field(default=0, ge=0)
    teacher_faces: int = Field(default=0, ge=0)
    matches: List[SnapshotMatch] = []

class SnapshotBatchRequest(BaseModel):
    snapshots: List[SnapshotItem] = Field(..., max_length=20)

class CompleteRequest(BaseModel):
    ended_at: datetime
    final_seq: int
    median_faces_detected: int

class EnrollRequest(BaseModel):
    student_id: uuid.UUID
    vector: List[float]