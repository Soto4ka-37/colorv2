import datetime
from modules.color import Color
from .db import Database
from .dataClasses import DataColor

class ColorTableManager:
    def __init__(self, db: Database):
        self.db = db

    # Запись
    async def addRole(self, guild_id: int, user_id: int, role_id: int, color: Color):
        await self.db.execute_write("""
            INSERT INTO colors (guild_id, user_id, role_id, color, timestamp)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id, role_id)
            DO UPDATE SET color=excluded.color;
        """, (guild_id, user_id, role_id, color.hex, datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")))

    async def removeUser(self, guild_id: int, user_id: int):
        await self.db.execute_write(
            "DELETE FROM colors WHERE guild_id = ? AND user_id = ?;",
            (guild_id, user_id)
        )

    async def removeRole(self, guild_id: int, role_id: int):
        await self.db.execute_write(
            "DELETE FROM colors WHERE guild_id = ? AND role_id = ?;",
            (guild_id, role_id)
        )

    async def removeGuild(self, guild_id: int):
        await self.db.execute_write(
            "DELETE FROM colors WHERE guild_id = ?;",
            (guild_id,)
        )
        
    async def removeAllInGuild(self, guild_id: int):
        await self.db.execute_write(
            "DELETE FROM colors WHERE guild_id = ?;",
            (guild_id,)
        )

    # Чтение
    async def getAllMembersWithColor(self, guild_id: int) -> tuple[int, ...]:
        rows = await self.db.fetchall_read(
            "SELECT user_id FROM colors WHERE guild_id = ?;",
            (guild_id,)
        )
        return tuple(row[0] for row in rows)
    
    async def getAllByUser(self, guild_id: int, user_id: int) -> tuple[DataColor, ...]:
        rows = await self.db.fetchall_read(
            "SELECT role_id, color FROM colors WHERE guild_id = ? AND user_id = ?;",
            (guild_id, user_id)
        )
        return tuple(DataColor(*row) for row in rows)

    async def getLastByUser(self, guild_id: int, user_id: int) -> DataColor | None:
        row = await self.db.fetchone_read(
            """
            SELECT role_id, color 
            FROM colors 
            WHERE guild_id = ? AND user_id = ? 
            ORDER BY timestamp DESC 
            LIMIT 1;
            """,
            (guild_id, user_id)
        )
        if row is None:
            return None
        return DataColor(*row)

    async def getByUser(self, guild_id: int, user_id: int, role_id: int) -> DataColor | None:
        row = await self.db.fetchone_read(
            "SELECT color FROM colors WHERE guild_id = ? AND user_id = ? AND role_id = ?;",
            (guild_id, user_id, role_id)
        )
        if row is None:
            return None
        return DataColor(role_id, row[0])