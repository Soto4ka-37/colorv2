from modules.config import cfg
from .db import Database
from .colorTable import ColorTableManager
from .guildWhitelistTable import GuildWhitelistTableManager

db = Database(cfg.DB_PATH)
colorTable = ColorTableManager(db)
guildWhitelistTable = GuildWhitelistTableManager(db)