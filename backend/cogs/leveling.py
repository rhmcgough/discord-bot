'''

# Commented everythinng out while I figure out how to refactor everything. 


import discord
from discord.ext import commands
from discord.ext.commands import has_permissions, MissingPermissions
import leveling_sys as lvl

class Leveling(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def level(self, ctx):
        user_id = str(ctx.author.id)
        xp, level = await lvl.print_level(user_id)
        req_xp = await lvl.req_xp(user_id)

        embed = discord.Embed(
            title=f"{ctx.author.display_name}'s Level Info",
            color=discord.Color.blue()
        )
        embed.add_field(name="Level", value=level, inline=True)
        embed.add_field(name="XP", value=f"{xp} / {req_xp}", inline=True)
        embed.set_footer(text="💬 Keep chatting to earn more XP! 💬")
        await ctx.send(embed=embed)

    @commands.command()
    async def leaderboard(self, ctx):
        top_users = await lvl.Leaderboard(limit=10)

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
        await lvl.reset_level(member.id)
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
        if message.content.startswith("/"):
            return

        user_id = str(message.author.id)
        prev_lvl, curr_lvl = await lvl.add_xp(user_id, 10)
        await lvl.check_levelup(message, prev_lvl, curr_lvl)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        user_id = str(member.id)
        await lvl.auto_user(user_id)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        user_id = str(member.id)
        await lvl.auto_delete(user_id)
        print(f"{member.display_name} has left the server.")


async def setup(bot):
    await bot.add_cog(Leveling(bot))

'''