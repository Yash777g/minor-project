import sys
import hashlib
from datetime import datetime, date
import mysql.connector
from mysql.connector import Error
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QListWidget, 
                             QStackedWidget, QFrame, QComboBox, QLineEdit,
                             QTableWidget, QTableWidgetItem, QHeaderView,
                             QRadioButton, QButtonGroup, QCalendarWidget, QGridLayout,
                             QScrollArea, QProgressBar, QTextEdit, QDateEdit,
                             QSpinBox, QMessageBox, QDialog, QDialogButtonBox,
                             QFileDialog, QCheckBox, QFormLayout, QGroupBox, QTabWidget)
from PyQt5.QtCore import Qt, QSize, QDate
from PyQt5.QtGui import QFont, QIcon, QColor

try:
    from textblob import TextBlob
    from sklearn.linear_model import LinearRegression
    import numpy as np
    AI_AVAILABLE = True  # <--- This is the variable your code is looking for!
except ImportError:
    AI_AVAILABLE = False
    print("AI Libraries (textblob, sklearn, numpy) not found. AI features disabled.")

# ============================================
# 1. DATABASE CONFIGURATION
# ============================================
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',           
    'password': 'Yash@123',           # <--- PUT YOUR MYSQL PASSWORD HERE
    'database': 'pathshala_db'
}

# ============================================
# 2. DATABASE CLASS & UTILS
# ============================================
class Database:
    def __init__(self):
        self.config = DB_CONFIG
        self.init_database()
    
    def get_connection(self):
        try:
            conn = mysql.connector.connect(**self.config)
            return conn
        except Error as e:
            print(f"Db Connection Error: {e}")
            return None
    
    def init_database(self):
        # Create DB if not exists
        try:
            temp_conf = self.config.copy()
            dbname = temp_conf.pop('database')
            conn = mysql.connector.connect(**temp_conf)
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {dbname}")
            conn.close()
        except Error:
            pass # DB might already exist
            
        conn = self.get_connection()
        if not conn: return
        cursor = conn.cursor()
        
        # Define Tables
        tables = [
            '''CREATE TABLE IF NOT EXISTS users (id INT AUTO_INCREMENT PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL, password VARCHAR(255) NOT NULL, name VARCHAR(255) NOT NULL, role ENUM('admin', 'teacher', 'student') NOT NULL, phone VARCHAR(20), address TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''',
            '''CREATE TABLE IF NOT EXISTS courses (id INT AUTO_INCREMENT PRIMARY KEY, code VARCHAR(50) UNIQUE NOT NULL, name VARCHAR(255) NOT NULL, description TEXT, teacher_id INT, credits INT, FOREIGN KEY (teacher_id) REFERENCES users(id) ON DELETE SET NULL)''',
            '''CREATE TABLE IF NOT EXISTS enrollments (id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, course_id INT NOT NULL, enrollment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE, UNIQUE KEY unique_enrollment (student_id, course_id))''',
            '''CREATE TABLE IF NOT EXISTS attendance (id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, course_id INT NOT NULL, date DATE NOT NULL, status ENUM('Present', 'Absent', 'Late') NOT NULL, marked_by INT, FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE, UNIQUE KEY unique_attendance (student_id, course_id, date))''',
            '''CREATE TABLE IF NOT EXISTS results (id INT AUTO_INCREMENT PRIMARY KEY, student_id INT NOT NULL, course_id INT NOT NULL, exam_type VARCHAR(100) NOT NULL, marks DECIMAL(5,2) NOT NULL, max_marks DECIMAL(5,2) NOT NULL, grade VARCHAR(5), remarks TEXT, added_by INT, added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE)''',
            '''CREATE TABLE IF NOT EXISTS leave_applications (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, leave_type VARCHAR(50) NOT NULL, start_date DATE NOT NULL, end_date DATE NOT NULL, reason TEXT NOT NULL, status ENUM('Pending', 'Approved', 'Rejected') DEFAULT 'Pending', reviewed_by INT, review_comments TEXT, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)''',
            '''CREATE TABLE IF NOT EXISTS feedback (id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, feedback_type VARCHAR(50) NOT NULL, subject VARCHAR(255) NOT NULL, message TEXT NOT NULL, status ENUM('Pending', 'Reviewed') DEFAULT 'Pending', response TEXT, responded_by INT, submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE)''',
            '''CREATE TABLE IF NOT EXISTS sessions (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(255) NOT NULL, start_date DATE NOT NULL, end_date DATE NOT NULL, is_active TINYINT(1) DEFAULT 0)'''
        ]
        
        for t in tables:
            cursor.execute(t)
            
        # Create Super Admin if no users exist
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            apass = hashlib.sha256("admin".encode()).hexdigest()
            cursor.execute("INSERT INTO users (email, password, name, role) VALUES ('admin', %s, 'Super Admin', 'admin')", (apass,))
            conn.commit()
            print("Admin user created (user: admin, pass: admin)")
            
        conn.close()

db = Database()

def verify_user_credentials(email, password):
    conn = db.get_connection()
    if not conn: return None
    cursor = conn.cursor(dictionary=True)
    h_pass = hashlib.sha256(password.encode()).hexdigest()
    cursor.execute("SELECT id, email, name, role FROM users WHERE email=%s AND password=%s", (email, h_pass))
    u = cursor.fetchone()
    conn.close()
    return u

# ============================================
# 3. DASHBOARD WIDGETS
# ============================================

class DashboardCard(QFrame):
    def __init__(self, title, value, color):
        super().__init__()
        self.setStyleSheet(f"background-color: {color}; color: white; border-radius: 10px;")
        layout = QVBoxLayout(self)
        t_lbl = QLabel(title)
        t_lbl.setFont(QFont("Arial", 14))
        v_lbl = QLabel(str(value))
        v_lbl.setFont(QFont("Arial", 24, QFont.Bold))
        v_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(t_lbl)
        layout.addWidget(v_lbl)

class DashboardSummaryWidget(QWidget):
    def __init__(self, user_data):
        super().__init__()
        self.user = user_data
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Welcome, {user_data['name']} ({user_data['role'].capitalize()})"))
        
        # Summary Cards Layout
        cards_layout = QHBoxLayout()
        self.stats = self.get_stats()
        
        if user_data['role'] == 'admin':
            cards_layout.addWidget(DashboardCard("Total Students", self.stats.get('students', 0), "#3498db"))
            cards_layout.addWidget(DashboardCard("Total Staff", self.stats.get('teachers', 0), "#e67e22"))
            cards_layout.addWidget(DashboardCard("Active Courses", self.stats.get('courses', 0), "#2ecc71"))
        elif user_data['role'] == 'teacher':
             cards_layout.addWidget(DashboardCard("My Courses", self.stats.get('my_courses', 0), "#3498db"))
             cards_layout.addWidget(DashboardCard("My Students", self.stats.get('my_students', 0), "#9b59b6"))
        elif user_data['role'] == 'student':
             cards_layout.addWidget(DashboardCard("My Courses", self.stats.get('enrolled', 0), "#3498db"))
             cards_layout.addWidget(DashboardCard("Attendance %", f"{self.stats.get('att_pct', 0)}%", "#e74c3c"))

        layout.addLayout(cards_layout)
        layout.addStretch()

    def get_stats(self):
        conn = db.get_connection()
        if not conn: return {}
        cur = conn.cursor()
        stats = {}
        
        if self.user['role'] == 'admin':
            cur.execute("SELECT COUNT(*) FROM users WHERE role='student'")
            stats['students'] = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM users WHERE role='teacher'")
            stats['teachers'] = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM courses")
            stats['courses'] = cur.fetchone()[0]
            
        elif self.user['role'] == 'teacher':
            cur.execute("SELECT COUNT(*) FROM courses WHERE teacher_id=%s", (self.user['id'],))
            stats['my_courses'] = cur.fetchone()[0]
            # Approximate unique students
            cur.execute("SELECT COUNT(DISTINCT student_id) FROM enrollments e JOIN courses c ON e.course_id = c.id WHERE c.teacher_id=%s", (self.user['id'],))
            stats['my_students'] = cur.fetchone()[0]
            
        elif self.user['role'] == 'student':
            cur.execute("SELECT COUNT(*) FROM enrollments WHERE student_id=%s", (self.user['id'],))
            stats['enrolled'] = cur.fetchone()[0]
            # Calc attendance %
            cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (self.user['id'],))
            total_days = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (self.user['id'],))
            present_days = cur.fetchone()[0]
            stats['att_pct'] = int((present_days/total_days)*100) if total_days > 0 else 0
            
        conn.close()
        return stats

# ============================================
# 4. MANAGEMENT WIDGETS (Admin)
# ============================================

class UserDialog(QDialog):
    def __init__(self, role, user_data=None, parent=None):
        super().__init__(parent)
        self.role = role
        self.user_data = user_data
        self.setWindowTitle(f"{'Edit' if user_data else 'Add'} {role.capitalize()}")
        self.setMinimumWidth(400)
        
        layout = QFormLayout(self)
        self.name_inp = QLineEdit(user_data[3] if user_data else "")
        self.email_inp = QLineEdit(user_data[1] if user_data else "")
        self.pass_inp = QLineEdit()
        self.pass_inp.setPlaceholderText("Leave blank to keep current" if user_data else "Required")
        self.phone_inp = QLineEdit(user_data[5] if user_data else "")
        
        layout.addRow("Name:", self.name_inp)
        layout.addRow("Email:", self.email_inp)
        layout.addRow("Password:", self.pass_inp)
        layout.addRow("Phone:", self.phone_inp)
        
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.save)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)
        
    def save(self):
        conn = db.get_connection()
        cur = conn.cursor()
        try:
            nm, em, ph = self.name_inp.text(), self.email_inp.text(), self.phone_inp.text()
            if self.user_data: # Update
                if self.pass_inp.text():
                    hp = hashlib.sha256(self.pass_inp.text().encode()).hexdigest()
                    cur.execute("UPDATE users SET name=%s, email=%s, phone=%s, password=%s WHERE id=%s", (nm, em, ph, hp, self.user_data[0]))
                else:
                    cur.execute("UPDATE users SET name=%s, email=%s, phone=%s WHERE id=%s", (nm, em, ph, self.user_data[0]))
            else: # Insert
                hp = hashlib.sha256((self.pass_inp.text() or "123456").encode()).hexdigest()
                cur.execute("INSERT INTO users (email, password, name, role, phone) VALUES (%s, %s, %s, %s, %s)", (em, hp, nm, self.role, ph))
            conn.commit()
            self.accept()
        except Error as e:
            QMessageBox.critical(self, "Error", str(e))
        conn.close()

# ============================================
# UPDATED MANAGE USERS WIDGET (With Import)
# ============================================

# Add these imports at the very top of main.py if not present
import csv
try:
    import pandas as pd
except ImportError:
    pd = None # Handle case where pandas isn't installed

class ManageUsersWidget(QWidget):
    def __init__(self, role):
        super().__init__()
        self.role = role
        layout = QVBoxLayout(self)
        
        # --- Top Control Bar ---
        top_bar = QFrame()
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(0, 0, 0, 0)
        
        title = QLabel(f"Manage {role.capitalize()}s")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        top_layout.addWidget(title)
        
        top_layout.addStretch()
        
        # Import Button
        import_btn = QPushButton("Import CSV/Excel")
        import_btn.setIcon(QIcon("assets/import.png")) # Optional icon
        import_btn.setStyleSheet("background-color: #27ae60; color: white; padding: 6px 12px;")
        import_btn.clicked.connect(self.import_file)
        top_layout.addWidget(import_btn)
        
        # Add Single User Button
        add_btn = QPushButton(f"Add New {role.capitalize()}")
        add_btn.setStyleSheet("background-color: #2980b9; color: white; padding: 6px 12px;")
        add_btn.clicked.connect(self.add_user)
        top_layout.addWidget(add_btn)
        
        layout.addWidget(top_bar)
        
        # --- Helper Text ---
        hint = QLabel("Supported columns for import: 'Name', 'Email', 'Phone', 'Password' (Optional)")
        hint.setStyleSheet("color: gray; font-size: 11px; font-style: italic;")
        layout.addWidget(hint)
        
        # --- Table ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Email", "Phone", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.load_users()

    def load_users(self):
        self.table.setRowCount(0)
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        cur.execute("SELECT id, email, password, name, role, phone FROM users WHERE role=%s", (self.role,))
        self.users = cur.fetchall()
        conn.close()
        
        self.table.setRowCount(len(self.users))
        for i, u in enumerate(self.users):
            self.table.setItem(i, 0, QTableWidgetItem(str(u[0])))
            self.table.setItem(i, 1, QTableWidgetItem(u[3]))
            self.table.setItem(i, 2, QTableWidgetItem(u[1]))
            self.table.setItem(i, 3, QTableWidgetItem(u[5]))
            
            # Action Buttons
            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(0,0,0,0)
            edit = QPushButton("Edit")
            edit.clicked.connect(lambda ch, user=u: self.edit_user(user))
            dele = QPushButton("Delete")
            dele.setStyleSheet("background-color: #e74c3c; color: white;")
            dele.clicked.connect(lambda ch, uid=u[0]: self.delete_user(uid))
            btn_layout.addWidget(edit)
            btn_layout.addWidget(dele)
            self.table.setCellWidget(i, 4, btn_widget)

    def import_file(self):
        # 1. Check dependencies
        if pd is None:
            QMessageBox.critical(self, "Missing Library", "Please install pandas to use this feature.\nRun: pip install pandas openpyxl")
            return

        # 2. Select File
        fname, _ = QFileDialog.getOpenFileName(self, "Open File", "", "Data Files (*.csv *.xlsx *.xls)")
        if not fname:
            return

        try:
            # 3. Read File
            if fname.endswith('.csv'):
                df = pd.read_csv(fname)
            else:
                df = pd.read_excel(fname)
            
            # 4. Standardize Columns (Lowercase & Strip)
            df.columns = [c.strip().lower() for c in df.columns]
            
            required_cols = ['name', 'email']
            if not all(col in df.columns for col in required_cols):
                QMessageBox.warning(self, "Format Error", f"File must contain columns: {required_cols}\nFound: {list(df.columns)}")
                return

            success_count = 0
            skip_count = 0
            
            conn = db.get_connection()
            cur = conn.cursor()
            
            # 5. Iterate and Insert
            for index, row in df.iterrows():
                name = str(row['name'])
                email = str(row['email'])
                phone = str(row.get('phone', '')) # Phone is optional
                
                # Password logic: Use provided or default to '123456'
                raw_pass = str(row.get('password', '123456'))
                if raw_pass == 'nan': raw_pass = '123456'
                hashed_pass = hashlib.sha256(raw_pass.encode()).hexdigest()
                
                try:
                    cur.execute(
                        "INSERT INTO users (email, password, name, role, phone) VALUES (%s, %s, %s, %s, %s)",
                        (email, hashed_pass, name, self.role, phone)
                    )
                    success_count += 1
                except mysql.connector.Error as err:
                    print(f"Skipping {email}: {err}")
                    skip_count += 1
            
            conn.commit()
            conn.close()
            
            QMessageBox.information(self, "Import Summary", f"Successfully Imported: {success_count}\nSkipped (Duplicates): {skip_count}")
            self.load_users()
            
        except Exception as e:
            QMessageBox.critical(self, "Import Error", f"Failed to import file:\n{str(e)}")

    def add_user(self):
        if UserDialog(self.role, parent=self).exec_(): self.load_users()

    def edit_user(self, user):
        if UserDialog(self.role, user, parent=self).exec_(): self.load_users()

    def delete_user(self, uid):
        if QMessageBox.question(self, "Confirm", "Delete this user?") == QMessageBox.Yes:
            conn = db.get_connection()
            conn.cursor().execute("DELETE FROM users WHERE id=%s", (uid,))
            conn.commit()
            conn.close()
            self.load_users()

# Manage Courses / Subjects
class CourseDialog(QDialog):
    def __init__(self, course_data=None, parent=None):
        super().__init__(parent)
        self.course_data = course_data
        self.setWindowTitle("Manage Course")
        self.setMinimumWidth(400)
        
        layout = QFormLayout(self)
        self.code = QLineEdit(course_data[1] if course_data else "")
        self.name = QLineEdit(course_data[2] if course_data else "")
        self.teacher_combo = QComboBox()
        
        # Load Teachers
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, name FROM users WHERE role='teacher'")
        teachers = cur.fetchall()
        conn.close()
        
        self.teacher_combo.addItem("None", None)
        for t in teachers:
            self.teacher_combo.addItem(t[1], t[0])
            if course_data and course_data[4] == t[0]:
                self.teacher_combo.setCurrentText(t[1])
                
        layout.addRow("Code:", self.code)
        layout.addRow("Subject Name:", self.name)
        layout.addRow("Assign Teacher:", self.teacher_combo)
        
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.save)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def save(self):
        conn = db.get_connection()
        cur = conn.cursor()
        tid = self.teacher_combo.currentData()
        try:
            if self.course_data:
                cur.execute("UPDATE courses SET code=%s, name=%s, teacher_id=%s WHERE id=%s", 
                           (self.code.text(), self.name.text(), tid, self.course_data[0]))
            else:
                cur.execute("INSERT INTO courses (code, name, teacher_id) VALUES (%s, %s, %s)",
                           (self.code.text(), self.name.text(), tid))
            conn.commit()
            self.accept()
        except Error as e:
            QMessageBox.critical(self, "Error", str(e))
        conn.close()

class ManageCoursesWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Manage Courses & Subjects"))
        add_btn = QPushButton("Add Course")
        add_btn.clicked.connect(self.add_course)
        top.addWidget(add_btn)
        layout.addLayout(top)
        
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Code", "Name", "Teacher", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.load_courses()
        
    def load_courses(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        cur.execute("SELECT c.id, c.code, c.name, u.name, c.teacher_id FROM courses c LEFT JOIN users u ON c.teacher_id=u.id")
        self.courses = cur.fetchall()
        conn.close()
        
        self.table.setRowCount(len(self.courses))
        for i, c in enumerate(self.courses):
            self.table.setItem(i, 0, QTableWidgetItem(c[1]))
            self.table.setItem(i, 1, QTableWidgetItem(c[2]))
            self.table.setItem(i, 2, QTableWidgetItem(c[3] if c[3] else "Unassigned"))
            
            btn_w = QWidget(); bl = QHBoxLayout(btn_w); bl.setContentsMargins(0,0,0,0)
            edit = QPushButton("Edit"); edit.clicked.connect(lambda ch, x=c: self.edit_course(x))
            dele = QPushButton("Del"); dele.clicked.connect(lambda ch, x=c[0]: self.del_course(x))
            bl.addWidget(edit); bl.addWidget(dele)
            self.table.setCellWidget(i, 3, btn_w)
            
    def add_course(self):
        if CourseDialog(parent=self).exec_(): self.load_courses()
    def edit_course(self, c):
        if CourseDialog(c, parent=self).exec_(): self.load_courses()
    def del_course(self, cid):
        if QMessageBox.question(self, "Confirm", "Delete Course?") == QMessageBox.Yes:
            conn = db.get_connection()
            conn.cursor().execute("DELETE FROM courses WHERE id=%s", (cid,))
            conn.commit()
            conn.close()
            self.load_courses()

# ============================================
# 5. FEATURE WIDGETS (Session, Attendance, etc)
# ============================================

class SessionWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        form = QHBoxLayout()
        self.name_inp = QLineEdit(); self.name_inp.setPlaceholderText("Session Name (e.g. 2024-25)")
        add = QPushButton("Add Session"); add.clicked.connect(self.add)
        form.addWidget(self.name_inp); form.addWidget(add)
        layout.addLayout(form)
        
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Session", "Active", "Action"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.load()
        
    def load(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        cur.execute("SELECT * FROM sessions")
        rows = cur.fetchall()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(r[1]))
            self.table.setItem(i, 1, QTableWidgetItem("Yes" if r[4] else "No"))
            dele = QPushButton("Delete"); dele.clicked.connect(lambda ch, rid=r[0]: self.delete(rid))
            self.table.setCellWidget(i, 2, dele)
        conn.close()
    
    def add(self):
        conn = db.get_connection()
        conn.cursor().execute("INSERT INTO sessions (name, start_date, end_date, is_active) VALUES (%s, NOW(), NOW(), 1)", (self.name_inp.text(),))
        conn.commit(); conn.close(); self.load()
    
    def delete(self, rid):
        conn = db.get_connection()
        conn.cursor().execute("DELETE FROM sessions WHERE id=%s", (rid,))
        conn.commit(); conn.close(); self.load()

class AttendanceWidget(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        layout = QVBoxLayout(self)
        
        ctrl = QHBoxLayout()
        self.course_combo = QComboBox()
        self.course_combo.currentIndexChanged.connect(self.load_data)
        self.date_edit = QDateEdit(QDate.currentDate()); self.date_edit.setCalendarPopup(True)
        self.date_edit.dateChanged.connect(self.load_data)
        
        ctrl.addWidget(QLabel("Course:")); ctrl.addWidget(self.course_combo)
        if user['role'] != 'student':
            ctrl.addWidget(QLabel("Date:")); ctrl.addWidget(self.date_edit)
        layout.addLayout(ctrl)
        
        self.table = QTableWidget()
        layout.addWidget(self.table)
        
        if user['role'] == 'teacher':
            btn = QPushButton("Save Attendance"); btn.clicked.connect(self.save)
            layout.addWidget(btn)
        
        self.load_courses()
        
    def load_courses(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        if self.user['role'] == 'teacher':
            cur.execute("SELECT id, name FROM courses WHERE teacher_id=%s", (self.user['id'],))
        elif self.user['role'] == 'student':
            cur.execute("SELECT c.id, c.name FROM enrollments e JOIN courses c ON e.course_id=c.id WHERE e.student_id=%s", (self.user['id'],))
        else: # Admin
            cur.execute("SELECT id, name FROM courses")
        for r in cur.fetchall(): self.course_combo.addItem(r[1], r[0])
        conn.close(); self.load_data()
        
    def load_data(self):
        cid = self.course_combo.currentData()
        if not cid: return
        conn = db.get_connection()
        cur = conn.cursor()
        
        if self.user['role'] == 'student':
            # View Only
            self.table.setColumnCount(2)
            self.table.setHorizontalHeaderLabels(["Date", "Status"])
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            cur.execute("SELECT date, status FROM attendance WHERE student_id=%s AND course_id=%s ORDER BY date DESC", (self.user['id'], cid))
            rows = cur.fetchall()
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(str(r[0])))
                self.table.setItem(i, 1, QTableWidgetItem(r[1]))
                
        else: # Teacher/Admin View & Mark
            self.table.setColumnCount(3)
            self.table.setHorizontalHeaderLabels(["ID", "Name", "Status"])
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            
            d = self.date_edit.date().toString("yyyy-MM-dd")
            # Get all students enrolled in this course, join with attendance for that day
            cur.execute("""SELECT u.id, u.name, a.status FROM users u 
                           JOIN enrollments e ON u.id=e.student_id 
                           LEFT JOIN attendance a ON u.id=a.student_id AND a.course_id=%s AND a.date=%s
                           WHERE e.course_id=%s""", (cid, d, cid))
            rows = cur.fetchall()
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(str(r[0])))
                self.table.setItem(i, 1, QTableWidgetItem(r[1]))
                if self.user['role'] == 'teacher':
                    cb = QComboBox(); cb.addItems(["Present", "Absent", "Late"])
                    if r[2]: cb.setCurrentText(r[2])
                    self.table.setCellWidget(i, 2, cb)
                else:
                    self.table.setItem(i, 2, QTableWidgetItem(r[2] or "Not Marked"))
        conn.close()

    def save(self):
        cid = self.course_combo.currentData()
        d = self.date_edit.date().toString("yyyy-MM-dd")
        conn = db.get_connection()
        cur = conn.cursor()
        try:
            for i in range(self.table.rowCount()):
                sid = int(self.table.item(i, 0).text())
                stat = self.table.cellWidget(i, 2).currentText()
                cur.execute("""INSERT INTO attendance (student_id, course_id, date, status, marked_by)
                               VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE status=%s""",
                               (sid, cid, d, stat, self.user['id'], stat))
            conn.commit()
            QMessageBox.information(self, "Success", "Attendance Saved")
        except Error as e:
            QMessageBox.warning(self, "Error", str(e))
        conn.close()

# ============================================
# UPDATED RESULT WIDGET (Real DB Learning)
# ============================================
class ResultWidget(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        layout = QVBoxLayout(self)
        
        # --- Teacher: Add Result Form ---
        if user['role'] == 'teacher':
            form = QGroupBox("Add Result")
            fl = QFormLayout(form)
            self.cc = QComboBox(); self.sc = QComboBox()
            self.ex = QLineEdit(); self.mk = QSpinBox(); self.mk.setRange(0,100)
            
            # Helper text to ensure exact naming for AI
            hint = QLabel("Note: For AI to work, use Exam Names: 'Midterm' and 'Final'")
            hint.setStyleSheet("color: gray; font-size: 10px;")
            
            btn = QPushButton("Add Result"); btn.clicked.connect(self.add)
            
            fl.addRow("Course", self.cc); fl.addRow("Student", self.sc)
            fl.addRow("Exam Name", self.ex); fl.addRow("Marks", self.mk)
            fl.addRow(hint); fl.addRow(btn)
            layout.addWidget(form)
            self.load_inputs()

        # --- AI PREDICTION BUTTON ---
        ai_group = QGroupBox("AI Performance Predictor")
        ai_layout = QHBoxLayout(ai_group)
        
        self.ai_btn = QPushButton("Predict Final Score (Based on DB History) 🤖")
        self.ai_btn.setStyleSheet("background-color: #2980b9; color: white; font-weight: bold; padding: 10px;")
        self.ai_btn.clicked.connect(self.predict_performance)
        
        ai_layout.addWidget(self.ai_btn)
        layout.addWidget(ai_group)

        # Inside ResultWidget.__init__
        self.tf_btn = QPushButton("Deep Learning Analysis (TensorFlow) 🧠")
        self.tf_btn.clicked.connect(self.predict_with_tensorflow)
        layout.addWidget(self.tf_btn)
            
        # --- Results Table ---
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Student", "Course", "Exam", "Marks", "Grade"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.load_res()
        
    def load_inputs(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        cur.execute("SELECT id, name FROM courses WHERE teacher_id=%s", (self.user['id'],))
        for r in cur.fetchall(): self.cc.addItem(r[1], r[0])
        cur.execute("SELECT id, name FROM users WHERE role='student'")
        for r in cur.fetchall(): self.sc.addItem(r[1], r[0])
        conn.close()

    def add(self):
        conn = db.get_connection()
        try:
            # Simple Grade Logic
            m = self.mk.value()
            if m >= 90: g = 'A'
            elif m >= 75: g = 'B'
            elif m >= 50: g = 'C'
            else: g = 'F'

            conn.cursor().execute("INSERT INTO results (student_id, course_id, exam_type, marks, max_marks, grade, added_by) VALUES (%s,%s,%s,%s,100,%s,%s)",
                                 (self.sc.currentData(), self.cc.currentData(), self.ex.text(), m, g, self.user['id']))
            conn.commit()
            self.load_res()
            QMessageBox.information(self, "Success", "Result Added!")
        except Error as e: QMessageBox.warning(self, "Error", str(e))
        conn.close()
        
    def load_res(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        if self.user['role'] == 'student':
            q = "SELECT u.name, c.name, r.exam_type, r.marks, r.grade FROM results r JOIN users u ON r.student_id=u.id JOIN courses c ON r.course_id=c.id WHERE r.student_id=%s"
            p = (self.user['id'],)
        else:
            q = "SELECT u.name, c.name, r.exam_type, r.marks, r.grade FROM results r JOIN users u ON r.student_id=u.id JOIN courses c ON r.course_id=c.id"
            p = ()
        cur.execute(q, p)
        rows = cur.fetchall()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r): self.table.setItem(i, j, QTableWidgetItem(str(v)))
        conn.close()

    def predict_performance(self):
        if not AI_AVAILABLE:
            QMessageBox.warning(self, "AI Error", "Libraries missing. Run: pip install scikit-learn numpy")
            return

        # 1. Identify Target Student
        target_sid = self.user['id']
        target_name = "You"
        if self.user['role'] == 'teacher':
            target_sid = self.sc.currentData()
            target_name = self.sc.currentText()
            if not target_sid: 
                QMessageBox.warning(self, "Select Student", "Please select a student in the dropdown above first.")
                return

        conn = db.get_connection()
        cur = conn.cursor()

        # ======================================================
        # STEP 1: GATHER TRAINING DATA FROM DATABASE
        # We need historical data: Students who have finished 'Midterm' AND 'Final'
        # ======================================================
        
        # This query finds students who have both exam types and joins them
        query = """
            SELECT 
                r1.student_id,
                r1.marks as midterm_marks,
                r2.marks as final_marks
            FROM results r1
            JOIN results r2 ON r1.student_id = r2.student_id
            WHERE r1.exam_type = 'Midterm' AND r2.exam_type = 'Final'
        """
        cur.execute(query)
        history_rows = cur.fetchall()

        if len(history_rows) < 5:
            QMessageBox.warning(self, "Not Enough Data", "The AI needs at least 5 students with both 'Midterm' and 'Final' results in the database to learn.")
            conn.close()
            return

        X_train = [] # Inputs: [Attendance%, Midterm_Marks]
        y_train = [] # Output: [Final_Marks]

        # For every historical student, calculate their attendance %
        for row in history_rows:
            sid, mid, fin = row
            
            # Calculate Attendance for this historical student
            cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (sid,))
            total_days = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (sid,))
            present_days = cur.fetchone()[0]
            
            att_pct = (present_days / total_days * 100) if total_days > 0 else 0
            
            X_train.append([att_pct, float(mid)])
            y_train.append(float(fin))

        # ======================================================
        # STEP 2: TRAIN THE MODEL
        # ======================================================
        try:
            model = LinearRegression()
            model.fit(np.array(X_train), np.array(y_train))
        except Exception as e:
            QMessageBox.critical(self, "Training Error", f"Model failed to train: {e}")
            conn.close()
            return

        # ======================================================
        # STEP 3: PREDICT FOR CURRENT TARGET STUDENT
        # ======================================================
        
        # Get Current Student's Midterm
        cur.execute("SELECT marks FROM results WHERE student_id=%s AND exam_type='Midterm'", (target_sid,))
        res = cur.fetchone()
        
        if not res:
            QMessageBox.warning(self, "Cannot Predict", f"{target_name} has not taken the 'Midterm' exam yet.")
            conn.close()
            return
            
        curr_midterm = float(res[0])

        # Get Current Student's Attendance
        cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (target_sid,))
        t_days = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (target_sid,))
        p_days = cur.fetchone()[0]
        conn.close()

        curr_att = (p_days / t_days * 100) if t_days > 0 else 0

        # PREDICT
        prediction = model.predict([[curr_att, curr_midterm]])
        predicted_score = round(prediction[0], 2)
        predicted_score = max(0, min(100, predicted_score)) # Clamp between 0-100

        # ======================================================
        # STEP 4: SHOW RESULTS
        # ======================================================
        
        # Calculate Slope/Coefficient to explain result
        att_weight = round(model.coef_[0], 2)
        mid_weight = round(model.coef_[1], 2)
        
        msg = f"<h3>AI Prediction for {target_name}</h3>"
        msg += f"<b>Based on analysis of {len(X_train)} past student records.</b><br><br>"
        msg += f"• Current Attendance: {int(curr_att)}%<br>"
        msg += f"• Midterm Marks: {int(curr_midterm)}<br><hr>"
        msg += f"<h2 style='color: #27ae60;'>Predicted Final: {predicted_score}</h2>"
        msg += f"<br><small><i>AI Insights: In your class history, for every 1% increase in attendance, "
        msg += f"final marks tend to increase by {att_weight} points.</i></small>"

        QMessageBox.information(self, "Prediction Results", msg)
    
    # ============================================
    # TENSORFLOW PREDICTION (Real DB Data)
    # ============================================
    def predict_with_tensorflow(self):
        # 1. Check for Libraries
        try:
            import tensorflow as tf
            import numpy as np
        except ImportError:
            QMessageBox.critical(self, "AI Error", "TensorFlow is not installed.\nRun: pip install tensorflow")
            return

        # 2. Identify Target Student (Who are we predicting for?)
        target_sid = self.user['id']
        target_name = "You"
        if self.user['role'] == 'teacher':
            target_sid = self.sc.currentData()
            target_name = self.sc.currentText()
            if not target_sid: 
                QMessageBox.warning(self, "Select Student", "Please select a student first.")
                return

        conn = db.get_connection()
        cur = conn.cursor()

        # ======================================================
        # PHASE 1: FETCH TRAINING DATA (History)
        # We need students who have BOTH Midterm and Final results
        # ======================================================
        query = """
            SELECT 
                r1.student_id,
                r1.marks as midterm,
                r2.marks as final
            FROM results r1
            JOIN results r2 ON r1.student_id = r2.student_id
            WHERE r1.exam_type = 'Midterm' AND r2.exam_type = 'Final'
        """
        cur.execute(query)
        rows = cur.fetchall()

        if len(rows) < 5:
            QMessageBox.warning(self, "Not Enough Data", "Neural Network needs at least 5 historical records (Midterm + Final) to train.")
            conn.close()
            return

        X_train = [] # Features: [Attendance_Ratio, Midterm_Ratio]
        y_train = [] # Labels: [1 if Passed Final, 0 if Failed]

        # Process each historical student
        for row in rows:
            sid, mid, fin = row
            
            # Get Attendance for this student
            cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (sid,))
            t_days = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (sid,))
            p_days = cur.fetchone()[0]
            
            # Normalize Inputs (0.0 to 1.0)
            att_ratio = (p_days / t_days) if t_days > 0 else 0.0
            mid_ratio = float(mid) / 100.0  # Assuming marks are out of 100
            
            # Define Output (1 = Pass, 0 = Fail)
            # We assume Passing Mark is 40
            pass_fail = 1.0 if float(fin) >= 40 else 0.0
            
            X_train.append([att_ratio, mid_ratio])
            y_train.append(pass_fail)

        # Convert to Numpy Arrays
        X_train = np.array(X_train, dtype=float)
        y_train = np.array(y_train, dtype=float)

        # ======================================================
        # PHASE 2: BUILD & TRAIN NEURAL NETWORK
        # ======================================================
        model = tf.keras.Sequential([
            # Input Layer (2 inputs: Att, Midterm) -> Hidden Layer
            tf.keras.layers.Dense(8, input_shape=(2,), activation='relu'),
            # Output Layer (Sigmoid gives probability between 0 and 1)
            tf.keras.layers.Dense(1, activation='sigmoid')
        ])

        model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])
        
        # Train on the fly (Epochs=50 is fast enough for small data)
        model.fit(X_train, y_train, epochs=50, verbose=0)

        # ======================================================
        # PHASE 3: PREDICT FOR TARGET STUDENT
        # ======================================================
        
        # Get Current Student's Data
        cur.execute("SELECT marks FROM results WHERE student_id=%s AND exam_type='Midterm'", (target_sid,))
        res = cur.fetchone()
        
        if not res:
            QMessageBox.warning(self, "Data Missing", f"{target_name} hasn't taken the Midterm yet.")
            conn.close()
            return
            
        curr_mid = float(res[0])
        
        # Get Current Attendance
        cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (target_sid,))
        curr_t = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (target_sid,))
        curr_p = cur.fetchone()[0]
        conn.close()

        # Normalize Current Data
        curr_att_ratio = (curr_p / curr_t) if curr_t > 0 else 0.0
        curr_mid_ratio = curr_mid / 100.0
        
        input_data = np.array([[curr_att_ratio, curr_mid_ratio]])

        # PREDICT
        prediction = model.predict(input_data)
        probability = prediction[0][0] * 100  # Convert 0.85 -> 85%

        # Interpretation
        if probability >= 80:
            status = "Safe (High probability of passing)"
            color = "#27ae60" # Green
        elif probability >= 50:
            status = "Moderate (Likely to pass, but study hard)"
            color = "#f39c12" # Orange
        else:
            status = "CRITICAL: HIGH DROPOUT RISK"
            color = "#c0392b" # Red

        msg = f"<h3>TensorFlow Neural Analysis</h3>"
        msg += f"<b>Training Data:</b> Learned from {len(X_train)} past student records.<br><hr>"
        msg += f"Student: {target_name}<br>"
        msg += f"Attendance: {int(curr_att_ratio*100)}% | Midterm: {int(curr_mid)}<br><br>"
        msg += f"<b>Pass Probability:</b> {probability:.2f}%<br>"
        msg += f"<b>AI Status:</b> <span style='color:{color}; font-weight:bold;'>{status}</span>"

        QMessageBox.information(self, "Deep Learning Result", msg)

class LeaveWidget(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        layout = QVBoxLayout(self)
        
        if user['role'] != 'admin':
            g = QGroupBox("Apply Leave")
            f = QFormLayout(g)
            self.r = QLineEdit()
            self.d1 = QDateEdit(QDate.currentDate())
            self.d2 = QDateEdit(QDate.currentDate())
            b = QPushButton("Apply"); b.clicked.connect(self.apply)
            f.addRow("Reason", self.r); f.addRow("From", self.d1); f.addRow("To", self.d2); f.addRow(b)
            layout.addWidget(g)
            
        self.table = QTableWidget()
        cols = ["User", "Reason", "From", "To", "Status", "Action"]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.load()
        
    def apply(self):
        conn = db.get_connection()
        conn.cursor().execute("INSERT INTO leave_applications (user_id, leave_type, start_date, end_date, reason) VALUES (%s,'Gen',%s,%s,%s)",
                             (self.user['id'], self.d1.date().toString('yyyy-MM-dd'), self.d2.date().toString('yyyy-MM-dd'), self.r.text()))
        conn.commit(); conn.close(); self.load()
        
    def load(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        if self.user['role'] == 'admin':
            cur.execute("SELECT l.id, u.name, l.reason, l.start_date, l.end_date, l.status FROM leave_applications l JOIN users u ON l.user_id=u.id")
        else:
            cur.execute("SELECT l.id, u.name, l.reason, l.start_date, l.end_date, l.status FROM leave_applications l JOIN users u ON l.user_id=u.id WHERE l.user_id=%s", (self.user['id'],))
        
        rows = cur.fetchall()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(r[1]))
            self.table.setItem(i, 1, QTableWidgetItem(r[2]))
            self.table.setItem(i, 2, QTableWidgetItem(str(r[3])))
            self.table.setItem(i, 3, QTableWidgetItem(str(r[4])))
            self.table.setItem(i, 4, QTableWidgetItem(r[5]))
            
            if self.user['role'] == 'admin' and r[5] == 'Pending':
                w = QWidget(); hl = QHBoxLayout(w); hl.setContentsMargins(0,0,0,0)
                a = QPushButton("Approve"); a.clicked.connect(lambda c, x=r[0]: self.upd(x, 'Approved'))
                rj = QPushButton("Reject"); rj.clicked.connect(lambda c, x=r[0]: self.upd(x, 'Rejected'))
                hl.addWidget(a); hl.addWidget(rj)
                self.table.setCellWidget(i, 5, w)
        conn.close()
        
    def upd(self, lid, st):
        conn = db.get_connection()
        conn.cursor().execute("UPDATE leave_applications SET status=%s WHERE id=%s", (st, lid))
        conn.commit(); conn.close(); self.load()

# ============================================
# UPDATED FEEDBACK WIDGET (With AI Sentiment)
# ============================================
class FeedbackWidget(QWidget):
    def __init__(self, user):
        super().__init__()
        self.user = user
        layout = QVBoxLayout(self)
        
        # --- Send Feedback Section (For Non-Admins) ---
        if user['role'] != 'admin':
            g = QGroupBox("Send Feedback")
            f = QFormLayout(g)
            self.msg = QTextEdit(); self.msg.setMaximumHeight(60)
            b = QPushButton("Send"); b.clicked.connect(self.send)
            f.addRow("Message", self.msg); f.addRow(b)
            layout.addWidget(g)
            
        # --- Feedback List / Table ---
        if user['role'] == 'admin':
            self.table = QTableWidget()
            cols = ["From", "Message", "AI Sentiment", "Response", "Action"]
            self.table.setColumnCount(len(cols))
            self.table.setHorizontalHeaderLabels(cols)
            self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            layout.addWidget(self.table)
            
            # Admin Reply Controls
            ctrl = QHBoxLayout()
            self.reply_inp = QLineEdit(); self.reply_inp.setPlaceholderText("Type reply here...")
            layout.addLayout(ctrl)
        else:
            self.list = QListWidget()
            layout.addWidget(self.list)
            
        self.load()
        
    def send(self):
        conn = db.get_connection()
        conn.cursor().execute("INSERT INTO feedback (user_id, feedback_type, subject, message) VALUES (%s,'Gen','Sub',%s)", (self.user['id'], self.msg.toPlainText()))
        conn.commit(); conn.close(); self.load()
        self.msg.clear()
        
    def load(self):
        conn = db.get_connection()
        if not conn: return
        cur = conn.cursor()
        
        if self.user['role'] == 'admin':
            # ADMIN VIEW: TABLE WITH SENTIMENT
            self.table.setRowCount(0)
            cur.execute("SELECT f.id, u.name, f.message, f.response FROM feedback f JOIN users u ON f.user_id=u.id")
            rows = cur.fetchall()
            self.table.setRowCount(len(rows))
            
            for i, r in enumerate(rows):
                self.table.setItem(i, 0, QTableWidgetItem(r[1])) # Name
                self.table.setItem(i, 1, QTableWidgetItem(r[2])) # Message
                
                # --- AI SENTIMENT ANALYSIS ---
                sentiment = "N/A"
                if AI_AVAILABLE:
                    blob = TextBlob(r[2])
                    pol = blob.sentiment.polarity
                    if pol > 0.1: sentiment = "😊 Positive"
                    elif pol < -0.1: sentiment = "😡 Negative"
                    else: sentiment = "😐 Neutral"
                
                self.table.setItem(i, 2, QTableWidgetItem(sentiment))
                self.table.setItem(i, 3, QTableWidgetItem(r[3] or "Pending"))
                
                # Reply Button
                btn = QPushButton("Reply")
                btn.clicked.connect(lambda ch, fid=r[0]: self.reply(fid))
                self.table.setCellWidget(i, 4, btn)
                
        else:
            # STUDENT/TEACHER VIEW: SIMPLE LIST
            self.list.clear()
            cur.execute("SELECT message, response FROM feedback WHERE user_id=%s", (self.user['id'],))
            for r in cur.fetchall():
                self.list.addItem(f"You: {r[0]} | Admin: {r[1] or 'Pending'}")
                
        conn.close()

    def reply(self, fid):
        # Admin Reply Logic
        text = self.reply_inp.text()
        if not text:
            QMessageBox.warning(self, "Error", "Please type a reply in the text box below the table first.")
            return
            
        conn = db.get_connection()
        conn.cursor().execute("UPDATE feedback SET response=%s, status='Reviewed' WHERE id=%s", (text, fid))
        conn.commit(); conn.close()
        self.reply_inp.clear()
        self.load()

# ============================================
# LANGCHAIN AI ASSISTANT (Text-to-SQL)
# ============================================
class SmartBotWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        
        # 1. Title & API Key Input
        layout.addWidget(QLabel("<h2>🤖 Pathshala AI Assistant</h2>"))
        layout.addWidget(QLabel("Ask questions about your data in plain English."))
        
        key_layout = QHBoxLayout()
        key_layout.addWidget(QLabel("OpenAI API Key:"))
        self.api_input = QLineEdit()
        self.api_input.setEchoMode(QLineEdit.Password)
        self.api_input.setPlaceholderText("Enter your OpenAI API Key here")
        key_layout.addWidget(self.api_input)
        layout.addLayout(key_layout)

        # 2. Chat Area
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        layout.addWidget(self.chat_display)
        
        # 3. Input Area
        input_layout = QHBoxLayout()
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("e.g., 'How many students are in the Mathematics course?'")
        self.user_input.returnPressed.connect(self.ask_langchain)
        
        send_btn = QPushButton("Ask AI")
        send_btn.setStyleSheet("background-color: #2c3e50; color: white;")
        send_btn.clicked.connect(self.ask_langchain)
        
        input_layout.addWidget(self.user_input)
        input_layout.addWidget(send_btn)
        layout.addLayout(input_layout)

    def ask_langchain(self):
        question = self.user_input.text()
        api_key = self.api_input.text()
        
        if not question or not api_key:
            QMessageBox.warning(self, "Missing Info", "Please enter both a Question and your OpenAI API Key.")
            return

        self.chat_display.append(f"<b>You:</b> {question}")
        self.user_input.clear()
        self.chat_display.append("<i>AI is thinking...</i>")
        QApplication.processEvents()

        try:
            # --- LANGCHAIN LOGIC ---
            from langchain_community.utilities import SQLDatabase
            from langchain_community.llms import OpenAI
            from langchain_experimental.sql import SQLDatabaseChain

            # 1. Connect to SQL
            db_uri = f"mysql+mysqlconnector://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}/{DB_CONFIG['database']}"
            db_lc = SQLDatabase.from_uri(db_uri)

            # 2. Initialize LLM
            llm = OpenAI(temperature=0, openai_api_key=api_key)

            # 3. Create Chain
            db_chain = SQLDatabaseChain.from_llm(llm, db_lc, verbose=True)

            # 4. Run
            response = db_chain.run(question)
            
            self.chat_display.append(f"<b>Pathshala AI:</b> {response}<br>")

        except Exception as e:
            self.chat_display.append(f"<span style='color:red'>Error: {str(e)}</span><br>")

# ============================================
# 6. MAIN WINDOW
# ============================================

class PathshalaMainWindow(QMainWindow):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data
        self.setWindowTitle(f"Pathshala - {user_data['role'].capitalize()} Panel")
        self.resize(1200, 800)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # Sidebar
        self.sidebar = QFrame()
        self.sidebar.setStyleSheet("background-color: #2c3e50; color: white;")
        self.sidebar.setFixedWidth(250)
        sidebar_layout = QVBoxLayout(self.sidebar)
        
        title = QLabel("PATHSHALA")
        title.setFont(QFont("Arial", 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(title)
        sidebar_layout.addSpacing(30)
        
        self.nav_btns = []
        self.stack = QStackedWidget()
        
        # Add Widgets based on Role
        self.add_nav("Dashboard", DashboardSummaryWidget(user_data))
        
        if user_data['role'] == 'admin':
            self.add_nav("Manage Staff", ManageUsersWidget('teacher'))
            self.add_nav("Manage Students", ManageUsersWidget('student'))
            self.add_nav("Courses & Subjects", ManageCoursesWidget())
            self.add_nav("Sessions", SessionWidget())
            self.add_nav("Attendance View", AttendanceWidget(user_data))
            self.add_nav("Leave Requests", LeaveWidget(user_data))
            self.add_nav("Feedback", FeedbackWidget(user_data))
            self.add_nav("AI Assistant 🤖", SmartBotWidget())
            
        elif user_data['role'] == 'teacher':
            self.add_nav("Attendance", AttendanceWidget(user_data))
            self.add_nav("Results", ResultWidget(user_data))
            self.add_nav("Apply Leave", LeaveWidget(user_data))
            self.add_nav("Feedback", FeedbackWidget(user_data))
            
        elif user_data['role'] == 'student':
            self.add_nav("My Attendance", AttendanceWidget(user_data))
            self.add_nav("My Results", ResultWidget(user_data))
            self.add_nav("Apply Leave", LeaveWidget(user_data))
            self.add_nav("Feedback", FeedbackWidget(user_data))
            
        sidebar_layout.addStretch()
        logout = QPushButton("Logout")
        logout.setStyleSheet("background-color: #c0392b; padding: 10px; border: none;")
        logout.clicked.connect(self.close)
        sidebar_layout.addWidget(logout)
        
        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.stack)
        
        if self.nav_btns: self.nav_btns[0].click()

    def add_nav(self, name, widget):
        btn = QPushButton(name)
        btn.setStyleSheet("QPushButton { text-align: left; padding: 15px; border: none; background: transparent; font-size: 14px; } QPushButton:hover { background-color: #34495e; } QPushButton:checked { background-color: #3498db; }")
        btn.setCheckable(True)
        btn.clicked.connect(lambda: self.switch(btn, widget))
        self.sidebar.layout().insertWidget(self.sidebar.layout().count()-1, btn)
        self.nav_btns.append(btn)
        self.stack.addWidget(widget)

    def switch(self, sender, widget):
        for b in self.nav_btns: b.setChecked(False)
        sender.setChecked(True)
        self.stack.setCurrentWidget(widget)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    # Testing mode: Create temp window
    # In real usage, this file is imported by Login.py
    print("Run login.py to start the application.")