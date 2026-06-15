import subprocess
import time
import webbrowser
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# -----------------------
# START BACKEND
# -----------------------
backend = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd=BASE_DIR
)

time.sleep(3)

# -----------------------
# START FRONTEND
# -----------------------
frontend_dir = os.path.join(BASE_DIR, "frontend")

frontend = subprocess.Popen(
    "npm start",
    cwd=frontend_dir,
    shell=True
)

# -----------------------
# OPEN UI
# -----------------------
webbrowser.open("http://localhost:3000")

print("Scheduler Bot Running...")

backend.wait()
frontend.terminate()