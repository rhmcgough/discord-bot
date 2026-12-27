import discord
import api
from threading import Thread
from discord.ext import commands
from config import BACKEND_DIR, COMMAND_PREFIX, DISABLED_COGS, DISCORD_TOKEN

# ======================================
# Configuration + Startup
# ======================================
if not DISCORD_TOKEN:
    raise SystemExit("No token found. Add DISCORD_TOKEN to backend/.env")


intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True
intents.guilds = True
intents.members = True


client = commands.Bot(command_prefix=COMMAND_PREFIX, intents=intents)


# Runs once, before the bot connects.
@client.event
async def setup_hook():
    # Load cogs
    for path in sorted((BACKEND_DIR / 'cogs').glob('*.py')):
        if path.stem in DISABLED_COGS:
            print(f'Turned off: {path.stem}')
            continue
        try:
            await client.load_extension(f'cogs.{path.stem}')
            print(f'Loaded cog: {path.stem}')
        except Exception as e:
            print(f'Failed to load {path.stem}: {e}')

    # Sync slash commands
    try:
        synced = await client.tree.sync()
        print(f'Synced {len(synced)} global commands')
    except Exception as e:
        print(f'Error syncing global commands: {e}')


# Can run again whenever the bot reconnects.
@client.event
async def on_ready():
    # Send Stats to API. 
    api.update_bot_stats(client)
    print(f"✅ Bot is live. Logged in as {client.user}")


# This syncs the bot comamnds when a bot joins a new server, rather than having to wait an hour. 
@client.event
async def on_guild_join(guild):
    try:
        client.tree.copy_global_to(guild=guild)
        synced = await client.tree.sync(guild=guild)
        print(f'Synced {len(synced)} commands to new guild {guild.id} ({guild.name})')
    except Exception as e:
        print(f'Error syncing commands for new guild {guild.id}: {e}')


# /forcesync command to force syncing in the event of an error.
@client.command()
@commands.is_owner()
async def forcesync(ctx):
    client.tree.copy_global_to(guild=ctx.guild)
    synced = await client.tree.sync(guild=ctx.guild)
    await ctx.send(f"Synced {len(synced)} commands to this server.")


# ======================================
# Entry Point (please don't touch this!)
# ======================================
if __name__ == "__main__":
    flask_thread = Thread(target=api.run_flask)
    flask_thread.daemon = True
    flask_thread.start()
    
    client.run(DISCORD_TOKEN)
