import sys
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                               QLabel, QProgressBar, QFrame, QGraphicsDropShadowEffect)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor

class Loading_Window(QMainWindow):
    def __init__(self):
        super().__init__()
        
        # 1. Window Setup
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(600, 400)
        
        # 2. Main Container
        self.container = QFrame(self)
        self.container.setGeometry(10, 10, 580, 380)
        self.container.setStyleSheet("""
            QFrame {
                background-color: #1B211A;
                border-radius: 20px;
                border: 2px solid #628141;
            }
        """)
        
        # Shadow
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 150))
        self.container.setGraphicsEffect(shadow)
        
        # 3. Layout
        layout = QVBoxLayout(self.container)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(50, 50, 50, 50)
        layout.setSpacing(20)
        
        # 4. Text Labels
        self.lbl_title = QLabel("SMART TRAFFIC LIGHT SYSTEM")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_title.setStyleSheet("""
            color: #EBD5AB;
            font-size: 20px;
            font-weight: bold;
            font-family: Segoe UI;
            letter-spacing: 2px;
            border: none;
        """)
        layout.addWidget(self.lbl_title)
        
        self.lbl_subtitle = QLabel("SYSTEM INITIALIZATION")
        self.lbl_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_subtitle.setStyleSheet("color: #628141; font-size: 14px; letter-spacing: 5px; border: none; font-weight: bold;")
        layout.addWidget(self.lbl_subtitle)
        
        layout.addSpacing(30)
        
        self.lbl_status = QLabel("Starting Interface...")
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_status.setStyleSheet("color: #FFFFFF; font-size: 12px; border: none;")
        layout.addWidget(self.lbl_status)
        
        # 5. Progress Bar
        self.progress = QProgressBar()
        self.progress.setFixedHeight(10)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet("""
            QProgressBar {
                background-color: #2b2b3d;
                border-radius: 5px;
                border: none;
            }
            QProgressBar::chunk {
                background-color: #628141;
                border-radius: 5px;
            }
        """)
        layout.addWidget(self.progress)
        
        # --- LOGIC UPDATES ---
        self.counter = 0
        self.dashboard = None # Placeholder
        
        # Start the UI update timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.progress_function)
        self.timer.start(35) # Updates UI every 35ms

        # CRITICAL FIX: Delay the heavy import by 100ms
        # This allows the Loading Window to render FIRST, avoiding the freeze.
        QTimer.singleShot(100, self.load_heavy_resources)

    def load_heavy_resources(self):
        """This runs AFTER the window is visible to the user."""
        self.lbl_status.setText("Loading AI Models (This may take a moment)...")
        # We import here so it doesn't block the initial window show
        from dashboard_window import Dashboard_Window
        self.dashboard = Dashboard_Window()

    def progress_function(self):
        self.counter += 1
        self.progress.setValue(self.counter)
        
        # Visual feedback text
        if self.counter == 10:
            self.lbl_status.setText("Connecting to Database...")
        elif self.counter == 30:
            self.lbl_status.setText("Initializing Neural Network (YOLOv8)...")
        elif self.counter == 60:
            self.lbl_status.setText("Starting Camera Feed...")
        elif self.counter == 85:
            self.lbl_status.setText("Optimizing Graphics...")
        elif self.counter >= 100:
            self.timer.stop()
            self.show_dashboard()

    def show_dashboard(self):
        if self.dashboard:
            self.dashboard.show()
            self.close()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Loading_Window()
    window.show()
    sys.exit(app.exec())