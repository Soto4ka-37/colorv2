import disnake
import datetime
from disnake.ext import commands

from modules.config import cfg, emoji
from .storage import cfg_rj, markus_analitics
from .tasks import anekdot, random_message_sender
from .eventsCore import EventManager, Event, TriggerEvent, RandomTriggerEvent, MessageAction, ReactionAction, RandomMentionAction

class RejactirovanieCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.last_reloll_anekdot = None
        self.em = EventManager()
        self.bot.loop.create_task(self.initEvents())
        self.bot.loop.create_task(anekdot.start(bot))

    async def initEvents(self):
        await self.bot.wait_until_ready()
        em = self.em

        # События по триггеру
        trigger = RandomTriggerEvent('@everyone')
        trigger.addAction(MessageAction('@еверуоне'), 2)
        trigger.addAction(MessageAction('да щаебал свои еверуоне слать урож'), 1)
        em.addEvent(trigger)

        for word in ['режоктирование', 'режактирование']:
            trigger = RandomTriggerEvent(word)
            trigger.addAction(MessageAction(f'Воистину {word}'), 1)
            trigger.addAction(MessageAction('Режактирование головного мозга'), 1)
            em.addEvent(trigger)

        trigger = RandomTriggerEvent('рдк')
        for user_id in [511936410551451668, 1249487197334278218, 1457106802935074957, 1276556858613694476, 991098739420704768]:
            trigger.addAction(MessageAction(f'<@{user_id}> кОгДа рДк? 😏'), 1)
        em.addEvent(trigger)

        trigger = TriggerEvent('роблокс')
        trigger.addAction(MessageAction('РОБЛОКС ДЛЯ ИНВАЛИДОВ ' * 13))
        em.addEvent(trigger)

        # Случайные события
        for reaction in ['✅', '😏', '😭']:
            event = Event()
            event.addAction(ReactionAction(reaction))
            em.addEvent(event, 3)

        messages = [
            ('@еверуоне', 1), ('✅', 2), ('кагда рдк? 🧐', 1), ('"курсед пижорас"', 1),
            ('снят.', 1), ('режоктирование', 1), ('я никогда не промахиваюсь', 1),
            ('нэы', 2), ('дооо', 2), ('ты умрешь и тд и тп', 2),
            ('🇷🇺 zхц тыща минус семь:\n — 0:30\n@ржкт глв мзг :smirk::disguised_face::flushed::sob::thinking::pleading_face::white_check_mark: ситошка не спамь!', 1),
            ('Иван Маркус помним скорбим 🥀🥀🥀', 2), ('<:burnUA:1482492215887397017>', 1),
            ('усрiсь', 1), ('усрался', 1), ('жоброе утро', 2), ('чпокойной ночи', 2), ('мурня', 2)
        ]
        
        for msg, chance in messages:
            event = Event()
            event.addAction(MessageAction(msg))
            em.addEvent(event, chance)

        event = Event()
        event.addAction(RandomMentionAction("{mention} о приве"))

        em.addEvent(event, chance)

        # Фоновые сообщения
        random_message_sender.AddMessage('Жоброе утро', 1)   
        random_message_sender.AddMessage('Спокойной ночи', 1)
        random_message_sender.AddMessage('Антисрактив', 1)
        random_message_sender.AddMessage('Как жела?', 1)   
        random_message_sender.AddMessage('>.<', 1)


        self.bot.loop.create_task(random_message_sender.start(self.bot))

    @commands.Cog.listener('on_button_click')
    async def on_button_click(self, inter: disnake.MessageInteraction):
        if inter.component.custom_id != 'reroll_anekdot': return

        now = datetime.datetime.now(datetime.timezone.utc)
        if self.last_reloll_anekdot and self.last_reloll_anekdot + datetime.timedelta(seconds=10) > now:
            await inter.response.send_message('Один анекдот раз в 10 секунд, падажжди', ephemeral=True)
            return

        await inter.response.defer()
        message = await inter.channel.send(embed=disnake.Embed(description=f'{emoji.LOADING} Жагрузка смешнявки'))
        self.last_reloll_anekdot = now
        
        try:
            text = await anekdot.getAnekdot()
        except Exception:
            await message.edit(
                embed=disnake.Embed(
                    description='❌ Не удалось загрузить смешнявку (таймаут или ошибка сети)',
                    color=cfg.ERROR_COLOR
                )
            )
            return
        embed = disnake.Embed(description=f'# Смешнявка (Внеплановая) 🤣🤣😂🤣💀🤣\n```\n{text}```', color=cfg.MAIN_COLOR)
        embed.set_footer(icon_url=(inter.author.avatar or inter.author.default_avatar).url, text=f'Ещё хотел {inter.author.display_name}')
        await message.edit(
            embed=embed,
            components=[disnake.ui.Button(style=disnake.ButtonStyle.blurple, label='Ну ещё ещё', custom_id='reroll_anekdot', emoji=emoji.DICE)]
        )
        for r in ['✅', '🤌', '🤣', '💀']: await message.add_reaction(r)

    @commands.Cog.listener('on_message')
    async def on_message(self, message: disnake.Message):
        if not message.guild: return

        if message.guild.id in cfg_rj.getSmirkGuilds():
            try: await message.add_reaction("😏")
            except: pass
            
        if message.author.bot: return
        
        markus_analitics.tryAdd(message)
        if message.guild.id in cfg_rj.getGuilds():
            await self.em.randomCallback(message)
            await self.em.checkTriggers(message)
        
    # Смирикопокалипсикс
    @commands.is_owner()
    @commands.command('смирк')
    async def smirk(self, ctx: commands.Context):
        if ctx.guild.id not in cfg_rj.getSmirkGuilds():
            cfg_rj.addSmirkGuild(ctx.guild.id)
            return await ctx.send(
                embed=disnake.Embed(description=f'{emoji.CHECKMARK} СМИРКОПОКАЛИПСИКС АКТИВИРОВАН', color=cfg.MAIN_COLOR)
            )

        cfg_rj.removeSmirkGuild(ctx.guild.id)
        await ctx.send(
            embed=disnake.Embed(description=f'{emoji.CROSS} СМИРКОПОКАЛИПСИКС ДЕАКТИВИРОВАН', color=cfg.MAIN_COLOR)
        )
        
    # Сообщения в случайный момент в чате вкл выкл
    @commands.is_owner()
    @commands.command('спам')
    async def random_messages(self, ctx: commands.Context):
        if ctx.channel.id not in cfg_rj.getRandomMessages():
            cfg_rj.addRandomMessage(ctx.channel.id)
            return await ctx.send(
                embed=disnake.Embed(description=f'{emoji.CHECKMARK} теперь в этом чате будут сообщения в случайный момент', color=cfg.MAIN_COLOR)
            )

        cfg_rj.removeRandomMessage(ctx.channel.id)
        await ctx.send(
            embed=disnake.Embed(description=f'{emoji.CROSS} прекращаю спам =(', color=cfg.MAIN_COLOR)
        )
        
    # Делаект сервер режактированием
    @commands.is_owner()
    @commands.command('режактирование')
    async def rejactirovanie(self, ctx: commands.Context):
        if ctx.guild.id not in cfg_rj.getGuilds():
            cfg_rj.addGuild(ctx.guild.id)
            return await ctx.send(
                embed=disnake.Embed(description=f'{emoji.CHECKMARK} Теперь этот сервер режактирование', color=cfg.MAIN_COLOR)
            )

        cfg_rj.removeGuild(ctx.guild.id)
        await ctx.send(
            embed=disnake.Embed(description=f'{emoji.CROSS} РЕЖОКТИРОВАНИЕ ДЕАКТИВИРОВАНО', color=cfg.MAIN_COLOR)
        )
    
    # Ставит чат для анекдотов
    @commands.is_owner()
    @commands.command('анекдоты')
    async def anecdot_channel(self, ctx: commands.Context):
        if ctx.channel.id not in cfg_rj.getAnekdotChannels():
            cfg_rj.addAnekdotChannel(ctx.channel.id)
            return await ctx.send(
                embed=disnake.Embed(description=f'{emoji.CHECKMARK} Теперь в этом канале будут ежедневные анекдоты', color=cfg.MAIN_COLOR)
            )

        cfg_rj.removeAnekdotChannel(ctx.channel.id)
        await ctx.send(
            embed=disnake.Embed(description=f'{emoji.CROSS} Ежедневные анекдоты отключены в этом канале', color=cfg.MAIN_COLOR)
        )
    
# Переводит с языка неправильной раскладки
    @commands.command('даун', aliases=["lfey", "глупышка", "ukegsirf"])
    async def translate_layout(self, ctx: commands.Context, *, text: str = None):
        def fix_layout(source_text: str) -> str:
            eng_chars = "qwertyuiop[]asdfghjkl;'zxcvbnm,./QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>?`~@#$^&"
            rus_chars = "йцукенгшщзхъфывапролджэячсмитьбю.ЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ,ёЁ\"№;:?"

            letters_only = [ch for ch in source_text if ch.isalpha()]

            if letters_only:
                has_eng = any(ch in eng_chars for ch in letters_only)
                has_rus = any(ch in rus_chars for ch in letters_only)
                has_unknown = any(ch not in eng_chars and ch not in rus_chars for ch in letters_only)

                if has_unknown:
                    return "Я таких букв не знаю ты чо"

                if has_rus and not has_eng:
                    trans_table = str.maketrans(rus_chars, eng_chars)
                    return source_text.translate(trans_table)

            trans_table = str.maketrans(eng_chars, rus_chars)
            return source_text.translate(trans_table)

        if not text:
            if not ctx.message.reference:
                return await ctx.reply('Ты даун. Ответь на сообщение или добавь текст. Мне чо переводить?')
            original = await ctx.channel.fetch_message(ctx.message.reference.message_id)
            text = original.content
            if text == "":
                return await ctx.reply('Иди нахуй тут вообще букв нет')
            await original.reply(fix_layout(text))
        else:
            await ctx.reply(fix_layout(text))

    @commands.is_owner()
    @commands.command('чс')
    async def blacklist_toggle(self, ctx: commands.Context, member: disnake.Member):
        user_id = member.id
        
        if user_id not in cfg_rj.getBlacklist():
            cfg_rj.addBlacklist(user_id)
            await ctx.send(
                embed=disnake.Embed(
                    description=f'{emoji.CHECKMARK} Участник {member.mention} добавлен в черный список упоминаний', 
                    color=cfg.MAIN_COLOR
                )
            )
        else:
            cfg_rj.removeBlacklist(user_id)
            await ctx.send(
                embed=disnake.Embed(
                    description=f'{emoji.CROSS} Участник {member.mention} удален из черного списка упоминаний', 
                    color=cfg.MAIN_COLOR
                )
            )