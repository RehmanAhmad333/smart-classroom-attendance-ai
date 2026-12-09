from typing import Protocol
from datetime import datetime

class FrameSource(Protocol):
    def read(self) -> tuple[bytes | None, datetime]: ...
    @property
    def name(self) -> str: ...