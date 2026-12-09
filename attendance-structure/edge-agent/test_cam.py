import cv2
print("Testing Camera...")
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("ERROR: Webcam not found or is being used by another app (Zoom/Teams).")
else:
    print("SUCCESS: Webcam is working!")
    ret, frame = cap.read()
    if ret:
        print(f"Frame captured! Shape: {frame.shape}")
    cap.release()