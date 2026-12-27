from pathlib import Path

# Fixed locations, so the bot can be started from any folder.
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Written by cogs/activity_log.py, read by api.py
LOG_PATH = DATA_DIR / "logs.json"