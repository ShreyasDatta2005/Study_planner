import sys
from PySide6.QtWidgets import QApplication
from core.database import DBManager
from ui.main_window import MainWindow

def main():
    # Initialize DB (WAL mode runs automatically here)
    # We are switching from 'test_planner.db' to the real 'planner.db'
    db = DBManager("planner.db")
    
    # Start PySide6 Application
    app = QApplication(sys.argv)
    window = MainWindow(db)
    window.show()
    
    # Safely exit when the window is closed
    sys.exit(app.exec())

if __name__ == "__main__":
    main()