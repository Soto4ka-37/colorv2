# Модуль для подключения к системе soto4kacore
# Запускает API для общения с системой
# Автоматически собирает логи бота
import enum
import json
import os
import traceback
import aiohttp
from aiohttp import web
from disnake.ext import commands
from modules.config import cfg

class LogApiError(Exception):
    """Базовое исключение для ошибок API логирования"""

class UnauthorizedError(LogApiError):
    """401 — не найден или неверный токен"""

class ForbiddenError(LogApiError):
    """403 — недостаточно прав"""

class BadRequestError(LogApiError):
    """400 — ошибка запроса"""

class ServerError(LogApiError):
    """500 — внутренняя ошибка сервера"""

class Config:
    def __init__(self, config_path: str = 'core_connect.json') -> None:
        self._path = config_path
        self._ensure_exists()
        self._load()
        
    def _ensure_exists(self) -> None:
        if not os.path.exists(self._path):
            default_data = {
                "TOKEN": "",
                "LOG_API": "http://127.0.0.1:8080/api/log",
                "SELF_API_IP": "127.0.0.1",
                "SELF_API_PORT": 8081
            }
            with open(self._path, 'w', encoding='utf-8') as f:
                json.dump(default_data, f, ensure_ascii=False, indent=4)

    def _load(self) -> None:
        with open(self._path, encoding='utf-8') as f:
            data = json.load(f)

        self.TOKEN: str = data.get('TOKEN', '')
        self.LOG_API: str = data.get('LOG_API', '').rstrip('/')
        self.SELF_API_IP: str = data.get('SELF_API_IP', '127.0.0.1')
        self.SELF_API_PORT: int = int(data.get('SELF_API_PORT', 8081))

class LogType(enum.Enum):
    INFO = 'info'
    ERROR = 'error'
    WARNING = 'warning'

class LogApiClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url
        self.token = token
        self._session: aiohttp.ClientSession | None = None

    async def get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={'Authorization': f'Bearer {self.token}'},
                timeout=aiohttp.ClientTimeout(total=10)
            )
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    async def log_async(self, log_type: LogType, trigger: str, event: str, details: str) -> dict | None:
        if not self.base_url:
            return None
            
        payload = {
            'log_type': log_type.value,
            'trigger': trigger,
            'event': event,
            'details': details,
        }
        
        try:
            session = await self.get_session()
            async with session.post(self.base_url, json=payload) as resp:
                data = await resp.json()
                if resp.status == 200:
                    return data
                elif resp.status == 400:
                    raise BadRequestError(data.get('message'))
                elif resp.status == 401:
                    raise UnauthorizedError(data.get('message'))
                elif resp.status == 403:
                    raise ForbiddenError(data.get('message'))
                elif resp.status >= 500:
                    raise ServerError(data.get('message'))
                else:
                    raise LogApiError(f'Неожиданный код ответа {resp.status}: {data}')
        except aiohttp.ClientError as e:
            print(f'[Логгер] Ошибка сети при отправке лога: {e}')
        except LogApiError as e:
            print(f'[Логгер] Ошибка API: {e}')
        except Exception as e:
            print(f'[Логгер] Непредвиденная ошибка: {e}')
        return None

class CoreConnectCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.cfg = Config()
        self.logger = LogApiClient(self.cfg.LOG_API, self.cfg.TOKEN)
        
        self.web_app = web.Application()
        self.web_app.router.add_get('/stats', self.stats_endpoint)
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None

        self.original_on_error = bot.on_error
        bot.on_error = self.custom_on_error

    async def custom_on_error(self, event_method: str, *args, **kwargs):
        """Подмененный глобальный on_error"""
        err_trace = traceback.format_exc()
        
        bot_name = self.bot.user.name if self.bot.user else "Unknown"
        await self.logger.log_async(
            log_type=LogType.ERROR, 
            trigger=bot_name, 
            event=event_method, 
            details=err_trace
        )
        
        await self.original_on_error(event_method, *args, **kwargs)

    async def cog_load(self):
        self.bot.loop.create_task(self.start_web_server())

    def cog_unload(self):
        """Вызывается при выгрузке кога (reload). Гасим сервер, сессию и возвращаем on_error."""
        self.bot.loop.create_task(self.stop_web_server())
        self.bot.loop.create_task(self.logger.close())
        
        self.bot.on_error = self.original_on_error

    async def start_web_server(self):
        self.runner = web.AppRunner(self.web_app)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, self.cfg.SELF_API_IP, self.cfg.SELF_API_PORT)
        try:
            await self.site.start()
            print(f'[CoreConnect] Внутреннее API запущено на {self.cfg.SELF_API_IP}:{self.cfg.SELF_API_PORT}')
        except OSError as e:
            print(f'[CoreConnect] ОШИБКА ЗАПУСКА: Порт {self.cfg.SELF_API_PORT} занят другим процессом! ({e})')

    async def stop_web_server(self):
        if self.site:
            await self.site.stop()
        if self.runner:
            await self.runner.cleanup()
        print('[CoreConnect] Внутреннее API остановлено.')

    async def stats_endpoint(self, request: web.Request):
        try:
            servers = len(self.bot.guilds)
            members = sum(guild.member_count or 0 for guild in self.bot.guilds)
            
            ping = None
            if self.bot.latency != float('inf'):
                ping = int(self.bot.latency * 1000)
                
            return web.json_response({
                "bot": self.bot.user.name if self.bot.user else "Starting...",
                "servers": servers,
                "members": members,
                "ping": ping
            }, status=200)
        except Exception as e:
            return web.json_response({'error': 'Internal Server Error', 'message': str(e)}, status=500)

    @commands.Cog.listener('on_ready')
    async def on_ready(self):
        await self.logger.log_async(
            log_type=LogType.INFO, 
            event='on_ready', 
            details='Соединение установлено, бот готов к работе', 
            trigger=self.bot.user.name
        )

def setup(bot: commands.Bot):
    if not cfg.ENABLE_CORE_CONNECT:
        return
    bot.add_cog(CoreConnectCog(bot))