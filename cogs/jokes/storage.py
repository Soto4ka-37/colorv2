import json
import datetime
import random
import disnake

class Config():
    def __init__(self) -> None:
        self._file = 'rej_cfg.json'
        self._cfg: dict = {}

    def _getDataString(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        return f'{now.day}.{now.month}.{now.year}'

    def load(self):
        try:
            with open(self._file, 'r', encoding='utf-8') as f:
                self._cfg = json.load(f)
        except FileNotFoundError:
            self._cfg = {'guilds': [], 'random_messages': [], 'anecdot': [], 'last_anecdot': None, 'smirk': [], 'blacklist': []}            
    def save(self):
        with open(self._file, 'w', encoding='utf-8') as f:
            json.dump(self._cfg, f, indent=4, ensure_ascii=False)

    def getGuilds(self): return self._cfg.get('guilds', [])
    def addGuild(self, guild_id: int):
        if guild_id not in self._cfg.get('guilds', []):
            self._cfg.setdefault('guilds', []).append(guild_id)
            self.save()
    def removeGuild(self, guild_id: int):
        if guild_id in self._cfg.get('guilds', []):
            self._cfg['guilds'].remove(guild_id)
            self.save()

    def getRandomMessages(self): return self._cfg.get('random_messages', [])
    def addRandomMessage(self, message: int):
        if message not in self._cfg.get('random_messages', []):
            self._cfg.setdefault('random_messages', []).append(message)
            self.save()
    def removeRandomMessage(self, message: int):
        if message in self._cfg.get('random_messages', []):
            self._cfg['random_messages'].remove(message)
            self.save()

    def getAnekdotChannels(self): return self._cfg.get('anecdot', [])
    def addAnekdotChannel(self, channel_id: int):
        if channel_id not in self._cfg.get('anecdot', []):
            self._cfg.setdefault('anecdot', []).append(channel_id)
            self.save()
    def removeAnekdotChannel(self, channel_id: int):
        if channel_id in self._cfg.get('anecdot', []):
            self._cfg['anecdot'].remove(channel_id)
            self.save()

    def getSmirkGuilds(self): return self._cfg.get('smirk', [])
    def addSmirkGuild(self, guild_id: int):
        if guild_id not in self._cfg.get('smirk', []):
            self._cfg.setdefault('smirk', []).append(guild_id)
            self.save()
    def removeSmirkGuild(self, guild_id: int):
        if guild_id in self._cfg.get('smirk', []):
            self._cfg['smirk'].remove(guild_id)
            self.save()

    def setLastAnekdotDay(self):
        self._cfg['last_anecdot'] = self._getDataString()
        self.save()
    def isAnecdotAtDay(self):
        return self._cfg.get('last_anecdot') == self._getDataString()

    def getBlacklist(self): return self._cfg.get('blacklist', [])
    
    def addBlacklist(self, user_id: int):
        if user_id not in self._cfg.get('blacklist', []):
            self._cfg.setdefault('blacklist', []).append(user_id)
            self.save()
            
    def removeBlacklist(self, user_id: int):
        if user_id in self._cfg.get('blacklist', []):
            self._cfg['blacklist'].remove(user_id)
            self.save()

class MarkusAnalytics:
    def __init__(self) -> None:
        self._file = 'markus.json'
        self._cfg: dict = {}

    def load(self):
        try:
            with open(self._file, 'r', encoding='utf-8') as f:
                self._cfg = json.load(f)
        except FileNotFoundError:
            self._cfg = {'author': 1249487197334278218, 'data': []}
            self.save()

    def save(self):
        with open(self._file, 'w', encoding='utf-8') as f:
            json.dump(self._cfg, f, indent=4, ensure_ascii=False)

    def tryAdd(self, message: disnake.Message):
        if message.author.id != self._cfg.get('author'):
            return

        text = message.content.strip()
        if not (55 <= len(text) <= 250 and '\n' not in text and len(text.split()) >= 6 
                and 'http://' not in text and 'https://' not in text and not text.startswith(('!', '/', '.', '?'))):
            return

        if any(item[0] == text for item in self._cfg['data']):
            return

        self._cfg['data'].append([text, int(datetime.datetime.now().timestamp()), message.jump_url])
        self.save()

    def getRandom(self) -> list:
        return random.choice(self._cfg['data'])

cfg_rj = Config()
cfg_rj.load()

markus_analitics = MarkusAnalytics()
markus_analitics.load()