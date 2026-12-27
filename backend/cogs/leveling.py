import aiosqlite
import discord
from discord.ext import commands
from discord.ext.commands import has_permissions, MissingPermissions
from config import COMMAND_PREFIX, DATA_DIR, XP_PER_MESSAGE

DB_PATH = DATA_DIR / "level.db"

# =================================
# Initialize the Database & check
# =================================
async def init_db():
    async with aiosqlite.connect(DB_PATH) as connect:
        
        await connect.execute("""
            CREATE TABLE IF NOT EXISTS GuildUsers (
                GuildId INTEGER NOT NULL,
                UserId TEXT NOT NULL,
                Xp INT DEFAULT 0,
                Level INT DEFAULT 1,
                PRIMARY KEY (GuildId, UserId)
            )
        """)

        # save the changes
        await connect.commit()

        # check if the table is created
        async with connect.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='GuildUsers'") as cursor:
            table = await cursor.fetchone()

            if table:
                print("✅ GuildUsers table exists")
            else:
                print("❌ GuildUsers table not found!")

# fetch the users level requirement
async def req_xp(GuildId, UserId):
    async with aiosqlite.connect(DB_PATH) as connect:
        async with connect.execute("SELECT Level FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId)) as cursor:
            result = await cursor.fetchone()

            if result:
                level = result[0]
                return 100 * (level ** 2)


# =================================
# Add XP to User in Database
# =================================
async def add_xp(GuildId, UserId, Amount):
    # Open a connection to the database for this operation
    async with aiosqlite.connect(DB_PATH) as connect:

        # retrieve the xp and level for this user in this server
        async with connect.execute("SELECT Xp, Level FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId)) as cursor:
            result = await cursor.fetchone()     # fetch one row from the query

            # new users start at 0 XP, level 1
            Xp, Level = result or (0, 1)
            prev_level = Level
            Xp += Amount

            # create a level-up depending on the amount of XP required
            while Xp >= 100 * (Level ** 2):
                Xp -= 100 * (Level ** 2)
                Level += 1

            # add the user, or update them if they already exist
            await connect.execute("INSERT OR REPLACE INTO GuildUsers (GuildId, UserId, Xp, Level) VALUES (?, ?, ?, ?)", (GuildId, UserId, Xp, Level))

            await connect.commit()
        
        return prev_level, Level



# ==================================
# Helper function for leveled_up
# =================================
async def check_levelup(message, prev_level, curr_level):
    if prev_level < curr_level:
        await message.channel.send(f"🎉 {message.author.mention} has leveled up to **Level {curr_level}!**")


# =======================
# Print out a LeaderBoard
# =======================
async def Leaderboard(GuildId, limit = 10):
    async with aiosqlite.connect(DB_PATH) as connect:
        async with connect.execute("SELECT UserId, Level, Xp FROM GuildUsers WHERE GuildId = ? ORDER BY Level DESC, Xp DESC LIMIT ?", (GuildId, limit)) as cursor:
            return await cursor.fetchall()


# Add user to the database
async def auto_user(GuildId, UserId):
    async with aiosqlite.connect(DB_PATH) as connect:
        
        # Add the user to the data base
        await connect.execute("INSERT OR IGNORE INTO GuildUsers (GuildId, UserId) VALUES (?, ?)", (GuildId, UserId))

        # save changes
        await connect.commit()


# Delete User from Database
async def auto_delete(GuildId, UserId):
    async with aiosqlite.connect(DB_PATH) as connect:
        # delete the user from Database
        await connect.execute("DELETE FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId))
        await connect.commit()


# function to return level and xp for printing
async def print_level(GuildId, UserId):
    async with aiosqlite.connect(DB_PATH) as connect:
        async with connect.execute("SELECT Xp, Level FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId)) as cursor:
            results = await cursor.fetchone()
            
            # check if results returned something
            if results: 
                xp, level = results
                return xp, level
            else:
                return None, None
            
            

# function for Resetting level
async def reset_level(GuildId, UserId):
    async with aiosqlite.connect(DB_PATH) as connect:
        async with connect.execute("SELECT UserId FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId)) as cursor:
        
            # check if the user exists first before updating
            if await cursor.fetchone():
                await connect.execute("UPDATE GuildUsers SET Xp = 0, Level = 1 WHERE GuildId = ? AND UserId = ?", (GuildId, UserId))

                await connect.commit()


# =================================
# Commands + Events
# =================================
class Leveling(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # initialize database when the cog loads
    async def cog_load(self):
        await init_db()

    @commands.command()
    @commands.guild_only()
    async def level(self, ctx):
        user_id = str(ctx.author.id)
        xp, level = await print_level(ctx.guild.id, user_id)
        needed_xp = await req_xp(ctx.guild.id, user_id)

        embed = discord.Embed(
            title=f"{ctx.author.display_name}'s Level Info",
            color=discord.Color.blue()
        )
        embed.add_field(name="Level", value=level, inline=True)
        embed.add_field(name="XP", value=f"{xp} / {needed_xp}", inline=True)
        embed.set_footer(text="💬 Keep chatting to earn more XP! 💬")
        await ctx.send(embed=embed)

    @commands.command()
    @commands.guild_only()
    async def leaderboard(self, ctx):
        top_users = await Leaderboard(ctx.guild.id, limit=10)

        if not top_users:
            await ctx.send("No users found in the leaderboard.")
            return

        embed = discord.Embed(title="🏆 Leaderboard", color=discord.Color.gold())
        for i, (user_id, level, xp) in enumerate(top_users, start=1):
            member = ctx.guild.get_member(int(user_id))
            name = member.display_name if member else f"User ID {user_id}"
            embed.add_field(name=f"{i}. {name}", value=f"Level {level} | XP {xp}", inline=False)

        await ctx.send(embed=embed)

    @commands.command()
    @has_permissions(administrator=True)
    async def reset(self, ctx, member: discord.Member):
        await reset_level(ctx.guild.id, str(member.id))
        self.bot.dispatch('log_action', ctx.guild.id, f"{ctx.author} reset {member}'s level")
        await ctx.send(f"{member.mention}'s level has been reset!")

    @reset.error
    async def reset_error(self, ctx, error):
        if isinstance(error, MissingPermissions):
            await ctx.send("❌ You do not have permission to reset levels.")

    # --- Events ---

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author == self.bot.user:
            return
        if message.content.startswith(COMMAND_PREFIX):
            return
        # DMs have no server, so there is no XP to track
        if message.guild is None:
            return

        user_id = str(message.author.id)
        prev_lvl, curr_lvl = await add_xp(message.guild.id, user_id, XP_PER_MESSAGE)
        await check_levelup(message, prev_lvl, curr_lvl)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        user_id = str(member.id)
        await auto_user(member.guild.id, user_id)

    # Also runs after a kick or ban, so moderation.py doesn't need to touch XP
    @commands.Cog.listener()
    async def on_member_remove(self, member):
        user_id = str(member.id)
        await auto_delete(member.guild.id, user_id)
        print(f"{member.display_name} has left the server.")


async def setup(bot):
    await bot.add_cog(Leveling(bot))
