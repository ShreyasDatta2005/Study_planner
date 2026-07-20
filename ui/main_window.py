from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QLabel, QLineEdit, QSpinBox, QPushButton, 
                               QListWidget, QFormLayout, QMessageBox, QTabWidget,
                               QTableWidget, QTableWidgetItem, QHeaderView,
                               QSystemTrayIcon, QStyle)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt, QTimer
from datetime import datetime

from core.models import Topic, ActivityLog
from core.scheduler import PlanGenerator
from core.database import DBManager
from core.tracker import WindowTracker
from core.classifier import FocusClassifier
class MainWindow(QMainWindow):
    def __init__(self, db_manager: DBManager):
        super().__init__()
        self.db = db_manager
        self.scheduler = PlanGenerator(w1=0.5, w2=0.4, w3=1.5)
        self.tracker = WindowTracker()
        self.classifier = FocusClassifier()
        
        # --- Phase 3 State Variables ---
        self.generated_sessions = []     # Holds the optimized plan
        self.active_topic_name = "None"
        self.active_tags = []
        
        self.current_state = "unknown"
        self.state_start_time = datetime.now()
        self.alarm_triggered = False
        
        # Native Windows Toast Notifications
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))
        self.tray_icon.show()

        self.setWindowTitle("Study Planner - Phase 3")
        self.resize(850, 650)
        
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        self.setup_planner_tab()
        self.setup_tracker_tab()
        
        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self._poll_tracker_queue)
        self.poll_timer.start(500)
    def setup_planner_tab(self):
        self.planner_tab = QWidget()
        main_layout = QHBoxLayout(self.planner_tab)
        
        input_panel = QWidget()
        input_layout = QVBoxLayout(input_panel)
        form_layout = QFormLayout()
        
        self.name_input = QLineEdit()
        self.difficulty_input = QSpinBox()
        self.difficulty_input.setRange(1, 5)
        self.minutes_input = QSpinBox()
        self.minutes_input.setRange(5, 300)
        self.minutes_input.setValue(45)
        self.tags_input = QLineEdit()
        self.tags_input.setPlaceholderText("e.g. algorithms, leetcode")
        
        form_layout.addRow("Topic Name:", self.name_input)
        form_layout.addRow("Difficulty (1-5):", self.difficulty_input)
        form_layout.addRow("Planned Mins:", self.minutes_input)
        form_layout.addRow("Tags:", self.tags_input)
        
        self.add_btn = QPushButton("Add Topic")
        self.add_btn.clicked.connect(self._add_topic)
        self.generate_btn = QPushButton("Generate Optimal Schedule")
        self.generate_btn.clicked.connect(self._generate_schedule)
        self.generate_btn.setStyleSheet("background-color: #4CAF50; color: white; padding: 10px;")
        
        # NEW: Start Session Button
        self.start_session_btn = QPushButton("Start Next Scheduled Session")
        self.start_session_btn.clicked.connect(self._start_next_session)
        self.start_session_btn.setStyleSheet("background-color: #2196F3; color: white; padding: 10px; font-weight: bold;")
        self.start_session_btn.setEnabled(False)
        
        input_layout.addLayout(form_layout)
        input_layout.addWidget(self.add_btn)
        input_layout.addStretch()
        input_layout.addWidget(self.generate_btn)
        input_layout.addWidget(self.start_session_btn)
        
        self.schedule_view = QListWidget()
        
        main_layout.addWidget(input_panel, 1)
        main_layout.addWidget(self.schedule_view, 1)
        self.tabs.addTab(self.planner_tab, "Plan Generator")

    def setup_tracker_tab(self):
        """The new Phase 2 Activity Tracker UI."""
        self.tracker_tab = QWidget()
        layout = QVBoxLayout(self.tracker_tab)
        
        # Controls
        control_layout = QHBoxLayout()
        self.start_btn = QPushButton("Start Tracking")
        self.start_btn.clicked.connect(self._start_tracking)
        self.stop_btn = QPushButton("Stop Tracking")
        self.stop_btn.clicked.connect(self._stop_tracking)
        self.stop_btn.setEnabled(False)
        
        self.status_label = QLabel("Status: Inactive")
        self.status_label.setStyleSheet("color: gray; font-weight: bold;")
        
        control_layout.addWidget(self.start_btn)
        control_layout.addWidget(self.stop_btn)
        control_layout.addWidget(self.status_label)
        control_layout.addStretch()
        
        # Live Log Table
        self.log_table = QTableWidget(0, 3)
        self.log_table.setHorizontalHeaderLabels(["Time", "Process", "Window Title"])
        self.log_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        
        layout.addLayout(control_layout)
        layout.addWidget(self.log_table)
        self.tabs.addTab(self.tracker_tab, "Live Activity Tracker")

    # --- Button Callbacks ---
    
    def _start_tracking(self):
        self.tracker.start()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("Status: ACTIVE (Logging...)")
        self.status_label.setStyleSheet("color: green; font-weight: bold;")

    def _stop_tracking(self):
        self.tracker.stop()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("Status: Inactive")
        self.status_label.setStyleSheet("color: gray; font-weight: bold;")

    # --- Thread-Safe Polling ---
    
    def _poll_tracker_queue(self):
        """Called every 500ms to process events and enforce alarms."""
        
        # 1. Process any new window events
        while not self.tracker.event_queue.empty():
            event = self.tracker.event_queue.get()
            
            # Ask the Phase 3 NLP module for a verdict
            classification = self.classifier.classify(event.process_name, event.window_title, self.active_tags)
            
            # Update state for the alarm watchdog
            self.current_state = classification
            self.state_start_time = event.timestamp
            self.alarm_triggered = False  # Reset the alarm flag on a new window
            
            # Save to Database
            db_log = ActivityLog(
                timestamp=event.timestamp,
                window_title=event.window_title,
                process_name=event.process_name,
                classification=classification
            )
            self.db.add_activity_log(db_log)
            
            # Render to UI with colors
            row_idx = self.log_table.rowCount()
            self.log_table.insertRow(row_idx)
            
            items = [
                QTableWidgetItem(event.timestamp.strftime('%H:%M:%S')),
                QTableWidgetItem(event.process_name),
                QTableWidgetItem(event.window_title)
            ]
            
            # Apply color based on classification
            color_map = {
                "on_task": QColor(200, 255, 200),  # Light Green
                "off_task": QColor(255, 200, 200), # Light Red
                "unknown": QColor(240, 240, 240)   # Light Gray
            }
            bg_color = color_map.get(classification, QColor(255, 255, 255))
            
            for item in items:
                item.setBackground(bg_color)
                
            self.log_table.setItem(row_idx, 0, items[0])
            self.log_table.setItem(row_idx, 1, items[1])
            self.log_table.setItem(row_idx, 2, items[2])
            
            self.log_table.scrollToBottom()

        # 2. The Watchdog: Check if the user has been off-task for too long
        if self.current_state == "off_task" and not self.alarm_triggered:
            elapsed_seconds = (datetime.now() - self.state_start_time).total_seconds()
            
            if elapsed_seconds > 90:  # 90 seconds threshold
                self.tray_icon.showMessage(
                    "Focus Alert!", 
                    f"You've been off-task for over 90 seconds. Get back to {self.active_topic_name}!",
                    QSystemTrayIcon.Warning, 
                    5000 # Shows for 5 seconds
                )
                self.alarm_triggered = True  # Prevent spamming the alarm

    # --- Planner Phase 1 Logic (Unchanged) ---
    def _add_topic(self):
        name = self.name_input.text().strip()
        if not name: return
        tags = [t.strip().lower() for t in self.tags_input.text().split(',') if t.strip()]
        topic = Topic(name=name, difficulty=self.difficulty_input.value(),
                      planned_minutes=self.minutes_input.value(), tags=tags)
        self.db.add_topic(topic)
        self.schedule_view.addItem(f"Added: {name} ({topic.planned_minutes}m)")
        self.name_input.clear(); self.tags_input.clear()

    def _generate_schedule(self):
        topics = self.db.get_all_topics()
        if not topics: return
        self.generated_sessions = self.scheduler.generate_schedule(topics)
        
        self.schedule_view.clear()
        self.schedule_view.addItem("--- OPTIMIZED SCHEDULE ---")
        
        topic_map = {t.id: t.name for t in topics}
        for idx, session in enumerate(self.generated_sessions):
            name = topic_map.get(session.topic_id, "Unknown")
            self.schedule_view.addItem(f"{idx + 1}. {name} ({session.planned_minutes} mins)")
            if session.break_after_minutes > 0:
                self.schedule_view.addItem(f"   [ Break: {session.break_after_minutes} mins ]")
                
        self.start_session_btn.setEnabled(True)

    def closeEvent(self, event):
        """Ensure the background tracker thread dies when the window is closed."""
        self.tracker.stop()
        event.accept()
    def _start_next_session(self):
        if not self.generated_sessions:
            QMessageBox.information(self, "Done", "No more sessions in the schedule!")
            return
            
        # Pop the first session off the queue
        next_session = self.generated_sessions.pop(0)
        
        # Look up the full topic to get its tags
        topics = self.db.get_all_topics()
        active_topic = next((t for t in topics if t.id == next_session.topic_id), None)
        
        if active_topic:
            self.active_topic_name = active_topic.name
            self.active_tags = active_topic.tags
            
            # Switch tabs and start tracking
            self.tabs.setCurrentIndex(1)
            self._start_tracking()
            self.status_label.setText(f"Status: ACTIVE | Studying: {self.active_topic_name}")
            
            # Refresh the schedule view visually
            self.schedule_view.takeItem(1) # Removes the top item under the header