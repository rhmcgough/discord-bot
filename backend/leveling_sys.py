import aiosqlite

# =================================
# Initialize the Database & check
# =================================
async def init_db():
    async with aiosqlite.connect("level.db") as connect:
        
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
    async with aiosqlite.connect("level.db" ) as connect:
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
    async with aiosqlite.connect("level.db") as connect:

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
    async with aiosqlite.connect("level.db") as connect:
        async with connect.execute("SELECT UserId, Level, Xp FROM GuildUsers WHERE GuildId = ? ORDER BY Level DESC, Xp DESC LIMIT ?", (GuildId, limit)) as cursor:
            return await cursor.fetchall()


# Add user to the database
async def auto_user(GuildId, UserId):
    async with aiosqlite.connect("level.db") as connect:
        
        # Add the user to the data base
        await connect.execute("INSERT OR IGNORE INTO GuildUsers (GuildId, UserId) VALUES (?, ?)", (GuildId, UserId))

        # save changes
        await connect.commit()


# Delete User from Database
async def auto_delete(GuildId, UserId):
    async with aiosqlite.connect("level.db") as connect:
        # delete the user from Database
        await connect.execute("DELETE FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId))
        await connect.commit()


# function to return level and xp for printing
async def print_level(GuildId, UserId):
    async with aiosqlite.connect("level.db") as connect:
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
    async with aiosqlite.connect("level.db") as connect:
        async with connect.execute("SELECT UserId FROM GuildUsers WHERE GuildId = ? AND UserId = ?", (GuildId, UserId)) as cursor:
        
            # check if the user exists first before updating
            if await cursor.fetchone():
                await connect.execute("UPDATE GuildUsers SET Xp = 0, Level = 1 WHERE GuildId = ? AND UserId = ?", (GuildId, UserId))

                await connect.commit()