import aiosqlite

class Database:
    def __init__(self, path: str):
        self.path = path
        self.db_write: aiosqlite.Connection | None = None
        self.db_read: aiosqlite.Connection | None = None
        self.activated = False

    async def init(self):
        """Инициализация базы данных и включение WAL режима."""
        # Соединение для записи
        self.db_write = await aiosqlite.connect(self.path)
        await self.db_write.execute("PRAGMA journal_mode=WAL;")
        await self.db_write.execute("PRAGMA foreign_keys=ON;")

        # Соединение для чтения
        self.db_read = await aiosqlite.connect(self.path)
        await self.db_read.execute("PRAGMA foreign_keys=ON;")

        if not self.activated:
            await self.create_tables()
            self.activated = True

    async def close(self):
        """Закрытие соединений."""
        if self.db_write:
            await self.db_write.close()
            self.db_write = None
        if self.db_read:
            await self.db_read.close()
            self.db_read = None

    async def create_tables(self):
        """Создание таблиц и индексов."""
        assert self.db_write is not None
        await self.db_write.execute("""
            CREATE TABLE IF NOT EXISTS colors (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                color TEXT NOT NULL,
                timestamp TEXT,
                PRIMARY KEY (guild_id, user_id, role_id)
            );
        """)
        
        await self.db_write.execute("""
            CREATE TABLE IF NOT EXISTS guild_whitelist_roles (
                guild_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, role_id)
            );
        """)
        
        await self.db_write.execute(
            "CREATE INDEX IF NOT EXISTS idx_guild_role ON colors(guild_id, role_id);"
        )
        await self.db_write.execute(
            "CREATE INDEX IF NOT EXISTS idx_guild ON colors(guild_id);"
        )
        await self.db_write.commit()

    # Методы для записи
    async def execute_write(self, query: str, params: tuple = ()) -> aiosqlite.Cursor:
        """Выполнить INSERT/UPDATE/DELETE с локальным коммитом."""
        assert self.db_write is not None
        cursor = await self.db_write.execute(query, params)
        await self.db_write.commit()
        return cursor

    # Методы для чтения
    async def fetchall_read(self, query: str, params: tuple = ()) -> list[tuple]:
        """Выполнить SELECT и вернуть все строки."""
        assert self.db_read is not None
        cursor = await self.db_read.execute(query, params)
        return await cursor.fetchall()

    async def fetchone_read(self, query: str, params: tuple = ()) -> tuple | None:
        """Выполнить SELECT и вернуть одну строку."""
        assert self.db_read is not None
        cursor = await self.db_read.execute(query, params)
        return await cursor.fetchone()