# core/classifier.py
from typing import List

class FocusClassifier:
    def __init__(self):
        # Base rules that apply regardless of what you are studying
        self.denylist_processes = ['steam.exe', 'epicgameslauncher.exe', 'discord.exe', 'netflix.exe']
        self.allowlist_processes = ['code.exe', 'obsidian.exe', 'acrobat.exe', 'winword.exe']
        
        # Universal distracting websites (to catch YouTube homepage vs a specific tutorial)
        self.denylist_titles = ['youtube', 'reddit', 'twitter', 'x', 'instagram', 'facebook']

    def classify(self, process_name: str, window_title: str, active_tags: List[str]) -> str:
        """Evaluates a window event and returns: 'on_task', 'off_task', or 'unknown'"""
        process_lower = process_name.lower()
        title_lower = window_title.lower()

        # 1. Check strict process rules first
        if process_lower in self.denylist_processes:
            return "off_task"
        if process_lower in self.allowlist_processes:
            return "on_task"

        # 2. If it's a browser, check the active topic tags against the window title
        if active_tags:
            for tag in active_tags:
                if tag in title_lower:
                    return "on_task"

        # 3. If no tags matched, check if it's a known distraction site
        for distraction in self.denylist_titles:
            # We add a space/hyphen check to ensure we catch "YouTube - " but don't accidentally 
            # flag a valid tutorial titled "Why I hate reddit's API changes for data science"
            if f"{distraction} -" in title_lower or f"- {distraction}" in title_lower or f"{distraction}" == title_lower:
                return "off_task"

        # 4. If we can't figure it out, play it safe to maintain user trust
        return "unknown"