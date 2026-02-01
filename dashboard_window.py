import sys
import cv2
import time
import numpy as np
from ultralytics import YOLO
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QLabel, QPushButton, QFrame, QSizePolicy, QGraphicsDropShadowEffect)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPixmap

# ================= CONFIGURATION =================
MODEL_NAME = 'best.pt'       # Ensure this file is in your project folder
CONFIDENCE = 0.5            
ZONE_SIZE = 500             
ALERT_FLASH_SPEED = 0.5    

# Colors (BGR Format for OpenCV)
COLOR_NEON_GREEN = (57, 255, 20)
COLOR_RED = (0, 0, 255)
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK_TRANSPARENT = (0, 0, 0)
# =================================================

def draw_transparent_rect(img, x, y, w, h, color, alpha=0.5):
    """Helper function to draw semi-transparent rectangles"""
    img_h, img_w, _ = img.shape
    x = max(0, x)
    y = max(0, y)
    w = min(w, img_w - x)
    h = min(h, img_h - y)
    if w <= 0 or h <= 0: return

    sub_img = img[y:y+h, x:x+w]
    white_rect = np.ones(sub_img.shape, dtype=np.uint8) * 0
    white_rect[:] = color
    res = cv2.addWeighted(sub_img, 1 - alpha, white_rect, alpha, 1.0)
    img[y:y+h, x:x+w] = res

class DetectionThread(QThread):
    # Signals to update the GUI
    change_pixmap_signal = Signal(QImage)
    count_signal = Signal(int)

    def __init__(self):
        super().__init__()
        self._run_flag = True

    def run(self):
        print(f"[INFO] Loading {MODEL_NAME}...")
        try:
            model = YOLO(MODEL_NAME)
        except Exception as e:
            print(f"[ERROR] Could not find '{MODEL_NAME}'. Using 'yolov8n.pt' as fallback.")
            model = YOLO("yolov8n.pt")

        # Open Camera
        cap = cv2.VideoCapture(0)
        # Set to HD resolution
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280) 
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        if not cap.isOpened():
            print("[ERROR] Camera not found.")
            return

        font = cv2.FONT_HERSHEY_SIMPLEX

        while self._run_flag:
            ret, frame = cap.read()
            if not ret: 
                break

            height, width, _ = frame.shape
            
            # Define the Zone Coordinates
            x1_zone = (width // 2) - (ZONE_SIZE // 2)
            y1_zone = (height // 2) - (ZONE_SIZE // 2)
            x2_zone = (width // 2) + (ZONE_SIZE // 2)
            y2_zone = (height // 2) + (ZONE_SIZE // 2)

            # Run Detection
            results = model(frame, verbose=False)[0]

            current_count = 0
            emergency_detected = False

            for box in results.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                conf = float(box.conf[0])
                cls = int(box.cls[0])
                label = model.names[cls].upper()

                # Check if object is inside the zone
                obj_center_x = (x1 + x2) // 2
                obj_center_y = (y1 + y2) // 2
                in_zone = (x1_zone < obj_center_x < x2_zone) and (y1_zone < obj_center_y < y2_zone)

                if in_zone and conf > CONFIDENCE:
                    current_count += 1
                    
                    # Emergency Logic
                    if "EMERGENCY" in label or "AMBULANCE" in label or "FIRE" in label:
                        emergency_detected = True
                        box_color = COLOR_RED
                    else:
                        box_color = COLOR_NEON_GREEN

                    # Draw Bounding Box
                    cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
                    (w_text, h_text), _ = cv2.getTextSize(label, font, 0.6, 1)
                    cv2.rectangle(frame, (x1, y1 - 20), (x1 + w_text, y1), box_color, -1)
                    cv2.putText(frame, label, (x1, y1 - 5), font, 0.6, (0,0,0), 1, cv2.LINE_AA)

            # --- DRAW UI OVERLAYS ON VIDEO ---
            
            # 1. Info Box (Top Left)
            draw_transparent_rect(frame, 20, 20, 260, 90, COLOR_BLACK_TRANSPARENT, alpha=0.6)
            cv2.putText(frame, "VEHICLES IN ZONE", (35, 50), font, 0.6, (200, 200, 200), 1, cv2.LINE_AA)
            cv2.putText(frame, f"{current_count:02d}", (35, 95), font, 1.5, COLOR_NEON_GREEN, 2, cv2.LINE_AA)

            # 2. Zone Box (Center)
            zone_color = COLOR_NEON_GREEN if current_count > 0 else (100, 100, 100)
            zone_thickness = 4 if current_count > 0 else 2
            
            if current_count > 0:
                draw_transparent_rect(frame, x1_zone, y1_zone, ZONE_SIZE, ZONE_SIZE, COLOR_NEON_GREEN, alpha=0.1)

            cv2.rectangle(frame, (x1_zone, y1_zone), (x2_zone, y2_zone), zone_color, zone_thickness)
            cv2.putText(frame, " SCANNING ZONE ", (x1_zone + 10, y1_zone - 10), font, 0.6, zone_color, 1, cv2.LINE_AA)

            # 3. Emergency Flash Alert
            if emergency_detected:
                if int(time.time() / ALERT_FLASH_SPEED) % 2 == 0:
                    alert_color = COLOR_RED
                    text_color = COLOR_WHITE
                else:
                    alert_color = COLOR_WHITE
                    text_color = COLOR_RED

                text = "!!! EMERGENCY VEHICLE DETECTED !!!"
                (text_w, text_h), _ = cv2.getTextSize(text, font, 1.0, 2)
                text_x = (width // 2) - (text_w // 2)
                text_y = y2_zone + 60
                
                draw_transparent_rect(frame, text_x - 20, text_y - text_h - 20, text_w + 40, text_h + 40, alert_color, alpha=0.8)
                cv2.putText(frame, text, (text_x, text_y), font, 1.0, text_color, 2, cv2.LINE_AA)

            # --- EMIT SIGNALS TO GUI ---
            self.count_signal.emit(current_count)

            # Convert to QImage
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            
            self.change_pixmap_signal.emit(qt_image)

        cap.release()

    def stop(self):
        self._run_flag = False
        self.wait()

class Dashboard_Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Traffic - Dashboard")
        self.resize(1200, 800)
        
        # 1. Main Container
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Colors
        self.col_dark = "#1B211A"
        self.col_green = "#628141"
        self.col_beige = "#EBD5AB"

        # Build UI
        self.setup_header()
        self.setup_body()

        # START DETECTION THREAD
        self.thread = DetectionThread()
        self.thread.change_pixmap_signal.connect(self.update_image)
        self.thread.count_signal.connect(self.update_count)
        self.thread.start()

    def setup_header(self):
        self.header_frame = QFrame()
        self.header_frame.setFixedHeight(70)
        self.header_frame.setStyleSheet(f"background-color: {self.col_green}; border: none;")
        
        header_layout = QHBoxLayout(self.header_frame)
        header_layout.setContentsMargins(20, 0, 20, 0)

        title = QLabel("SMART TRAFFIC MANAGEMENT SYSTEM")
        title.setStyleSheet(f"color: white; font-size: 20px; font-weight: bold; font-family: Segoe UI;")
        
        header_layout.addWidget(title)
        header_layout.addStretch()

        profile_circle = QLabel()
        profile_circle.setFixedSize(40, 40)
        profile_circle.setStyleSheet(f"background-color: white; border-radius: 20px;")
        
        admin_label = QLabel("Admin")
        admin_label.setStyleSheet(f"color: white; font-size: 16px; font-weight: bold; margin-left: 10px;")

        header_layout.addWidget(profile_circle)
        header_layout.addWidget(admin_label)
        self.main_layout.addWidget(self.header_frame)

    def setup_body(self):
        body_frame = QWidget()
        body_layout = QHBoxLayout(body_frame)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        # SIDEBAR
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(250)
        self.sidebar.setStyleSheet(f"background-color: {self.col_dark};")
        
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 20)
        sidebar_layout.setSpacing(10)

        lbl_panel = QLabel("   Admin Panel")
        lbl_panel.setFixedHeight(60)
        lbl_panel.setStyleSheet(f"color: {self.col_beige}; font-size: 18px; font-weight: bold; border-bottom: 2px solid {self.col_green};")
        sidebar_layout.addWidget(lbl_panel)

        self.btn_status = self.create_sidebar_btn("Status", active=True)
        self.btn_tools = self.create_sidebar_btn("System Tool")
        self.btn_account = self.create_sidebar_btn("Account")
        
        sidebar_layout.addWidget(self.btn_status)
        sidebar_layout.addWidget(self.btn_tools)
        sidebar_layout.addWidget(self.btn_account)
        sidebar_layout.addStretch()

        self.btn_logout = self.create_sidebar_btn("Log Out")
        self.btn_logout.clicked.connect(self.logout)
        sidebar_layout.addWidget(self.btn_logout)

        # CONTENT
        content_area = QWidget()
        content_area.setStyleSheet("background-color: #F5F5F5;")
        content_layout = QVBoxLayout(content_area)
        content_layout.setContentsMargins(30, 30, 30, 30)
        content_layout.setSpacing(20)

        self.card = QFrame()
        self.card.setStyleSheet("QFrame { background-color: white; border-radius: 15px; }")
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 30))
        shadow.setYOffset(5)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(20, 20, 20, 20)
        card_layout.setSpacing(15)

        lbl_cam = QLabel("Camera")
        lbl_cam.setStyleSheet(f"color: {self.col_dark}; font-size: 18px; font-weight: bold;")
        card_layout.addWidget(lbl_cam)

        # Camera View
        self.camera_view = QLabel()
        self.camera_view.setStyleSheet("background-color: #D3D3D3; border-radius: 10px;")
        self.camera_view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # Ensure image scales to fill the box while keeping aspect ratio
        self.camera_view.setScaledContents(True) 
        card_layout.addWidget(self.camera_view)

        # Stats Row
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(20)

        self.lbl_vehicles = QLabel("Vehicles Detected: 0")
        self.lbl_vehicles.setFixedHeight(50)
        self.lbl_vehicles.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_vehicles.setStyleSheet(f"background-color: {self.col_dark}; color: white; font-size: 14px; font-weight: bold; border-radius: 8px;")

        self.btn_emergency = QPushButton("Emergency Override: OFF")
        self.btn_emergency.setFixedHeight(50)
        self.btn_emergency.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_emergency.setStyleSheet(f"""
            QPushButton {{ background-color: {self.col_dark}; color: white; font-size: 14px; font-weight: bold; border-radius: 8px; }}
            QPushButton:hover {{ background-color: {self.col_green}; }}
        """)

        stats_layout.addWidget(self.lbl_vehicles)
        stats_layout.addWidget(self.btn_emergency)
        card_layout.addLayout(stats_layout)

        content_layout.addWidget(self.card)
        body_layout.addWidget(self.sidebar)
        body_layout.addWidget(content_area)
        self.main_layout.addWidget(body_frame)

    def create_sidebar_btn(self, text, active=False):
        btn = QPushButton(f"  {text}")
        btn.setFixedHeight(50)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                color: {self.col_beige};
                background-color: {'#628141' if active else 'transparent'};
                text-align: left;
                padding-left: 20px;
                font-size: 14px;
                font-weight: 600;
                border: none;
                border-left: 5px solid {'#EBD5AB' if active else 'transparent'};
            }}
            QPushButton:hover {{ background-color: {self.col_green}; }}
        """)
        return btn

    def update_image(self, qt_image):
        # Scale the image to fit the label (keeping aspect ratio looks better)
        # We use KeepAspectRatioByExpanding to fill the box without black bars, 
        # or KeepAspectRatio to see the whole frame.
        scaled_pixmap = QPixmap.fromImage(qt_image).scaled(
            self.camera_view.size(), 
            Qt.AspectRatioMode.KeepAspectRatio, 
            Qt.TransformationMode.SmoothTransformation
        )
        self.camera_view.setPixmap(scaled_pixmap)

    def update_count(self, count):
        self.lbl_vehicles.setText(f"Vehicles Detected: {count}")

    def logout(self):
        from authentication_window import Authentication_Window
        self.auth_window = Authentication_Window()
        self.auth_window.show()
        self.close()

    def closeEvent(self, event):
        self.thread.stop()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Dashboard_Window()
    window.show()
    sys.exit(app.exec())