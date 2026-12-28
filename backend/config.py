# config.py
#
# Every setting lives here. Change them in backend/.env, not in the code.
# See .env.example for what each one does.
import os
from pathlib import Path
from dotenv import load_dotenv

# Fixed locations, so the bot can be started from any folder.
BACKEND_DIR = Path(__file__).resolve().parent
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Written by cogs/activity_log.py, read by cogs/api.py
LOG_DB_PATH = DATA_DIR / "activity_log.db"

load_dotenv(BACKEND_DIR / ".env")


def number(name, default):
    value = os.getenv(name) or default
    try:
        return int(value)
    except ValueError:
        raise SystemExit(f"{name} in backend/.env must be a whole number, not '{value}'.")


# Bot
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
COMMAND_PREFIX = os.getenv("COMMAND_PREFIX") or "/"
DISABLED_COGS = {name.strip() for name in os.getenv("DISABLED_COGS", "").split(",") if name.strip()}

# Leveling
XP_PER_MESSAGE = number("XP_PER_MESSAGE", 10)

# Moderation: messages allowed per SPAM_SECONDS, then strikes allowed before a timeout
SPAM_MESSAGES = number("SPAM_MESSAGES", 5)
SPAM_SECONDS = number("SPAM_SECONDS", 15)
SPAM_STRIKES = number("SPAM_STRIKES", 3)
SPAM_STRIKE_SECONDS = number("SPAM_STRIKE_SECONDS", 60)
SPAM_TIMEOUT_MINUTES = number("SPAM_TIMEOUT_MINUTES", 1)

# Moderation: @everyone/@here allowed per MENTION_SECONDS, then strikes allowed before a mute
MENTION_MESSAGES = number("MENTION_MESSAGES", 3)
MENTION_SECONDS = number("MENTION_SECONDS", 10)
MENTION_STRIKES = number("MENTION_STRIKES", 2)
MENTION_STRIKE_SECONDS = number("MENTION_STRIKE_SECONDS", 120)

# Activity log
LOG_DAYS = number("LOG_DAYS", 90)

# Dashboard
API_HOST = os.getenv("API_HOST") or "127.0.0.1"
API_PORT = number("API_PORT", 8005)
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD")
