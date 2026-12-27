import os
import discord
import api
from threading import Thread
from discord.ext import commands
from dotenv import load_dotenv
from config import BACKEND_DIR

# ======================================
# Configuration + Startup
# ======================================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

if TOKEN is None:
    raise ValueError("No Token Found.")


intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True
intents.guilds = True
intents.members = True


client = commands.Bot(command_prefix="/", intents=intents)


# Runs once, before the bot connects.
@client.event
async def setup_hook():
    # Load cogs
    for filename in os.listdir(BACKEND_DIR / 'cogs'):
        if filename.endswith('.py'):
            cog_name = f'cogs.{filename[:-3]}'
            try:
                await client.load_extension(cog_name)
                print(f'Loaded cog: {cog_name}')
            except Exception as e:
                print(f'Failed to load {cog_name}: {e}')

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
    
    client.run(TOKEN)