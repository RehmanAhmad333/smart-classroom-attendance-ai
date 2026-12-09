import httpx
import cv2
import numpy as np
from datetime import datetime, timezone
from .base import FrameSource

class PhoneSource(FrameSource):
    def __init__(self, url: str, timeout: float = 5.0):
        self.url = url
        self.client = httpx.Client(timeout=timeout)
        self.consecutive_failures = 0

    def read(self) -> tuple[bytes | None, datetime]:
        try:
            # /shot.jpg IP Webcam ka direct image endpoint hai (Document Section 8.10)
            response = self.client.get(self.url)
            if response.status_code == 200:
                img_bytes = response.content
                
                # Decode test taake black/corrupt frame detect ho jaye
                np_arr = np.frombuffer(img_bytes, np.uint8)
                frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                
                if frame is not None and frame.size > 0:
                    self.consecutive_failures = 0
                    return img_bytes, datetime.now(timezone.utc)
            
            self.consecutive_failures += 1
            return None, datetime.now(timezone.utc)
            
        except (httpx.TimeoutException, httpx.RequestError):
            # Wi-Fi drop ya timeout
            self.consecutive_failures += 1
            return None, datetime.now(timezone.utc)

    @property
    def name(self) -> str:
        return "phone"