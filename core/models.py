from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime
@dataclass
class Topic:
    name: str
    difficulty: int          # 1 to 5
    planned_minutes: int
    tags: List[str] = field(default_factory=list)
    id: Optional[int] = None # None until saved in DB

@dataclass
class StudySession:
    topic_id: int
    order_index: int
    planned_minutes: int
    break_after_minutes: int
    id: Optional[int] = None
    actual_minutes: Optional[int] = None

@dataclass
class ActivityLog:
    timestamp: datetime
    window_title: str
    process_name: str
    classification: str = "unknown"
    id: Optional[int] = None