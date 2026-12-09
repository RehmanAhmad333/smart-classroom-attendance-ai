from pydantic import BaseModel, Field, model_validator
from datetime import datetime, date
from typing import Optional
import uuid

class LectureCreateRequest(BaseModel):
    offering_id: uuid.UUID
    room_id: uuid.UUID
    lecture_date: date
    starts_at: datetime
    ends_at: datetime
    capture_interval_s: int = Field(default=60, ge=10, le=600)

    @model_validator(mode='after')
    def check_dates(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")
        if self.lecture_date != self.starts_at.date():
            raise ValueError("lecture_date must match starts_at date")
        return self

class LectureResponse(BaseModel):
    id: uuid.UUID
    status: str
    capture_mode: Optional[str] = None
    expected_snapshots: Optional[int] = None