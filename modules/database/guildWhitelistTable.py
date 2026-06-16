from .db import Database

class GuildWhitelistTableManager:
    def __init__(self, db: Database):
        self.db = db

    # Запись
    async def addRole(self, guild_id: int, role_id: int):
        await self.db.execute_write("""
            INSERT INTO guild_whitelist_roles (guild_id, role_id)
            VALUES (?, ?)
        """, (guild_id, role_id))

    async def removeRole(self, guild_id: int, role_id: int):
        await self.db.execute_write(
            "DELETE FROM guild_whitelist_roles WHERE guild_id = ? AND role_id = ?;",
            (guild_id, role_id)
        )

    async def removeGuild(self, guild_id: int):
        await self.db.execute_write(
            "DELETE FROM guild_whitelist_roles WHERE guild_id = ?;",
            (guild_id,)
        )
        
    # Чтение
    async def getAllByGuild(self, guild_id: int) -> tuple[int, ...]:
        rows = await self.db.fetchall_read(
            "SELECT role_id FROM guild_whitelist_roles WHERE guild_id = ?;",
            (guild_id,)
        )
        return tuple(row[0] for row in rows)

    async def roleInGuild(self, guild_id: int, role_id: int) -> bool:
        row = await self.db.fetchone_read(
            "SELECT 1 FROM guild_whitelist_roles WHERE guild_id = ? AND role_id = ? LIMIT 1;",
            (guild_id, role_id)
        )
        return row is not None