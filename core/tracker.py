# core/tracker.py
import ctypes
import ctypes.wintypes
import win32gui
import win32process
import psutil
import threading
import queue
import time
from dataclasses import dataclass
from datetime import datetime

# Windows API Constants
EVENT_SYSTEM_FOREGROUND = 0x0003
EVENT_OBJECT_NAMECHANGE = 0x800C
WINEVENT_OUTOFCONTEXT = 0x0000
OBJID_WINDOW = 0

WinEventProcType = ctypes.WINFUNCTYPE(
    None, ctypes.wintypes.HANDLE, ctypes.wintypes.DWORD, 
    ctypes.wintypes.HWND, ctypes.wintypes.LONG, 
    ctypes.wintypes.LONG, ctypes.wintypes.DWORD, ctypes.wintypes.DWORD
)

@dataclass
class WindowEvent:
    timestamp: datetime
    window_title: str
    process_name: str

class WindowTracker:
    def __init__(self):
        self.event_queue = queue.Queue()
        self._tracking = False
        self._thread = None
        self._fg_hook_id = None
        self._name_hook_id = None
        self._last_title = None  # Memory to prevent duplicate logging
        
        self._hook_proc = WinEventProcType(self._event_callback)

    def _get_process_name(self, hwnd):
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid > 0:
                process = psutil.Process(pid)
                return process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
            pass
        return "Unknown Process"

    def _event_callback(self, hWinEventHook, event, hwnd, idObject, idChild, dwEventThread, dwmsEventTime):
        if not self._tracking or hwnd == 0:
            return

        # If it's a name change, strictly filter out UI noise
        if event == EVENT_OBJECT_NAMECHANGE:
            # We only care about the main window itself changing names, not its child buttons/tooltips
            if idObject != OBJID_WINDOW:
                return
            
            # We only care if the window changing its name is the current active window
            fg_hwnd = ctypes.windll.user32.GetForegroundWindow()
            if hwnd != fg_hwnd:
                return

        window_title = win32gui.GetWindowText(hwnd)
        
        # Browsers sometimes briefly report an empty title during a tab switch; ignore those
        if not window_title:
            return

        # Prevent duplicate logging of the exact same tab/window
        if window_title == self._last_title:
            return
            
        process_name = self._get_process_name(hwnd)
        
        if process_name != "Unknown Process":
            self._last_title = window_title
            
            event_data = WindowEvent(
                timestamp=datetime.now(),
                window_title=window_title,
                process_name=process_name
            )
            self.event_queue.put(event_data)

    def _message_pump(self):
        user32 = ctypes.windll.user32
        
        # Hook 1: App switching (VS Code -> Chrome)
        self._fg_hook_id = user32.SetWinEventHook(
            EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND,
            0, self._hook_proc, 0, 0, WINEVENT_OUTOFCONTEXT
        )
        
        # Hook 2: Tab switching inside the same app (Chrome Tab 1 -> Chrome Tab 2)
        self._name_hook_id = user32.SetWinEventHook(
            EVENT_OBJECT_NAMECHANGE, EVENT_OBJECT_NAMECHANGE,
            0, self._hook_proc, 0, 0, WINEVENT_OUTOFCONTEXT
        )
        
        msg = ctypes.wintypes.MSG()
        while self._tracking:
            if user32.PeekMessageW(ctypes.byref(msg), 0, 0, 0, 1):
                ctypes.windll.user32.TranslateMessage(ctypes.byref(msg))
                ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))
            time.sleep(0.01)
            
        if self._fg_hook_id:
            user32.UnhookWinEvent(self._fg_hook_id)
        if self._name_hook_id:
            user32.UnhookWinEvent(self._name_hook_id)

    def start(self):
        if self._tracking: return
        self._tracking = True
        self._thread = threading.Thread(target=self._message_pump, daemon=True)
        self._thread.start()

    def stop(self):
        self._tracking = False
        if self._thread:
            self._thread.join(timeout=1.0)