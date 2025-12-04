import sys
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QFrame, QGraphicsBlurEffect, QGraphicsDropShadowEffect,
                             QSizePolicy, QMessageBox)
from PyQt5.QtCore import Qt, pyqtSignal, QSize, QPropertyAnimation, QEasingCurve
from PyQt5.QtGui import QPixmap, QPainter, QIcon, QColor, QFont

# IMPORT THE MAIN WINDOW AND AUTH FUNCTION FROM MAIN.PY
# Ensure main.py is in the same folder and DB_CONFIG is set correctly there.
from main import PathshalaMainWindow, verify_user_credentials

class PathshalaLoginWindow(QMainWindow):
    # Signal to let the main loop know login succeeded
    login_successful = pyqtSignal(dict) 

    def __init__(self):
        super().__init__()
        # Set default background image path (Change this to your actual image)
        self.background_image_path = "background.jpg" 
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("Pathshala - Login")
        self.resize(1000, 700)
        
        # Main Central Widget
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        
        # Main Layout
        self.layout = QVBoxLayout(self.central_widget)
        self.layout.setAlignment(Qt.AlignCenter)
        
        # ----------------------------------------------
        # THE GLASS LOGIN CARD
        # ----------------------------------------------
        self.login_card = QFrame()
        self.login_card.setFixedSize(400, 550)
        self.login_card.setObjectName("LoginCard")
        
        # Blur Effect for the Glass look
        blur_effect = QGraphicsBlurEffect()
        blur_effect.setBlurRadius(20)
        # Note: We apply blur to a background container usually, but for simple glass 
        # over an image, we use semi-transparent styles. 
        # Here we add a shadow for depth.
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(30)
        shadow.setColor(QColor(0, 0, 0, 80))
        shadow.setOffset(0, 10)
        self.login_card.setGraphicsEffect(shadow)
        
        # Layout inside the card
        card_layout = QVBoxLayout(self.login_card)
        card_layout.setContentsMargins(40, 40, 40, 40)
        card_layout.setSpacing(20)
        
        # 1. Logo / Title
        title_label = QLabel("PATHSHALA")
        title_label.setObjectName("mainTitle")
        title_label.setAlignment(Qt.AlignCenter)
        
        tagline_label = QLabel("School Management System")
        tagline_label.setObjectName("tagline")
        tagline_label.setAlignment(Qt.AlignCenter)
        
        card_layout.addWidget(title_label)
        card_layout.addWidget(tagline_label)
        card_layout.addSpacing(20)
        
        # 2. Email Input
        email_label = QLabel("Email / Username")
        email_label.setObjectName("fieldLabel")
        self.email_input = QLineEdit()
        self.email_input.setObjectName("glassInput")
        self.email_input.setPlaceholderText("Enter your credentials")
        card_layout.addWidget(email_label)
        card_layout.addWidget(self.email_input)
        
        # 3. Password Input
        pwd_label = QLabel("Password")
        pwd_label.setObjectName("fieldLabel")
        self.pwd_input = QLineEdit()
        self.pwd_input.setObjectName("glassInput")
        self.pwd_input.setPlaceholderText("Enter your password")
        self.pwd_input.setEchoMode(QLineEdit.Password)
        self.pwd_input.returnPressed.connect(self.handle_login) # Allow Enter key to login
        card_layout.addWidget(pwd_label)
        card_layout.addWidget(self.pwd_input)
        
        card_layout.addSpacing(20)
        
        # 4. Login Button
        self.login_btn = QPushButton("LOGIN")
        self.login_btn.setObjectName("glassButton")
        self.login_btn.setCursor(Qt.PointingHandCursor)
        self.login_btn.clicked.connect(self.handle_login)
        card_layout.addWidget(self.login_btn)
        
        # 5. Error Label (Hidden by default)
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #ff6b6b; font-weight: bold; font-size: 13px;")
        self.error_label.setAlignment(Qt.AlignCenter)
        card_layout.addWidget(self.error_label)
        
        card_layout.addStretch()
        
        # Add card to main layout
        self.layout.addWidget(self.login_card)
        
        # ----------------------------------------------
        # STYLESHEET (The Visual Magic)
        # ----------------------------------------------
        self.apply_stylesheet()

    def apply_stylesheet(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #333; 
            }
            #LoginCard {
                background-color: rgba(255, 255, 255, 0.15);
                border-radius: 20px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
            #mainTitle {
                font-family: 'Segoe UI', sans-serif;
                font-size: 32px; 
                font-weight: bold; 
                color: #fff; 
                letter-spacing: 2px;
            }
            #tagline { 
                font-family: 'Segoe UI', sans-serif;
                font-size: 14px; 
                color: #ddd; 
                margin-bottom: 10px; 
            }
            #fieldLabel { 
                font-family: 'Segoe UI', sans-serif;
                font-size: 14px; 
                color: #eee; 
                font-weight: 600;
            }
            #glassInput { 
                background: transparent; 
                border: none; 
                border-bottom: 2px solid rgba(255,255,255,0.3); 
                padding: 8px 0; 
                font-size: 16px; 
                color: #fff; 
            }
            #glassInput:focus { 
                border-bottom: 2px solid #a29bfe; 
            }
            #glassButton { 
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #6c5ce7, stop:1 #a29bfe); 
                border-radius: 25px; 
                padding: 12px; 
                font-size: 16px; 
                font-weight: bold; 
                color:#fff; 
                border: none;
            }
            #glassButton:hover { 
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #5f27cd, stop:1 #8e2de2); 
            }
            #glassButton:pressed {
                padding-top: 14px;
                padding-left: 14px;
            }
        """)

    def paintEvent(self, event):
        """
        Draws the background image scaled to cover the whole window.
        """
        painter = QPainter(self)
        try:
            pixmap = QPixmap(self.background_image_path)
            if not pixmap.isNull():
                # Scale the image to fill the window (Aspect Ratio Mode: KeepAspectRatioByExpanding)
                scaled_pixmap = pixmap.scaled(self.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                
                # Calculate center position
                x = (self.width() - scaled_pixmap.width()) // 2
                y = (self.height() - scaled_pixmap.height()) // 2
                
                painter.drawPixmap(x, y, scaled_pixmap)
            else:
                # Fallback gradient if image not found
                grad = QColor(44, 62, 80)
                painter.fillRect(self.rect(), grad)
        except Exception:
            pass

    def handle_login(self):
        email = self.email_input.text().strip()
        password = self.pwd_input.text().strip()
        
        if not email or not password:
            self.error_label.setText("Please enter both email and password")
            return

        self.login_btn.setText("Verifying...")
        self.login_btn.setEnabled(False)
        QApplication.processEvents() # Force UI update

        try:
            # CALL THE REAL DATABASE FUNCTION FROM MAIN.PY
            user = verify_user_credentials(email, password)
            
            if user:
                self.error_label.setText("Login Successful!")
                self.login_successful.emit(user)
            else:
                self.error_label.setText("Invalid Email or Password")
                self.login_btn.setText("LOGIN")
                self.login_btn.setEnabled(True)
        except Exception as e:
            self.error_label.setText("Database Connection Error")
            print(f"Login Error: {e}")
            self.login_btn.setText("LOGIN")
            self.login_btn.setEnabled(True)

def main():
    app = QApplication(sys.argv)
    
    # 1. Initialize Login Window
    login_window = PathshalaLoginWindow()
    
    # 2. Define what happens on successful login
    def on_success(user_data):
        login_window.close()
        # Initialize Main Window with the logged-in user data
        app.main_window = PathshalaMainWindow(user_data)
        app.main_window.show()
    
    # 3. Connect signal
    login_window.login_successful.connect(on_success)
    
    # 4. Show Login
    login_window.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()