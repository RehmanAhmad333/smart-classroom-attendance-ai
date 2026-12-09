import cv2
import numpy as np

class FaceRecognizer:
    def __init__(self, model_path="models/sface.onnx"):
        self.recognizer = cv2.FaceRecognizerSF.create(model_path, "")
    
    def get_embedding(self, frame, face_box):
        aligned = self.recognizer.alignCrop(frame, face_box)
        feat = self.recognizer.feature(aligned)
        return feat.flatten() / np.linalg.norm(feat) # L2 Normalize