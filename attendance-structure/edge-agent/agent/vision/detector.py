import cv2
import numpy as np

class FaceDetector:
    def __init__(self, model_path="models/yunet.onnx"):
        self.detector = cv2.FaceDetectorYN.create(model_path, "", (320, 320))
    
    def detect(self, frame):
        h, w = frame.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(frame)
        return faces if faces is not None else []