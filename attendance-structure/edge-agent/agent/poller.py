import time, httpx, sqlite3, json, cv2, os
import numpy as np
from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor
from dotenv import load_dotenv

from vision.pipeline import process_frame
from sources.phone import PhoneSource
from sources.replay import ReplaySource

# .env file load karein
load_dotenv()

API_BASE = os.getenv("API_BASE", "http://localhost:8000/api/v1")
AGENT_KEY = os.getenv("AGENT_KEY", "gala_secret_agent_key_2026")
HEADERS = {"X-Agent-Key": AGENT_KEY}
POOL = ProcessPoolExecutor(max_workers=1)

# Dynamic Source Selection based on .env
SOURCE_TYPE = os.getenv("SOURCE", "phone")

if SOURCE_TYPE == "replay":
    camera = ReplaySource("replay_frames") 
    print("RUNNING IN REPLAY MODE - SIMULATING CAMERA")
else:
    PHONE_URL = os.getenv("PHONE_URL", "http://172.19.21.28:8080/shot.jpg")
    camera = PhoneSource(url=PHONE_URL)
    print("RUNNING IN LIVE PHONE CAMERA MODE")

# Outbox Setup
conn = sqlite3.connect('outbox.db')
conn.execute('''CREATE TABLE IF NOT EXISTS outbox 
    (run_id TEXT, seq INTEGER, payload TEXT, PRIMARY KEY (run_id, seq))''')
conn.commit()

def run_agent():
    print("--- Edge Agent Started. Polling... ---")
    current_run_id = None
    next_capture_time = 0
    seq = 1
    gallery_matrix, gallery_ids = np.array([]), []
    
    while True:
        try:
            r = httpx.post(f"{API_BASE}/edge/heartbeat", headers=HEADERS, timeout=5.0)
            
            if r.status_code == 401:
                print("CRITICAL: Invalid Agent Key. Stopping.")
                break
            elif r.status_code != 200:
                time.sleep(2)
                continue

            run = r.json().get("assigned_run")
            
            if run and not current_run_id:
                current_run_id = run["run_id"]
                capture_interval = run.get("capture_interval_s", 60)
                min_confidence = run.get("min_confidence", 0.42)
                ends_at_str = run.get("ends_at")
                ends_at = datetime.fromisoformat(ends_at_str.replace("Z", "+00:00"))
                
                gal_res = httpx.get(f"{API_BASE}/edge/runs/{current_run_id}/gallery", headers=HEADERS).json()
                if "vectors" in gal_res and len(gal_res["vectors"]) > 0:
                    gallery_matrix = np.array([v["vector"] for v in gal_res["vectors"]])
                    gallery_ids = [v["student_id"] for v in gal_res["vectors"]]
                
                httpx.post(f"{API_BASE}/edge/runs/{current_run_id}/ack", headers=HEADERS)
                print(f"--- Run Acknowledged: {current_run_id} ---")
                next_capture_time = time.time()
                seq = 1
                
            elif current_run_id and time.time() >= next_capture_time:
                # Check if run time is over
                if datetime.now(timezone.utc) >= ends_at:
                    print("Run window ended. Sending /complete...")
                    httpx.post(f"{API_BASE}/edge/runs/{current_run_id}/complete", headers=HEADERS, json={
                        "ended_at": datetime.now(timezone.utc).isoformat(), 
                        "final_seq": seq - 1, "median_faces_detected": 5
                    })
                    current_run_id = None
                    continue

                img_bytes, captured_at = camera.read()
                
                if img_bytes:
                    result = POOL.submit(process_frame, img_bytes, gallery_matrix, gallery_ids, min_confidence, 0.05).result()
                    status, fail_reason = "ok", None
                else:
                    # DEGRADED State Logic
                    if camera.consecutive_failures >= 2:
                        status, fail_reason = "failed", "camera_unreachable"
                        result = {"face_count": 0, "matches": [], "unknown_faces": 0, "low_quality_faces": 0, "other_class_faces": 0, "teacher_faces": 0}
                        print("--- Camera DEGRADED. Sending failed snapshot. ---")
                    else:
                        next_capture_time = time.time() + capture_interval
                        continue 

                payload = {
                    "snapshots": [{
                        "client_seq": seq, "captured_at": captured_at.isoformat(),
                        "status": status, "failure_reason": fail_reason, **result
                    }]
                }
                conn.execute("INSERT INTO outbox (run_id, seq, payload) VALUES (?, ?, ?)", (current_run_id, seq, json.dumps(payload)))
                conn.commit()
                print(f"--- Snapshot {seq} saved. Status: {status}, Faces: {result['face_count']} ---")
                seq += 1
                next_capture_time = time.time() + capture_interval
                
        except Exception as e:
            print(f"Heartbeat Error: {e}")
            
        if current_run_id:
            try:
                cursor = conn.execute("SELECT seq, payload FROM outbox WHERE run_id=? ORDER BY seq ASC LIMIT 10", (current_run_id,))
                for row in cursor.fetchall():
                    s_id, p_json = row
                    res = httpx.post(f"{API_BASE}/edge/runs/{current_run_id}/snapshots", headers=HEADERS, json=json.loads(p_json))
                    
                    if res.status_code == 200:
                        conn.execute("DELETE FROM outbox WHERE run_id=? AND seq=?", (current_run_id, s_id))
                        conn.commit()
                    elif res.status_code in [403, 409]:
                        print(f"Server rejected: {res.status_code}. Dropping outbox.")
                        conn.execute("DELETE FROM outbox WHERE run_id=?", (current_run_id,))
                        conn.commit()
                        current_run_id = None
                        break
            except: pass
                
        time.sleep(2)

if __name__ == "__main__":
    run_agent()