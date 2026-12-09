import cv2
import numpy as np
from .detector import FaceDetector
from .recognizer import FaceRecognizer

detector = FaceDetector()
recognizer = FaceRecognizer()

def resize_frame(frame, max_width=1920):
    h, w = frame.shape[:2]
    if w <= max_width: return frame
    scale = max_width / w
    return cv2.resize(frame, (max_width, int(h * scale)), interpolation=cv2.INTER_AREA)

def process_frame(image_bytes, gallery_matrix, gallery_ids, threshold=0.42, margin=0.05):
    np_arr = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None: return None
    
    frame = resize_frame(frame)
    faces = detector.detect(frame)
    
    matches, unknown = [], 0
    for face in faces:
        if face[-1] < 0.6: continue 
        
        vec = recognizer.get_embedding(frame, face)
        
        if len(gallery_ids) > 0:
            scores = gallery_matrix @ vec
            best_idx = np.argmax(scores)
            best_score = scores[best_idx]
            
            scores[best_idx] = -1 # Temporarily remove best to find second best
            second_best = np.max(scores) if len(scores) > 1 else -1
            
            if best_score >= threshold and (best_score - second_best) >= margin:
                matches.append({"student_id": str(gallery_ids[best_idx]), "similarity": float(best_score)})
            else:
                unknown += 1
        else:
            unknown += 1
            
    return {
        "face_count": len(faces), "matches": matches, "unknown_faces": unknown,
        "low_quality_faces": 0, "other_class_faces": 0, "teacher_faces": 0
    }