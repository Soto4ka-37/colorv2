try:
    import winuvloop
    winuvloop.install()
except ImportError:
    pass

try:
    import aiohttp
    import zlib_ng.zlib_ng as _zng
    if hasattr(aiohttp, "set_zlib_backend"):
        aiohttp.set_zlib_backend(_zng)
except ImportError:
    pass

import disnake
from disnake.ext import commands
from modules.config import cfg
from modules.database import db
from disnake.ext import commands
import disnake
import asyncio
import os

intents = disnake.Intents.none()
intents.guild_messages = True
intents.message_content = True
intents.guilds = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents, owner_id=cfg.OWNER, help_command=None)

async def prepare():
    """Подготовка перед запуском бота"""
    await db.init()
    bot.i18n.load('locale')

    # Загрузка модулей с поддержкой пакетов (Папка с __init__)
    for item in os.listdir("cogs"):
        if item.startswith("__"): # игнор кеша
            continue
            
        if os.path.isdir(f"cogs/{item}"):
            bot.load_extension(f"cogs.{item}")
            
        elif item.endswith(".py"):
            bot.load_extension(f"cogs.{item[:-3]}")

async def shutdown():
    """Корректное завершение"""
    print('Завершение работы')
    await db.close()

if __name__ == "__main__":
    try:
        # Подготавливаемся к запуску
        asyncio.run(prepare())
        # Запуск
        bot.run(cfg.get_token())
        
    finally:
        # Правильно завершаем работу бота
        asyncio.run(shutdown())
