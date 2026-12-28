# reaction_roles.py
# 
# Allows for users to configure emoji reactions to allow for roles to be added.
# Can use either the bot to message via embed or an existing user message.
#
import discord
from discord import app_commands
from discord.ext import commands
import aiosqlite  # NEW: replaces json -- this is the async SQLite driver
from config import DATA_DIR


DB_PATH = DATA_DIR / 'reaction_roles.db'  # NEW: SQLite file instead of reaction_roles.json
 
 
class reaction_roles(commands.Cog):
    def __init__(self, client):
        self.client = client
        self.db = None


    # Loading cog here. Changed to this to ensure that the DB opens safely. 
    async def cog_load(self):
        self.db = await aiosqlite.connect(DB_PATH)


        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS reaction_roles (
                guild_id   INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                emoji      TEXT    NOT NULL,
                role_name  TEXT    NOT NULL,
                PRIMARY KEY (message_id, emoji)
            )
        """)
        await self.db.commit()
        print(f"[reaction_roles.py] Connected to {DB_PATH}")
 
    # Close the DB if the cog goes offline. 
    async def cog_unload(self):
        if self.db:
            await self.db.close()
 
    @commands.Cog.listener()
    async def on_ready(self):
        print(f"[reaction_roles.py] Reaction Roles initiated.")


# =================================
# Creating Embed + Adding Reactions
# =================================    
 
    # reaction_role()
    # 
    # embeds a message and stores reaction emojis in a json file. 
    #
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.command(name="reactionrole", description="Create a custom roles embed")
    @app_commands.describe(
        title="Title of the embed",
        description="Description text for the embed"
    )
    async def reaction_role(self, interaction: discord.Interaction, title: str, description: str):
        # Check if the user has admin permissions
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("This command requires admin permissions.", ephemeral=True)
            return
        
        # Discord requires something to respond within three seconds of it being called. 
        # There's not really a way to make any of this quicker. This ephermeral stops discord
        # from stopping a function before it completes
        await interaction.response.defer(ephemeral=True)
        
        embed = discord.Embed(title=title, description=description, color=discord.Color.blurple())
        message = await interaction.channel.send(embed=embed)

 
        self.client.dispatch('log_action', interaction.guild_id, f'Created new reaction roles instance with message {message.id}')
        await interaction.followup.send(
            f"Reaction role message created!\n"
            f"Message ID: `{message.id}`\n\n"
            f"To add roles, use `/addrole {message.id}` to add emoji-role pairs.",
            ephemeral=True
        )
 
    # add_role
    #
    # I configured this so that you can add and remove reactions from both bot and user messages. 
    # You can use either the bot embed, or a user message. Use a bot embed for something permanent (i.e. colors)
    # and use this one for something temporary (games, attending events, etc.)
    #
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.command(name="addrole", description="Add an emoji-role pair to a reaction role message")
    @app_commands.describe(
        message_id="The ID of the reaction role message",
        emoji="The emoji to use",
        role="The role to assign"
    )
    async def add_role(self, interaction: discord.Interaction, message_id: str, emoji: str, role: discord.Role):
        
        # Checks if the user is an admin 
        if not interaction.user.guild_permissions.administrator:
            await interaction.response.send_message("This command requires admin permissions.", ephemeral=True)
            return
        
        # Stops admins giving themselves a role above their own
        if interaction.user != interaction.guild.owner and role >= interaction.user.top_role:
            await interaction.response.send_message("You can only add roles that are lower than your own.", ephemeral=True)
            return

        try:
            msg_id = int(message_id)
 
            try:            
                message = await interaction.channel.fetch_message(msg_id)
            
            # Wrong channel 
            except discord.NotFound:
                await interaction.response.send_message("Message could not be found in this channel. Ensure that you are running this comamnd in the same channel as your reaction roles message.", ephemeral=True)
                return
            
            await message.add_reaction(emoji)



            await self.db.execute("""
                INSERT OR REPLACE INTO reaction_roles (guild_id, message_id, emoji, role_name)
                VALUES (?, ?, ?, ?)
            """, (interaction.guild_id, msg_id, emoji, role.name))
            await self.db.commit()
 
            self.client.dispatch('log_action', interaction.guild_id, f'Added an emoji for {role.mention} to {message_id}')
            await interaction.response.send_message(f"Successfully added {emoji} -> {role.mention}", ephemeral=True)
 
        # Wrong message ID
        except ValueError:
            await interaction.response.send_message("Message ID invalid. Check the message ID of your reaction message and try again.", ephemeral=True)
        
        # Permissions Error ( This should never run on my bot. If you are using this source code, make sure your bot has admin priveleges in the discord dev portal. )
        except discord.Forbidden:
            await interaction.response.send_message("ERROR: Bot does not have permissions to add reactions.", ephemeral=True)
        
        # Unknown
        except Exception as e:
            await interaction.response.send_message(f"ERROR: Unknown error occured: {str(e)}", ephemeral=True)
 
# =================================
# Add / Remove Roles
# =================================    
    #
    # Had to switch to raw reactions to make this work when the bot turns off and on again. 
    # 
    # In order to use the raw reactions, I have to use the payload data type.
    # Documentation of the data structure is here
    # https://discord.com/developers/docs/topics/rpc#payloads
    #
    
    
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        
        # Checks if the user is a bot or itself
        if payload.user_id == self.client.user.id:
            return
        
        # Checks if the message is a dm
        guild = self.client.get_guild(payload.guild_id)
        if not guild:
            return
        
        # Error message. Replaced old has_attr() function. 
        if not self.db:
            print(f"[reaction_roles.py] self.db not set in on_raw_reaction_add(). Check program for logic errors and/or restart the bot")
            return
        

        async with self.db.execute("""
            SELECT emoji, role_name FROM reaction_roles
            WHERE guild_id = ? AND message_id = ?
        """, (payload.guild_id, payload.message_id)) as cursor:
            reaction_role_map = dict(await cursor.fetchall())
 
        if not reaction_role_map:
            return
            
        emoji = str(payload.emoji)
 
        if emoji in reaction_role_map:
            role_name = reaction_role_map[emoji]
            role = discord.utils.get(guild.roles, name=role_name)
            member = guild.get_member(payload.user_id)
 
            if role and member:
                await member.add_roles(role)
                self.client.dispatch('log_action', payload.guild_id, f'Assigned {role.name} to {member}')
                print(f'[reaction_roles.py] Assigned {role.name} to {member}')
 
    #
    # on_raw_reaction_remomve
    #   
    # All the early escapes are the exact same as on_raw_reaction_add
    # 
 
    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        
        if payload.user_id == self.client.user.id:
            return
            
        guild = self.client.get_guild(payload.guild_id)
        if not guild:
            return
        
        if not self.db:
            print(f"[reaction_roles.py] self.db not set in on_raw_reaction_remove(). Check program for logic errors and/or restart the bot")
            return 
        
        # NEW: same query swap as on_raw_reaction_add.
        async with self.db.execute("""
            SELECT emoji, role_name FROM reaction_roles
            WHERE guild_id = ? AND message_id = ?
        """, (payload.guild_id, payload.message_id)) as cursor:
            reaction_role_map = dict(await cursor.fetchall())
 
        if not reaction_role_map:
            return
            
        emoji = str(payload.emoji)
 
        if emoji in reaction_role_map:
            role_name = reaction_role_map[emoji]
            role = discord.utils.get(guild.roles, name=role_name)
            member = guild.get_member(payload.user_id)
            
            if role and member:
                await member.remove_roles(role)
                self.client.dispatch('log_action', payload.guild_id, f'Removed {role.name} to {member}')
                print(f"[reaction_roles.py] Removed {role_name} from {member}")
 
async def setup(client):
    await client.add_cog(reaction_roles(client))
