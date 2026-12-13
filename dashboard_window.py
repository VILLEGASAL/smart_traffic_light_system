import sys
import cv2
import time
import numpy as np

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel,
    QVBoxLayout, QHBoxLayout, QPushButton,
    QFrame, QLCDNumber
)
from PySide6.QtGui import QImage, QPixmap, QFont
from PySide6.QtCore import Qt, QThread, Signal, Slot

from ultralytics import YOLO

# =====================================================
# CONFIGURATION
# =====================================================
MODEL_PATH = "yolo11n_ncnn_model"
CAMERA_INDEX = 0

INPUT_W, INPUT_H = 640, 384   # resize before inference

# COCO IDs
VEHICLE_CLASSES = [2, 3, 5, 7]       # car, motorcycle, bus, truck
EMERGENCY_CLASSES = [5]              # simulated emergency (bus)

# =====================================================
# DETECTION THREAD
# =====================================================
class DetectionThread(QThread):
    frame_signal = Signal(np.ndarray)
    count_signal = Signal(int)
    emergency_signal = Signal(bool)

    def __init__(self):
        super().__init__()
        self.running = True

    def run(self):
        print("[INFO] Loading YOLO NCNN model...")
        model = YOLO(MODEL_PATH)
        cap = cv2.VideoCapture(CAMERA_INDEX)

        while self.running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.1)
                continue

            h, w, _ = frame.shape

            # -------------------------------------------------
            # RECTANGULAR DETECTION ZONE (ROI)
            # -------------------------------------------------
            roi_x1 = int(w * 0.25)
            roi_y1 = int(h * 0.45)
            roi_x2 = int(w * 0.75)
            roi_y2 = int(h * 0.90)

            # Resize frame for inference
            resized = cv2.resize(frame, (INPUT_W, INPUT_H))
            sx = w / INPUT_W
            sy = h / INPUT_H

            results = model(resized, conf=0.4, verbose=False)

            vehicle_count = 0
            emergency_detected = False

            for box in results[0].boxes:
                class_id = int(box.cls[0])
                if class_id not in VEHICLE_CLASSES:
                    continue

                x1, y1, x2, y2 = box.xyxy[0]

                # Scale back to original frame
                x1 = int(x1 * sx)
                y1 = int(y1 * sy)
                x2 = int(x2 * sx)
                y2 = int(y2 * sy)

                # -------------------------------------------------
                # CHECK: FULLY INSIDE ROI
                # -------------------------------------------------
                fully_inside = (
                    x1 >= roi_x1 and
                    y1 >= roi_y1 and
                    x2 <= roi_x2 and
                    y2 <= roi_y2
                )

                if not fully_inside:
                    continue

                vehicle_count += 1

                # Emergency check
                if class_id in EMERGENCY_CLASSES:
                    emergency_detected = True
                    color = (0, 0, 255)
                    label = "EMERGENCY"
                else:
                    color = (0, 255, 0)
                    label = "VEHICLE"

                # Draw bounding box
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, label, (x1, y1 - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

            # -------------------------------------------------
            # DRAW ROI
            # -------------------------------------------------
            zone_color = (0, 0, 255) if emergency_detected else (0, 255, 0)
            cv2.rectangle(frame, (roi_x1, roi_y1), (roi_x2, roi_y2), zone_color, 2)

            overlay = frame.copy()
            cv2.rectangle(overlay, (roi_x1, roi_y1), (roi_x2, roi_y2), zone_color, -1)
            cv2.addWeighted(overlay, 0.25, frame, 0.75, 0, frame)

            # Emit signals
            self.frame_signal.emit(frame)
            self.count_signal.emit(vehicle_count)
            self.emergency_signal.emit(emergency_detected)

        cap.release()

    def stop(self):
        self.running = False
        self.wait()

# =====================================================
# GUI
# =====================================================
class Dashboard_Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Traffic Light System")
        self.resize(1200, 750)

        main = QWidget()
        self.setCentralWidget(main)
        layout = QHBoxLayout(main)

        # -------------------------
        # VIDEO PANEL
        # -------------------------
        self.video_label = QLabel("Loading Camera...")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setStyleSheet("background:black;color:white;font-size:16px;")
        layout.addWidget(self.video_label, 3)

        # -------------------------
        # CONTROL PANEL
        # -------------------------
        panel = QFrame()
        panel.setStyleSheet("background:#f4f4f4;border-left:2px solid #ccc;")
        vbox = QVBoxLayout(panel)

        title = QLabel("Traffic Dashboard")
        title.setFont(QFont("Arial", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        vbox.addWidget(title)

        vbox.addSpacing(20)

        lbl = QLabel("Vehicles in Detection Zone")
        lbl.setFont(QFont("Arial", 14))
        vbox.addWidget(lbl)

        self.lcd = QLCDNumber()
        self.lcd.setDigitCount(3)
        self.lcd.setMinimumHeight(80)
        vbox.addWidget(self.lcd)

        vbox.addSpacing(30)

        self.alert = QLabel("NO EMERGENCY")
        self.alert.setAlignment(Qt.AlignCenter)
        self.alert.setFont(QFont("Arial", 16, QFont.Bold))
        self.alert.setStyleSheet(
            "background:green;color:white;padding:15px;border-radius:10px;"
        )
        vbox.addWidget(self.alert)

        vbox.addStretch()

        btn = QPushButton("STOP SYSTEM")
        btn.setMinimumHeight(50)
        btn.setStyleSheet("background:#dc3545;color:white;font-weight:bold;")
        btn.clicked.connect(self.close)
        vbox.addWidget(btn)

        layout.addWidget(panel, 1)

        # -------------------------
        # THREAD
        # -------------------------
        self.thread = DetectionThread()
        self.thread.frame_signal.connect(self.update_frame)
        self.thread.count_signal.connect(self.lcd.display)
        self.thread.emergency_signal.connect(self.update_alert)
        self.thread.start()

    @Slot(np.ndarray)
    def update_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        pix = QPixmap.fromImage(img).scaled(
            self.video_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.video_label.setPixmap(pix)

    @Slot(bool)
    def update_alert(self, emergency):
        if emergency:
            self.alert.setText("EMERGENCY\nDETECTED")
            self.alert.setStyleSheet(
                "background:red;color:white;padding:15px;"
                "border-radius:10px;border:3px solid yellow;"
            )
        else:
            self.alert.setText("NO EMERGENCY")
            self.alert.setStyleSheet(
                "background:green;color:white;padding:15px;border-radius:10px;"
            )

    def closeEvent(self, event):
        self.thread.stop()
        event.accept()

# =====================================================
# RUN
# =====================================================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = Dashboard_Window()
    win.show()
    sys.exit(app.exec())
