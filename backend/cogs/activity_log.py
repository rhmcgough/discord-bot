# activity_log.py
#
# Records what the bot does in data/activity_log.db.
# Any cog can add an entry without importing this file:
#
#     self.client.dispatch('log_action', guild_id, 'what happened')
#
import aiosqlite
from discord.ext import commands
from config import LOG_DAYS, LOG_DB_PATH


class ActivityLog(commands.Cog):
    async def cog_load(self):
        async with aiosqlite.connect(LOG_DB_PATH) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS actions (
                    id       INTEGER PRIMARY KEY,
                    time     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                    guild_id INTEGER NOT NULL,
                    message  TEXT NOT NULL
                )
            """)
            await db.commit()

    @commands.Cog.listener()
    async def on_log_action(self, guild_id, message):
        async with aiosqlite.connect(LOG_DB_PATH) as db:
            await db.execute("INSERT INTO actions (guild_id, message) VALUES (?, ?)", (guild_id, message))
            await db.execute("DELETE FROM actions WHERE time < datetime('now', 'localtime', ?)", (f"-{LOG_DAYS} days",))
            await db.commit()


async def setup(client):
    await client.add_cog(ActivityLog())
