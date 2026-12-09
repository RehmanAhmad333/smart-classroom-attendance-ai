import cv2
import numpy as np
import sys
import httpx
import os
from dotenv import load_dotenv
from agent.vision.detector import FaceDetector
from agent.vision.recognizer import FaceRecognizer

# .env file load karein
load_dotenv()

# Environment variables se API URL aur Key uthayein (fallback ke sath)
API_BASE = os.getenv("API_BASE", "http://localhost:8000/api/v1")
AGENT_KEY = os.getenv("AGENT_KEY", "gala_secret_agent_key_2026")
HEADERS = {"X-Agent-Key": AGENT_KEY}

detector = FaceDetector()
recognizer = FaceRecognizer()

def enroll(student_id, photo_path):
    print(f"Processing photo: {photo_path}...")
    img = cv2.imread(photo_path)
    if img is None:
        print(f"Could not read {photo_path}. Check if file exists.")
        return

    faces = detector.detect(img)
    if faces is None or len(faces) == 0:
        print(f"No face found in {photo_path}")
        return
        
    # Agar ek se zyada chehre hain, toh sabse bada chehra uthao
    if len(faces) > 1:
        faces = sorted(faces, key=lambda x: x[2]*x[3], reverse=True)

    # Embedding nikalo aur normalize karo
    vec = recognizer.get_embedding(img, faces[0])
    vec = vec / np.linalg.norm(vec) 
    
    print("Sending embedding to server...")
    
    try:
        # Send to Backend API with Error Handling
        response = httpx.post(
            f"{API_BASE}/edge/enroll", 
            headers=HEADERS, 
            json={"student_id": student_id, "vector": vec.tolist()},
            timeout=10.0 # Timeout taake request hang na ho
        )
        
        if response.status_code == 200:
            print(f"Enrolled {student_id} successfully! (Database updated)")
        else:
            print(f"API Error ({response.status_code}): {response.text}")
            
    except httpx.RequestError as e:
        print(f"Network Error: Could not connect to backend. Is the server running?")
        print(f"Details: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python enroll.py <STUDENT_UUID> <PHOTO_PATH>")
        print("Example: python enroll.py 01a25653-84d4-7565-adc1-2c1f8e34ee4f my_photo.jpg")
    else:
        enroll(sys.argv[1], sys.argv[2])