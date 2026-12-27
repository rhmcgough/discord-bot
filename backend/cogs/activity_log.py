# activity_log.py
#
# Records what the bot does, for the dashboard's Recent Actions card.
# Any cog can add an entry without importing this file:
#
#     self.client.dispatch('log_action', 'what happened')
#
import json
from datetime import datetime
from discord.ext import commands
from config import LOG_PATH

MAX_ENTRIES = 5


class ActivityLog(commands.Cog):
    @commands.Cog.listener()
    async def on_log_action(self, message):
        try:
            with open(LOG_PATH, 'r') as f:
                actions = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            actions = []

        actions.append({
            "message": message,
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

        with open(LOG_PATH, 'w') as f:
            json.dump(actions[-MAX_ENTRIES:], f)


async def setup(client):
    await client.add_cog(ActivityLog())