# test_tracker.py
import time
from core.tracker import WindowTracker

if __name__ == "__main__":
    tracker = WindowTracker()
    tracker.start()
    print("Tracker started. Start Alt-Tabbing! (Press Ctrl+C to stop)")
    
    try:
        while True:
            # Safely pull from the queue
            while not tracker.event_queue.empty():
                event = tracker.event_queue.get()
                print(f"[{event.timestamp.strftime('%H:%M:%S')}] {event.process_name} | {event.window_title}")
            time.sleep(0.1)
    except KeyboardInterrupt:
        tracker.stop()
        print("Tracker stopped.")