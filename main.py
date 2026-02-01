import sys
from PySide6.QtWidgets import QApplication
from authentication_window import Authentication_Window

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # We strictly load the Auth Window first
    # The other windows (Dashboard, Recovery, etc.) are only loaded 
    # INSIDE the Authentication_Window logic upon successful login.
    window = Authentication_Window()
    window.show()
    
    sys.exit(app.exec())