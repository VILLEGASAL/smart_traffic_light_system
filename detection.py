import cv2
import time
import numpy as np
from ultralytics import YOLO
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QImage

# ================= CONFIGURATION =================
MODEL_NAME = 'best.pt'      
CONFIDENCE = 0.5            
ZONE_SIZE = 500             
ALERT_FLASH_SPEED = 0.5    

# Colors (BGR Format)
COLOR_NEON_GREEN = (57, 255, 20)
COLOR_RED = (0, 0, 255)
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK_TRANSPARENT = (0, 0, 0)
# =================================================

def draw_transparent_rect(img, x, y, w, h, color, alpha=0.5):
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
    change_pixmap_signal = pyqtSignal(QImage)

    def run(self):
        print(f"[INFO] Loading {MODEL_NAME}...")
        try:
            model = YOLO(MODEL_NAME)
        except:
            print(f"[ERROR] Could not find '{MODEL_NAME}'.")
            return

        cap = cv2.VideoCapture(0)
        # Set to HD resolution
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280) 
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        if not cap.isOpened():
            print("[ERROR] Camera not found.")
            return

        font = cv2.FONT_HERSHEY_SIMPLEX

        while True:
            ret, frame = cap.read()
            if not ret: break

            height, width, _ = frame.shape
            
            x1_zone = (width // 2) - (ZONE_SIZE // 2)
            y1_zone = (height // 2) - (ZONE_SIZE // 2)
            x2_zone = (width // 2) + (ZONE_SIZE // 2)
            y2_zone = (height // 2) + (ZONE_SIZE // 2)

            results = model(frame, verbose=False)[0]

            current_count = 0
            emergency_detected = False

            for box in results.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                conf = float(box.conf[0])
                cls = int(box.cls[0])
                label = model.names[cls].upper()

                obj_center_x = (x1 + x2) // 2
                obj_center_y = (y1 + y2) // 2
                in_zone = (x1_zone < obj_center_x < x2_zone) and (y1_zone < obj_center_y < y2_zone)

                if in_zone and conf > CONFIDENCE:
                    current_count += 1
                    if "EMEGENCY" in label or "EMERGENCY" in label:
                        emergency_detected = True
                        box_color = COLOR_RED
                    else:
                        box_color = COLOR_NEON_GREEN

                    cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
                    (w, h), _ = cv2.getTextSize(label, font, 0.6, 1)
                    cv2.rectangle(frame, (x1, y1 - 20), (x1 + w, y1), box_color, -1)
                    cv2.putText(frame, label, (x1, y1 - 5), font, 0.6, (0,0,0), 1, cv2.LINE_AA)

            draw_transparent_rect(frame, 20, 20, 260, 90, COLOR_BLACK_TRANSPARENT, alpha=0.6)
            cv2.putText(frame, "VEHICLES IN ZONE", (35, 50), font, 0.6, (200, 200, 200), 1, cv2.LINE_AA)
            cv2.putText(frame, f"{current_count:02d}", (35, 95), font, 1.5, COLOR_NEON_GREEN, 2, cv2.LINE_AA)

            zone_color = COLOR_NEON_GREEN if current_count > 0 else (100, 100, 100)
            zone_thickness = 4 if current_count > 0 else 2
            
            if current_count > 0:
                draw_transparent_rect(frame, x1_zone, y1_zone, ZONE_SIZE, ZONE_SIZE, COLOR_NEON_GREEN, alpha=0.1)

            cv2.rectangle(frame, (x1_zone, y1_zone), (x2_zone, y2_zone), zone_color, zone_thickness)
            cv2.putText(frame, " SCANNING ZONE ", (x1_zone + 10, y1_zone - 10), font, 0.6, zone_color, 1, cv2.LINE_AA)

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

            # --- PREPARE FOR PYQT ---
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            
            # Send raw HD image (Do NOT scale here, we scale in GUI for full screen)
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
            self.change_pixmap_signal.emit(qt_image)

        cap.release()