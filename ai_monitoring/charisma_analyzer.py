import os
import cv2
import threading
import time
import numpy as np
import sounddevice as sd
import mediapipe as mp
import requests

os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

# ==================== CONFIG ====================
FS = 22050
WINDOW_SIZE = 25
API_BASE_URL = "http://localhost:8000/api/web"
API_SEND_INTERVAL = 5  # seconds between API pushes

# ==================== SHARED STATE ====================
audio_amplitude = 0
smoothed_charisma = 0
_latest_snapshot = {}
_snapshot_lock = threading.Lock()


def audio_callback(indata, frames, time_info, status):
    global audio_amplitude
    audio_amplitude = np.linalg.norm(indata) / np.sqrt(len(indata))


# ==================== API SENDER THREAD ====================

def _api_sender():
    """Background thread: pushes a snapshot to the Django API every API_SEND_INTERVAL seconds."""
    while True:
        time.sleep(API_SEND_INTERVAL)
        with _snapshot_lock:
            snapshot = dict(_latest_snapshot)

        if not snapshot:
            continue

        try:
            resp = requests.post(
                f"{API_BASE_URL}/doctor-performance/",
                json=snapshot,
                timeout=5,
            )
            if resp.status_code not in (200, 201):
                print(f"[API] Warning: server returned {resp.status_code} — {resp.text[:120]}")
        except requests.exceptions.ConnectionError:
            print("[API] Connection refused — is the Django server running?")
        except Exception as exc:
            print(f"[API] Error sending data: {exc}")


# ==================== MAIN LOOP ====================

def run():
    global smoothed_charisma

    mp_pose = mp.solutions.pose
    mp_drawing = mp.solutions.drawing_utils
    pose = mp_pose.Pose(min_detection_confidence=0.6, min_tracking_confidence=0.6)
    motion_history = []

    cap = cv2.VideoCapture(0)

    # Start background API sender
    sender = threading.Thread(target=_api_sender, daemon=True)
    sender.start()

    with sd.InputStream(callback=audio_callback, channels=1, samplerate=FS):
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            frame = cv2.flip(frame, 1)
            h, w, _ = frame.shape
            img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = pose.process(img_rgb)

            motion_score = 0
            vocal_energy = int(np.interp(audio_amplitude, [0, 0.1], [0, 100]))

            if results.pose_landmarks:
                mp_drawing.draw_landmarks(frame, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)

                landmarks = results.pose_landmarks.landmark
                pts = [
                    landmarks[15].x, landmarks[15].y,
                    landmarks[16].x, landmarks[16].y,
                ]
                motion_history.append(pts)
                if len(motion_history) > WINDOW_SIZE:
                    motion_history.pop(0)

                if len(motion_history) > 5:
                    motion_diff = np.std(motion_history, axis=0).mean()
                    motion_score = int(np.interp(motion_diff, [0.002, 0.03], [0, 100]))

            raw_charisma = (motion_score * 0.5) + (vocal_energy * 0.5)
            smoothed_charisma = int(0.7 * smoothed_charisma + 0.3 * raw_charisma)

            # Status label
            if smoothed_charisma > 65:
                ui_color = (0, 255, 0)
                status_text = "Highly Active"
            elif smoothed_charisma > 35:
                ui_color = (0, 255, 255)
                status_text = "Good Presence"
            else:
                ui_color = (0, 0, 255)
                status_text = "Low Energy"

            # Update shared snapshot for the API sender thread
            with _snapshot_lock:
                _latest_snapshot.update({
                    'motion_score': motion_score,
                    'vocal_energy': vocal_energy,
                    'charisma_score': smoothed_charisma,
                    'status': status_text,
                })

            # ==================== UI ====================
            cv2.rectangle(frame, (15, 15), (350, 160), (0, 0, 0), -1)
            cv2.rectangle(frame, (15, 15), (350, 160), ui_color, 2)

            cv2.putText(frame, f"CHARISMA: {smoothed_charisma}%", (30, 55), 2, 1, ui_color, 2)
            cv2.putText(frame, f"Status: {status_text}", (30, 85), 1, 1.2, (255, 255, 255), 1)

            cv2.rectangle(frame, (30, 110), (int(30 + vocal_energy * 2.5), 120), (255, 200, 0), -1)
            cv2.putText(frame, "Vocal", (30, 105), 1, 0.8, (200, 200, 200), 1)

            cv2.rectangle(frame, (30, 140), (int(30 + motion_score * 2.5), 150), (0, 200, 255), -1)
            cv2.putText(frame, "Motion", (30, 135), 1, 0.8, (200, 200, 200), 1)

            cv2.imshow('AI Performance Analyzer', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == '__main__':
    run()
