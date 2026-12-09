import cv2
import numpy as np
import os
from agent.vision.detector import FaceDetector
from agent.vision.recognizer import FaceRecognizer

def run_calibration(gallery_dir, test_dir):
    detector = FaceDetector()
    recognizer = FaceRecognizer()
    
    gallery_matrix, gallery_ids = [], []
    print("Loading Gallery...")
    for filename in os.listdir(gallery_dir):
        if not filename.endswith(".jpg"): continue
        student_id = filename.split(".")[0]
        img = cv2.imread(os.path.join(gallery_dir, filename))
        if img is None: continue
        faces = detector.detect(img)
        if faces is not None and len(faces) > 0:
            vec = recognizer.get_embedding(img, faces[0])
            vec = vec / np.linalg.norm(vec) # FIX: L2 Normalization
            gallery_matrix.append(vec)
            gallery_ids.append(student_id)
            
    gallery_matrix = np.array(gallery_matrix)
    
    genuine, impostor = [], []
    print("Testing...")
    for filename in os.listdir(test_dir):
        if not filename.endswith(".jpg"): continue
        true_id = filename.split(".")[0]
        img = cv2.imread(os.path.join(test_dir, filename))
        if img is None: continue
        
        faces = detector.detect(img)
        if faces is not None and len(faces) > 0:
            vec = recognizer.get_embedding(img, faces[0])
            vec = vec / np.linalg.norm(vec) # Normalize
            
            scores = gallery_matrix @ vec
            sorted_idx = np.argsort(scores)[::-1]
            
            if gallery_ids[sorted_idx[0]] == true_id:
                genuine.append(scores[sorted_idx[0]])
                impostor.append(scores[sorted_idx[1]])
            else:
                impostor.append(scores[sorted_idx[0]])

    if not genuine or not impostor:
        print("Not enough data.")
        return

    p99_imp = np.percentile(impostor, 99) if impostor else 0
    p5_gen = np.percentile(genuine, 5) if genuine else 1
    
    print(f"\n--- Calibration Results ---")
    print(f"Genuine Avg: {np.mean(genuine):.3f}")
    print(f"Impostor Avg: {np.mean(impostor):.3f}")
    print(f"Suggested MIN_CONFIDENCE: {max(p99_imp, 0.42):.3f}")
    print(f"95% Genuine pass above: {p5_gen:.3f}")

if __name__ == "__main__":
    run_calibration("calibration/gallery", "calibration/test")