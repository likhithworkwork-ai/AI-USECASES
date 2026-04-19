# utils/logger.py

import datetime
import os

LOG_FILE = "project_log.txt"

def log(message: str):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] {message}\n"

    print(formatted)

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(formatted)