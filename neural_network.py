# # ============================================
#     # NEURAL NETWORK PREDICTION (Using Scikit-Learn)
#     # ============================================
#     def predict_with_neural_network(self):
#         # 1. Check for Libraries
#         try:
#             from sklearn.neural_network import MLPClassifier # <--- The Neural Network
#             from sklearn.preprocessing import MinMaxScaler
#             import numpy as np
#         except ImportError:
#             QMessageBox.critical(self, "AI Error", "Scikit-learn not installed.\nRun: pip install scikit-learn")
#             return

#         # 2. Identify Target Student
#         target_sid = self.user['id']
#         target_name = "You"
#         if self.user['role'] == 'teacher':
#             target_sid = self.sc.currentData()
#             target_name = self.sc.currentText()
#             if not target_sid: 
#                 QMessageBox.warning(self, "Select Student", "Please select a student first.")
#                 return

#         conn = db.get_connection()
#         cur = conn.cursor()

#         # ======================================================
#         # PHASE 1: FETCH TRAINING DATA (History)
#         # ======================================================
#         query = """
#             SELECT 
#                 r1.student_id,
#                 r1.marks as midterm,
#                 r2.marks as final
#             FROM results r1
#             JOIN results r2 ON r1.student_id = r2.student_id
#             WHERE r1.exam_type = 'Midterm' AND r2.exam_type = 'Final'
#         """
#         cur.execute(query)
#         rows = cur.fetchall()

#         if len(rows) < 5:
#             QMessageBox.warning(self, "Not Enough Data", "Neural Network needs at least 5 historical records to train.")
#             conn.close()
#             return

#         X_train = [] # Inputs
#         y_train = [] # Outputs (1=Pass, 0=Fail)

#         for row in rows:
#             sid, mid, fin = row
            
#             # Get Attendance
#             cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (sid,))
#             t_days = cur.fetchone()[0]
#             cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (sid,))
#             p_days = cur.fetchone()[0]
            
#             att_ratio = (p_days / t_days) if t_days > 0 else 0.0
#             mid_val = float(mid)
            
#             # Pass/Fail logic (Target)
#             pass_fail = 1 if float(fin) >= 40 else 0
            
#             X_train.append([att_ratio, mid_val])
#             y_train.append(pass_fail)

#         # ======================================================
#         # PHASE 2: TRAIN NEURAL NETWORK (MLPClassifier)
#         # ======================================================
#         # Normalize Data (Neural Networks need 0-1 range)
#         scaler = MinMaxScaler()
#         X_train_scaled = scaler.fit_transform(X_train)

#         # Create Neural Network (2 Hidden Layers with 8 and 4 neurons)
#         # This is a Deep Learning architecture
#         model = MLPClassifier(hidden_layer_sizes=(8, 4), max_iter=500, activation='relu', solver='adam', random_state=1)
        
#         try:
#             model.fit(X_train_scaled, y_train)
#         except Exception as e:
#             QMessageBox.warning(self, "Training Error", "Not enough variation in data to train Neural Network.")
#             return

#         # ======================================================
#         # PHASE 3: PREDICT
#         # ======================================================
#         cur.execute("SELECT marks FROM results WHERE student_id=%s AND exam_type='Midterm'", (target_sid,))
#         res = cur.fetchone()
        
#         if not res:
#             QMessageBox.warning(self, "Data Missing", "Student hasn't taken Midterm yet.")
#             conn.close()
#             return
            
#         curr_mid = float(res[0])
        
#         cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s", (target_sid,))
#         curr_t = cur.fetchone()[0]
#         cur.execute("SELECT COUNT(*) FROM attendance WHERE student_id=%s AND status='Present'", (target_sid,))
#         curr_p = cur.fetchone()[0]
#         conn.close()

#         curr_att_ratio = (curr_p / curr_t) if curr_t > 0 else 0.0
        
#         # Scale input using the same scaler as training
#         input_data = scaler.transform([[curr_att_ratio, curr_mid]])
        
#         # Get Probability (e.g., [0.1, 0.9] -> 90% chance of class 1)
#         prediction_prob = model.predict_proba(input_data)[0][1] 
#         probability = prediction_prob * 100

#         status = "Safe" if probability > 50 else "High Risk"
#         color = "#27ae60" if probability > 50 else "#c0392b"

#         msg = f"<h3>Neural Network Analysis (sklearn)</h3>"
#         msg += f"<b>Model:</b> Multi-Layer Perceptron (Deep Learning)<br>"
#         msg += f"<b>Training Data:</b> {len(X_train)} records<br><hr>"
#         msg += f"Student: {target_name}<br>"
#         msg += f"<b>Pass Probability:</b> {probability:.2f}%<br>"
#         msg += f"<b>Status:</b> <span style='color:{color}; font-weight:bold;'>{status}</span>"

#         QMessageBox.information(self, "Deep Learning Result", msg)