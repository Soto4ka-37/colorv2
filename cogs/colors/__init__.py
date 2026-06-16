from .commands import ColorCommandsCog
from .events import ClearOnLeaveCog

def setup(bot):
    bot.add_cog(ColorCommandsCog(bot))
    bot.add_cog(ClearOnLeaveCog(bot))