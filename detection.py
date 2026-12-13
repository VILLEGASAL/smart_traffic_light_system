import cv2
import numpy as np
from ultralytics import YOLO
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

# ================= CONFIGURATION =================
MODEL_NAME = 'best_ncnn_model'  # Folder containing model.ncnn.bin
CONFIDENCE = 0.45            

# COCO Class IDs: 2=Car, 3=Motorcycle, 5=Bus, 7=Truck
VEHICLE_CLASSES = [2, 3, 5, 7] 

# ⚠️ EMERGENCY SETTINGS
# Set this to your custom trained ID. 
# For testing with standard YOLO, we use 7 (Truck) to simulate an ambulance.
EMERGENCY_CLASS_ID = 7  

# Colors (BGR)
COLOR_NEON_GREEN = (57, 255, 20)
COLOR_RED = (0, 0, 255)
COLOR_BLACK_TRANSPARENT = (0, 0, 0)
BBOX_COLORS = [
    (164,120,87), (68,148,228), (93,97,209), (178,182,133), (88,159,106)
]
# =================================================

def draw_transparent_rect(img, x, y, w, h, color, alpha=0.5):
    """Helper: Draws semi-transparent rectangle on frame"""
    img_h, img_w, _ = img.shape
    x, y = max(0, x), max(0, y)
    w, h = min(w, img_w - x), min(h, img_h - y)
    if w <= 0 or h <= 0: return

    sub_img = img[y:y+h, x:x+w]
    white_rect = np.ones(sub_img.shape, dtype=np.uint8) * 0
    white_rect[:] = color
    res = cv2.addWeighted(sub_img, 1 - alpha, white_rect, alpha, 1.0)
    img[y:y+h, x:x+w] = res

class DetectionThread(QThread):
    # Signals to send data back to the GUI
    change_pixmap_signal = Signal(QImage)
    count_signal = Signal(int)
    emergency_signal = Signal(bool)

    def __init__(self):
        super().__init__()
        self._run_flag = True

    def run(self):
        print(f"[INFO] Loading NCNN Model: {MODEL_NAME}...")
        try:
            # Load NCNN model
            model = YOLO(MODEL_NAME, task='detect') 
            print(f"[SUCCESS] Loaded {MODEL_NAME}")
        except Exception as e:
            print(f"[ERROR] Could not load '{MODEL_NAME}'. Error: {e}")
            return

        # Open Standard Webcam (Index 0)
        cap = cv2.VideoCapture(0)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        if not cap.isOpened():
            print("[ERROR] Could not open Webcam.")
            return

        font = cv2.FONT_HERSHEY_SIMPLEX

        while self._run_flag:
            ret, frame = cap.read()
            if not ret:
                break

            HEIGHT, WIDTH, _ = frame.shape

            # Define Detection Zone (Center)
            zone_size = 400 
            x1_zone = (WIDTH // 2) - (zone_size // 2)
            y1_zone = (HEIGHT // 2) - (zone_size // 2)
            x2_zone = (WIDTH // 2) + (zone_size // 2)
            y2_zone = (HEIGHT // 2) + (zone_size // 2)

            # --- INFERENCE ---
            # Filter classes to speed up NCNN
            search_classes = VEHICLE_CLASSES + [EMERGENCY_CLASS_ID]
            results = model(frame, verbose=False, conf=CONFIDENCE, classes=search_classes)[0]
            
            current_count = 0
            emergency_detected = False

            for box in results.boxes:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cls = int(box.cls[0])
                
                # Check Center Point
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                in_zone = (x1_zone < cx < x2_zone) and (y1_zone < cy < y2_zone)

                if in_zone:
                    current_count += 1
                    
                    if cls == EMERGENCY_CLASS_ID:
                        emergency_detected = True
                        label = "EMERGENCY"
                        color = COLOR_RED
                        thick = 4
                    else:
                        label = model.names[cls] if model.names else str(cls)
                        color = BBOX_COLORS[cls % len(BBOX_COLORS)]
                        thick = 2

                    # Draw Box & Label
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thick)
                    (w_t, h_t), _ = cv2.getTextSize(label, font, 0.5, 1)
                    cv2.rectangle(frame, (x1, y1 - 20), (x1 + w_t, y1), color, -1)
                    cv2.putText(frame, label, (x1, y1 - 5), font, 0.5, (255,255,255), 1, cv2.LINE_AA)

            # --- OVERLAYS ---
            # Zone Box
            zone_col = COLOR_RED if emergency_detected else (COLOR_NEON_GREEN if current_count > 0 else (100,100,100))
            cv2.rectangle(frame, (x1_zone, y1_zone), (x2_zone, y2_zone), zone_col, 2)
            
            # Info Box
            draw_transparent_rect(frame, 10, 10, 160, 60, COLOR_BLACK_TRANSPARENT, alpha=0.6)
            cv2.putText(frame, f"VEHICLES: {current_count}", (20, 50), font, 0.7, COLOR_NEON_GREEN, 2)

            # Visual Alert on Video
            if emergency_detected:
                cv2.putText(frame, "!!! EMERGENCY !!!", (WIDTH//2 - 120, 50), font, 1.0, COLOR_RED, 3)

            # --- EMIT SIGNALS ---
            self.count_signal.emit(current_count)
            self.emergency_signal.emit(emergency_detected)

            # Convert to Qt Image
            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            qt_image = QImage(rgb_image.data, w, h, ch * w, QImage.Format.Format_RGB888)
            self.change_pixmap_signal.emit(qt_image)

        cap.release()

    def stop(self):
        self._run_flag = False
        self.wait()