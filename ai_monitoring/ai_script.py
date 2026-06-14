import cv2
import dlib
import numpy as np
import pickle
import threading
import queue
import logging
import requests
import os
import sys
import io
import time

from ultralytics import YOLO
from datetime import datetime

# ==========================
# إصلاح ترميز اللغة العربية
# ==========================

if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer,
        encoding="utf-8"
    )

# ==========================
# المسارات
# ==========================

PICKLE_PATH = "student_data.pickle"

SHAPE_PREDICTOR_PATH = "models/shape_predictor_68_face_landmarks.dat"

FACE_MODEL_PATH = "models/dlib_face_recognition_resnet_model_v1.dat"

YOLO_MODEL_PATH = r"D:\final_project\models\best.pt"

LOG_FILE = "system.log"

# ==========================
# الإعدادات
# ==========================

FACE_THRESHOLD = 0.50

YOLO_CONF = 0.25

YOLO_FRAME_SKIP = 3

SLEEP_THRESHOLD = 2

# ==========================
# API Settings
# ==========================

BASE_URL = "https://modern-dodos-yell.loca.lt/api/ai"

SESSION_ID = None
LECTURE_ID = None  # Set this to the active lecture ID before running

# How often (seconds) to push lecture metrics to the server
METRICS_INTERVAL = 30

# LocalTunnel blocks requests without this header — it returns HTML instead of JSON
HEADERS = {
    "bypass-tunnel-reminder": "192.168.1.12",
    "Content-Type": "application/json",
}

# ==========================
# Logging
# ==========================

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

# ==========================
# التأكد من الملفات
# ==========================

required_files = [
    PICKLE_PATH,
    SHAPE_PREDICTOR_PATH,
    FACE_MODEL_PATH,
    YOLO_MODEL_PATH
]

for file in required_files:
    if not os.path.exists(file):
        print(f"❌ الملف غير موجود : {file}")
        exit()

# ==========================
# تحميل بيانات الطلاب
# ==========================

with open(PICKLE_PATH, "rb") as f:
    student_data = pickle.load(f)

# ==========================
# تحميل Dlib
# ==========================

detector = dlib.get_frontal_face_detector()

predictor = dlib.shape_predictor(
    SHAPE_PREDICTOR_PATH
)

face_encoder = dlib.face_recognition_model_v1(
    FACE_MODEL_PATH
)

# ==========================
# تحميل YOLO
# ==========================

behavior_model = YOLO(
    YOLO_MODEL_PATH
)

# ==========================
# API Functions
# ==========================

def start_session(camera_index=0):
    global SESSION_ID, LECTURE_ID
    try:
        res = requests.post(
            f"{BASE_URL}/sessions/",
            json={"camera_index": camera_index},
            headers=HEADERS,
            timeout=5
        )
        data = res.json()
        SESSION_ID = data["id"]
        # Server may return the active lecture id alongside the session
        LECTURE_ID = data.get("lecture_id") or LECTURE_ID
        print(f"✅ Session Started : ID = {SESSION_ID} | Lecture ID = {LECTURE_ID}")
        logging.info(f"Session Started : ID = {SESSION_ID} | Lecture ID = {LECTURE_ID}")
    except Exception as e:
        print(f"⚠️ Could not connect to server : {e}")
        logging.warning(f"Session start failed : {e}")


def send_lecture_metrics(audio_clarity, body_language):
    """Push audio_clarity and body_language scores to the Django server."""
    if not LECTURE_ID:
        logging.warning("send_lecture_metrics skipped: LECTURE_ID not set")
        return
    try:
        res = requests.post(
            f"{BASE_URL}/lecture-metrics/",
            json={
                "lecture_id": LECTURE_ID,
                "audio_clarity": round(audio_clarity, 1),
                "body_language": round(body_language, 1),
            },
            headers=HEADERS,
            timeout=5,
        )
        if res.status_code == 200:
            logging.info(f"Lecture metrics sent: audio={audio_clarity:.1f} body={body_language:.1f}")
            print(f"📊 Metrics sent → audio_clarity={audio_clarity:.1f}  body_language={body_language:.1f}")
        else:
            logging.warning(f"Metrics API returned {res.status_code}: {res.text[:200]}")
    except Exception as e:
        logging.warning(f"Metrics API failed : {e}")


def end_session():
    try:

        
        requests.post(
            f"{BASE_URL}/sessions/end-active/",
            headers=HEADERS,
            timeout=3
        )
        print("✅ Session Ended")
        logging.info("Session Ended")
    except Exception as e:
        logging.warning(f"Session end failed : {e}")


# ==========================
# الكلاس الرئيسي
# ==========================

class SmartSystem:

    def __init__(self):

        print("========== Smart Monitoring ==========")

        self.cap = cv2.VideoCapture(
            0,
            cv2.CAP_DSHOW
        )

        self.cap.set(
            cv2.CAP_PROP_BUFFERSIZE,
            1
        )

        self.running = True

        self.frame_queue = queue.Queue(maxsize=1)

        self.display_frame = None

        self.face_results = []
        self.behavior_results = []

        self.face_lock = threading.Lock()
        self.behavior_lock = threading.Lock()
        self.frame_lock = threading.Lock()

        self.logged_attendance = set()
        self.logged_alerts = set()

        self.sleep_counter = 0
        self.frame_counter = 0

        # Metrics accumulators for periodic reporting
        self.behavior_alert_count = 0      # bad behaviours since last flush
        self.metrics_frames_checked = 0    # behavior frames processed

        # بدء الـ session على السيرفر
        start_session(camera_index=0)

        logging.info("System Started")
        print("✅ النظام جاهز للعمل")

    # =====================================
    # تسجيل الحضور
    # =====================================

    def log_attendance(self, student_name):

        if student_name == "Unknown":
            return

        if student_name in self.logged_attendance:
            return

        try:
            requests.post(
                f"{BASE_URL}/attendance/",
                json={
                    "student_name": student_name,
                    "session": SESSION_ID
                },
                headers=HEADERS,
                timeout=2
            )
        except Exception as e:
            logging.warning(f"Attendance API failed : {e}")

        self.logged_attendance.add(student_name)
        logging.info(f"Attendance -> {student_name}")
        print(f"✅ Attendance : {student_name}")

    # =====================================
    # تسجيل السلوك
    # =====================================

    def log_behavior_alert(self, student_name, behavior):

        now = datetime.now()
        date = now.strftime("%Y-%m-%d")
        minute = now.strftime("%H:%M")

        key = (student_name, behavior, date, minute)

        if key in self.logged_alerts:
            return

        try:
            requests.post(
                f"{BASE_URL}/behavior-alerts/",
                json={
                    "student_name": student_name,
                    "behavior": behavior,
                    "session": SESSION_ID
                },
                headers=HEADERS,
                timeout=2
            )
        except Exception as e:
            logging.warning(f"Behavior API failed : {e}")

        self.logged_alerts.add(key)
        self.behavior_alert_count += 1
        logging.warning(f"{student_name} -> {behavior}")
        print(f"⚠️ {student_name} : {behavior}")

    # =====================================
    # قراءة الكاميرا
    # =====================================

    def camera_reader(self):

        while self.running:

            ret, frame = self.cap.read()

            if not ret:
                logging.error("Camera Read Failed")
                self.running = False
                break

            if self.frame_queue.full():
                try:
                    self.frame_queue.get_nowait()
                except queue.Empty:
                    pass

            self.frame_queue.put(frame)

            with self.frame_lock:
                self.display_frame = frame.copy()

        self.cap.release()

    # =====================================
    # التعرف على الوجوه
    # =====================================

    def recognition_logic(self):

        while self.running:

            try:

                if self.frame_queue.empty():
                    time.sleep(0.01)
                    continue

                frame = self.frame_queue.queue[-1].copy()

                self.frame_counter += 1

                if self.frame_counter % 5 != 0:
                    continue

                small = cv2.resize(frame, None, fx=0.5, fy=0.5)

                rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

                faces = detector(rgb, 0)

                detected_faces = []

                for face in faces:

                    shape = predictor(rgb, face)

                    encoding = np.array(
                        face_encoder.compute_face_descriptor(rgb, shape)
                    )

                    name = "Unknown"

                    if len(student_data["encodings"]) > 0:

                        distances = np.linalg.norm(
                            student_data["encodings"] - encoding,
                            axis=1
                        )

                        index = np.argmin(distances)

                        if distances[index] < FACE_THRESHOLD:
                            name = student_data["names"][index]
                            self.log_attendance(name)

                    x1 = face.left() * 2
                    y1 = face.top() * 2
                    x2 = face.right() * 2
                    y2 = face.bottom() * 2

                    detected_faces.append(((x1, y1, x2, y2), name))

                with self.face_lock:
                    self.face_results = detected_faces

            except Exception as e:
                logging.exception(f"Recognition Error : {e}")
                time.sleep(0.05)

    # =====================================
    # حساب تقاطع مستطيلين (IoU)
    # =====================================

    def calculate_iou(self, box1, box2):

        xA = max(box1[0], box2[0])
        yA = max(box1[1], box2[1])
        xB = min(box1[2], box2[2])
        yB = min(box1[3], box2[3])

        inter = max(0, xB - xA) * max(0, yB - yA)

        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])

        union = area1 + area2 - inter

        if union == 0:
            return 0

        return inter / union

    # =====================================
    # ربط السلوك بالطالب الصحيح
    # =====================================

    def find_owner(self, behavior_box):

        best_name = "Unknown"
        best_iou = 0

        with self.face_lock:
            for face_box, name in self.face_results:
                iou = self.calculate_iou(behavior_box, face_box)
                if iou > best_iou:
                    best_iou = iou
                    best_name = name

        return best_name

    # =====================================
    # كشف السلوك
    # =====================================

    def behavior_logic(self):

        while self.running:

            try:

                if self.frame_queue.empty():
                    time.sleep(0.01)
                    continue

                frame = self.frame_queue.queue[-1].copy()

                if self.frame_counter % YOLO_FRAME_SKIP != 0:
                    continue

                results = behavior_model.predict(
                    frame,
                    conf=YOLO_CONF,
                    imgsz=320,
                    verbose=False
                )

                detected_behaviors = []
                sleep_detected = False

                for result in results:
                    for box in result.boxes:

                        coords = box.xyxy[0].cpu().numpy().astype(int)
                        x1, y1, x2, y2 = coords

                        label = behavior_model.names[int(box.cls[0])]
                        behavior_box = (x1, y1, x2, y2)
                        owner = self.find_owner(behavior_box)

                        if "sleep" in label.lower():
                            sleep_detected = True
                            if self.sleep_counter >= SLEEP_THRESHOLD:
                                detected_behaviors.append((behavior_box, label, owner))
                                self.log_behavior_alert(owner, label)
                        else:
                            detected_behaviors.append((behavior_box, label, owner))
                            self.log_behavior_alert(owner, label)

                if sleep_detected:
                    self.sleep_counter += 1
                else:
                    self.sleep_counter = 0

                with self.behavior_lock:
                    self.behavior_results = detected_behaviors

            except Exception as e:
                logging.exception(f"Behavior Error : {e}")
                time.sleep(0.05)

    # =====================================
    # عرض الفيديو
    # =====================================

    def video_stream(self):

        while self.running:

            with self.frame_lock:
                if self.display_frame is None:
                    continue
                frame = self.display_frame.copy()

            with self.face_lock:
                for face_box, name in self.face_results:
                    x1, y1, x2, y2 = face_box
                    color = (0, 255, 0) if name != "Unknown" else (0, 255, 255)
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(frame, name, (x1, y1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

            with self.behavior_lock:
                for behavior_box, label, owner in self.behavior_results:
                    x1, y1, x2, y2 = behavior_box
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
                    text = f"{owner} : {label}"
                    cv2.putText(frame, text, (x1, y1 - 10),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            cv2.imshow("Smart Classroom AI", frame)

            key = cv2.waitKey(1)
            if key & 0xFF == ord("q"):
                self.running = False
                break

        cv2.destroyAllWindows()

    # =====================================
    # إرسال مؤشرات المحاضرة دورياً
    # =====================================

    def metrics_sender(self):
        """
        Every METRICS_INTERVAL seconds, compute body_language from accumulated
        behaviour data and push it (along with a neutral audio_clarity placeholder)
        to the lecture-metrics endpoint.
        Audio clarity is held at 100 here because this script has no mic input;
        replace it with a real value if you integrate audio analysis.
        """
        while self.running:
            time.sleep(METRICS_INTERVAL)
            if not self.running:
                break

            # body_language: start at 100, subtract 5 per unique bad-behaviour alert
            alerts = self.behavior_alert_count
            self.behavior_alert_count = 0  # reset window

            body_language = max(0.0, 100.0 - alerts * 5)
            audio_clarity = 100.0  # replace with real mic analysis if available

            send_lecture_metrics(audio_clarity, body_language)

    # =====================================
    # تنظيف الذاكرة
    # =====================================

    def cleanup_memory(self):

        while self.running:
            try:
                if len(self.logged_alerts) > 5000:
                    self.logged_alerts.clear()
                    logging.info("Alert Cache Cleared")
                time.sleep(600)
            except Exception:
                pass

    # =====================================
    # تشغيل النظام
    # =====================================

    def start(self):

        print()
        print("==============================")
        print(" Smart Monitoring Started ")
        print("==============================")
        print()

        camera_thread = threading.Thread(target=self.camera_reader, daemon=True)
        face_thread = threading.Thread(target=self.recognition_logic, daemon=True)
        behavior_thread = threading.Thread(target=self.behavior_logic, daemon=True)
        display_thread = threading.Thread(target=self.video_stream, daemon=True)
        memory_thread = threading.Thread(target=self.cleanup_memory, daemon=True)
        metrics_thread = threading.Thread(target=self.metrics_sender, daemon=True)

        camera_thread.start()
        face_thread.start()
        behavior_thread.start()
        display_thread.start()
        memory_thread.start()
        metrics_thread.start()

        while self.running:
            time.sleep(1)

        logging.info("System Closed")
        self.cap.release()
        cv2.destroyAllWindows()

        print()
        print("✅ System Closed Successfully")
        print()

# =====================================
# Main
# =====================================

if __name__ == "__main__":
    try:
        system = SmartSystem()
        system.start()
    except KeyboardInterrupt:
        end_session()
        print()
        print("Stopped By User")
    except Exception as e:
        logging.exception(e)
        end_session()
        print(e)
