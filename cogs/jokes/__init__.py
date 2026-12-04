from modules.config import cfg
from .cog import RejactirovanieCog

def setup(bot):
    if not cfg.ENABLE_JOKES:
        return
    bot.add_cog(RejactirovanieCog(bot))