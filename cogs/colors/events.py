import disnake
from disnake.ext import commands
from modules.database import colorTable
from .roles import removeUserRoles

class ClearOnLeaveCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        
    @commands.Cog.listener('on_member_remove')
    async def removeColor(self, member: disnake.Member):
        await removeUserRoles(member.guild, member.id)

    @commands.Cog.listener('on_ready')
    async def clearLeavedAtOffline(self):
        for guild in self.bot.guilds:
            user_ids = await colorTable.getAllMembersWithColor(guild.id)
            for user_id in user_ids:
                if guild.get_member(user_id) is None:
                    await removeUserRoles(guild, user_id)