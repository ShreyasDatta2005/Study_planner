import sqlite3
import json
from pathlib import Path
from typing import List
from .models import Topic

class DBManager:
    def __init__(self, db_name: str = "planner.db"):
        self.db_path = Path(db_name)
        self._init_db()

    def get_connection(self):
        """Returns a new connection with Row factory enabled for dict-like access."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Creates tables if they don't exist and enables WAL mode."""
        with self.get_connection() as conn:
            # Prevent database locking issues for future background tracking
            conn.execute("PRAGMA journal_mode=WAL;")
            
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS topics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    difficulty INTEGER NOT NULL CHECK(difficulty BETWEEN 1 AND 5),
                    planned_minutes INTEGER NOT NULL,
                    tags TEXT NOT NULL -- Stored as JSON string
                );

                CREATE TABLE IF NOT EXISTS study_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic_id INTEGER NOT NULL,
                    order_index INTEGER NOT NULL,
                    planned_start DATETIME,
                    planned_minutes INTEGER NOT NULL,
                    actual_start DATETIME,
                    actual_minutes INTEGER,
                    break_after_minutes INTEGER NOT NULL,
                    FOREIGN KEY(topic_id) REFERENCES topics(id)
                );
                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    window_title TEXT,
                    process_name TEXT,
                    classification TEXT
                );
            """)

    def add_topic(self, topic: Topic) -> Topic:
        """Inserts a new topic and returns the topic with its generated ID."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO topics (name, difficulty, planned_minutes, tags) VALUES (?, ?, ?, ?)",
                (topic.name, topic.difficulty, topic.planned_minutes, json.dumps(topic.tags))
            )
            topic.id = cursor.lastrowid
            return topic

    def get_all_topics(self) -> List[Topic]:
        """Retrieves all topics from the database."""
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM topics").fetchall()
            
            topics = []
            for row in rows:
                topics.append(Topic(
                    id=row['id'],
                    name=row['name'],
                    difficulty=row['difficulty'],
                    planned_minutes=row['planned_minutes'],
                    tags=json.loads(row['tags'])
                ))
            return topics
    def add_activity_log(self, log: 'ActivityLog'):
        """Inserts a new window tracking event into the database."""
        with self.get_connection() as conn:
            conn.execute(
                "INSERT INTO activity_logs (timestamp, window_title, process_name, classification) VALUES (?, ?, ?, ?)",
                (log.timestamp.isoformat(), log.window_title, log.process_name, log.classification)
            )