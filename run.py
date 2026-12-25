"""Starts backend and frontend together: python run.py"""
import subprocess, sys, time, urllib.request
from pathlib import Path
root = Path(__file__).resolve().parent
api = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8000"], cwd=root)
try:
    print("Starting Imdaad AI. The first start can take a few minutes...")
    while True:
        if api.poll() is not None: sys.exit("Backend stopped. See the error above.")
        try: urllib.request.urlopen("http://127.0.0.1:8000/meta", timeout=2); break
        except OSError: time.sleep(1)
    subprocess.run([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", "8501", "--browser.gatherUsageStats", "false", *sys.argv[1:]], cwd=root)
except KeyboardInterrupt: pass
finally: api.terminate()
