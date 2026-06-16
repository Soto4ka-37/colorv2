import asyncio
import datetime
import random
import aiohttp
import bs4
import disnake
from disnake.ext import commands

from modules.config import cfg, emoji
from .storage import cfg_rj

class AnekdotEveryDay():
    def __init__(self):
        self.runned = False
            
    async def getAnekdot(self):
        url = 'https://anekdot.ru/random/anekdot'
        headers = {"User-Agent": "Firefox"}
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                web = await response.text()

        bs = bs4.BeautifulSoup(web, "lxml")
        result = str(bs.find_all(class_="topicbox")[1].find(class_="text"))
        text = result.replace("br/", "\n").split(">")
        text[0] = ""
        text = ''.join(text).split("<")
        text[-1] = ""
        return ''.join(text)
    
    async def start(self, bot: commands.Bot):
        if self.runned:
            return
        await bot.wait_until_ready()
        self.runned = True
        if cfg_rj.isAnecdotAtDay():
            now = datetime.datetime.now(datetime.timezone.utc)
            tomorrow = (now + datetime.timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
            next = (tomorrow - now).total_seconds()
            await asyncio.sleep(next)

        while True:
            for channel_id in cfg_rj.getAnekdotChannels():
                try:
                    channel = await bot.fetch_channel(channel_id)
                except disnake.NotFound:
                    continue
                now = datetime.datetime.now(datetime.timezone.utc)
                try:
                    anekdot = await self.getAnekdot()
                        
                    # Время до след дня
                    tomorrow = (now + datetime.timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
                    next = (tomorrow - now).total_seconds()
                    
                    if not channel.permissions_for(channel.guild.me).send_messages:
                        continue
                    
                    message = await channel.send(embed=disnake.Embed(description=f'# Смешнявка 🤣🤣😂🤣💀🤣\n```\n{anekdot}```\n**Следующий: <t:{int(tomorrow.timestamp())}:R>**',color=cfg.MAIN_COLOR),
                                                        components=[disnake.ui.Button(style=disnake.ButtonStyle.blurple, label='Ещё хачу', custom_id='reroll_anekdot', emoji=emoji.DICE)])
                    try:
                        await message.add_reaction('✅')
                        await message.add_reaction('🤌')
                        await message.add_reaction('🤣')
                        await message.add_reaction('💀')
                    except Exception as e:
                        pass
                except Exception as e:
                        await asyncio.sleep(10)
                        continue

            cfg_rj.setLastAnekdotDay()
            await asyncio.sleep(next)

class RandomMessageSender:
    def __init__(self):
        self.messages = []
        self.running = False

    def AddMessage(self, text, weight):
        self.messages.append((text, weight))

    async def start(self, bot: commands.Bot):
        if self.running: return
        self.running = True
        while self.running:
            await asyncio.sleep(random.randint(18000, 36000))
            if not self.messages: continue
            
            for channel_id in cfg_rj.getRandomMessages():
                try:
                    channel = await bot.fetch_channel(channel_id)
                    if not channel.permissions_for(channel.guild.me).send_messages: continue
                    message = random.choices(self.messages, weights=[w for _, w in self.messages])[0][0]
                    await channel.send(message)
                except:
                    continue

    def stop(self):
        self.running = False

anekdot = AnekdotEveryDay()
random_message_sender = RandomMessageSender()