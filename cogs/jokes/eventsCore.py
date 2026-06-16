import random
import disnake

class BaseAction():
    async def activate(self, message: disnake.Message): pass

class RandomMentionAction(BaseAction):
    def __init__(self, message_template: str = "{mention}"):
        """
        :param message_template: Шаблон сообщения. 
        Должен содержать '{mention}' для подстановки пинга.
        Пример: "Эй, {mention}, ты выбран судьбой!"
        """
        self.template = message_template

    async def activate(self, message: disnake.Message):
        if not message.guild:
            return
            
        if not message.channel.permissions_for(message.guild.me).send_messages:
            return

        members = message.guild.members
        targets = [m for m in members if not m.bot]

        if not targets:
            return

        random_member = random.choice(targets)
        formatted_message = self.template.format(mention=random_member.mention)

        # Отправляем (с ответом на исходное сообщение или просто в канал)
        try:
            if isinstance(message, disnake.Message):
                await message.reply(formatted_message, mention_author=False)
            else:
                await message.channel.send(formatted_message)
        except:
            raise TypeError('RandomMentionAction может быть активирован только на объекте Message')


class MessageAction(BaseAction):
    def __init__(self, message: str):
        self.message = message
        
    async def activate(self, message: disnake.Message):
        if not message.channel.permissions_for(message.guild.me).send_messages:
            return
        if isinstance(message, disnake.Message):
            try:
                await message.reply(self.message, mention_author=False)
            except:
                await message.channel.send(self.message)
        else:
            raise TypeError('MessageAction может быть активирован только на объекте Message')

class ReactionAction(BaseAction):
    def __init__(self, reaction: str):
        self.reaction = reaction
        
    async def activate(self, message: disnake.Message):
        try:
            await message.add_reaction(self.reaction)
        except:
            pass
        
class Event:
    def __init__(self):
        self.actions: list[BaseAction] = []
        
    def addAction(self, action: BaseAction):
        self.actions.append(action)
        
    async def activate(self, message: disnake.Message):
        for action in self.actions:
            await action.activate(message)

class TriggerEvent(Event):
    def __init__(self, *trigger_srings: str):
        self.trigger_srings = trigger_srings
        super().__init__()
        
    async def checkActivate(self, message: disnake.Message):
        content = message.content.lower()
        for trigger_str in self.trigger_srings:
            if trigger_str.lower() in content:
                await self.activate(message)
                return

class RandomTriggerEvent(TriggerEvent):
    def __init__(self, *trigger_srings):
        super().__init__(*trigger_srings)
        self.total_chance = 0
        self.actions: list[tuple[BaseAction, int]] = []
    
    def addAction(self, action: BaseAction, chance: int):
        self.actions.append((action, chance))
        self.total_chance += chance
        
    async def activate(self, message: disnake.Message):
        rand = random.randint(1, self.total_chance)
        current = 0
        for action, chance in self.actions:
            current += chance
            if rand <= current:
                await action.activate(message)
                return
    
class EventManager():
    def __init__(self):
        self.events: list[tuple[Event, int]] = []
        self.triggers: list[TriggerEvent] = []
        self.total_chance = 0
        
    def addEvent(self, event: Event, chance: int = 1):
        if chance < 1: raise ValueError('Шанс должен быть больше 0')
        if isinstance(event, TriggerEvent):
            self.triggers.append(event)
        elif isinstance(event, Event):
            self.events.append((event, chance))
            self.total_chance += chance
        else:
            raise TypeError('Событие должно быть объектом Event или Trigger')
        
    async def activateRandomEvent(self, message: disnake.Message | disnake.TextChannel):
        rand = random.randint(1, self.total_chance)
        current = 0
        for event, chance in self.events:
            current += chance
            if rand <= current:
                await event.activate(message)
                return
            
    async def randomCallback(self, message: disnake.Message):
        if self.total_chance == 0: return
        if random.randint(1, 35) == 22:
            await self.activateRandomEvent(message)

    async def checkTriggers(self, message: disnake.Message):
        for trigger in self.triggers:
            await trigger.checkActivate(message)