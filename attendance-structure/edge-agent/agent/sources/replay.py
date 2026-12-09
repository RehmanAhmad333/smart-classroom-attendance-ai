import os
from datetime import datetime, timezone
from .base import FrameSource

class ReplaySource(FrameSource):
    def __init__(self, folder_path: str = "replay_frames"):
        self.folder_path = folder_path
        
        # Agar folder nahi hai, toh crash hone ke bajaye khali folder bana de
        os.makedirs(self.folder_path, exist_ok=True)
        
        self.images = sorted([f for f in os.listdir(self.folder_path) if f.endswith(('.jpg', '.jpeg', '.png'))])
        self.index = 0
        
        if not self.images:
            print(f"⚠️ WARNING: No images found in '{self.folder_path}'. Replay will fail.")
        else:
            print(f"✅ Replay mode ready with {len(self.images)} images.")

    def read(self) -> tuple[bytes | None, datetime]:
        if not self.images:
            return None, datetime.now(timezone.utc)
            
        img_path = os.path.join(self.folder_path, self.images[self.index])
        
        try:
            with open(img_path, 'rb') as f:
                img_bytes = f.read()
            
            # Loop back to the first image if we reach the end
            self.index = (self.index + 1) % len(self.images)
            return img_bytes, datetime.now(timezone.utc)
        except Exception as e:
            print(f"Error reading replay image: {e}")
            return None, datetime.now(timezone.utc)

    @property
    def name(self) -> str:
        return "replay"