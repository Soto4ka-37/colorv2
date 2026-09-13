import disnake
from disnake.ext import commands
from modules.color import Color, ColorFormateException
from modules.colorNames import findByNamePrefix
from .core import processColorUniversal, processColorUserMessageCommand

async def autocompleteCheckColorValid(inter, string: str) -> list[str]:
    try:
        color = Color(string)
        return [color.hex]
    except ColorFormateException:
        # Не HEX — пробуем название цвета ("красный", "sky blue", ...)
        matches = findByNamePrefix(string)
        return matches if matches else ['Неверный формат']
    except Exception:
        return ['Неверный формат']

class ColorCommandsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    @commands.cooldown(1, 3, commands.BucketType.user)
    @commands.guild_only()
    @commands.command(name='цвет', aliases=['color', 'colour'])
    async def color_ctx(self, ctx: commands.Context, hex_color: str = None, member: disnake.Member = None):
        await processColorUniversal(self.bot, ctx, hex_color, member)

    @commands.cooldown(1, 3, commands.BucketType.user)
    @commands.guild_only()
    @commands.slash_command(name=disnake.Localized('color', key='COLOR_NAME'))
    async def color_inter(self, inter: disnake.ApplicationCommandInteraction):
        pass

    # Создать цвет
    @color_inter.sub_command(
        name=disnake.Localized('create', key='CREATE_NAME'),
        description='Создаёт роль согласно указанному цвету'
    )
    async def color_inter_create(
        self,
        inter: disnake.ApplicationCommandInteraction,
        hex_color: str = commands.Param(
            name=disnake.Localized('color', key='COLOR_NAME'),
            description="HEX-код цвета",
            autocomplete=autocompleteCheckColorValid
        ),
        member: disnake.Member = commands.Param(
            name=disnake.Localized('member', key='MEMBER_NAME'),
            description="Пользователь, которому выдать цвет (по умолчанию вы)",
            default=None,
        )
    ):
        await processColorUniversal(self.bot, inter, hex_color, member)

    # Помощь
    @color_inter.sub_command(
        name=disnake.Localized('help', key='HELP_NAME'),
        description='Возвращает справку по использованию бота'
    )
    async def color_inter_help(
        self,
        inter: disnake.ApplicationCommandInteraction,
    ):
        await processColorUniversal(self.bot, inter, 'help', inter.author)
    # Случайный цвет
    @color_inter.sub_command(
        name=disnake.Localized('random', key='RANDOM_NAME'),
        description='Создаёт роль со случайным цветом'
    )
    async def color_inter_random(
        self,
        inter: disnake.ApplicationCommandInteraction,
        member: disnake.Member = commands.Param(
            name=disnake.Localized('member', key='MEMBER_NAME'),
            description="Пользователь, которому выдать цвет (по умолчанию вы)",
            default=None,
        )
    ):
        await processColorUniversal(self.bot, inter, 'random', member)

    # Цвет по аватарке
    @color_inter.sub_command(
        name=disnake.Localized('avatar', key='AVATAR_NAME'),
        description='Создаёт роль с цветом, основанным на вашем аватаре'
    )
    async def color_inter_avatar(
        self,
        inter: disnake.ApplicationCommandInteraction,
        member: disnake.Member = commands.Param(
            name=disnake.Localized('member', key='MEMBER_NAME'),
            description="Пользователь, которому выдать цвет (по умолчанию вы)",
            default=None,
        )
    ):
        await processColorUniversal(self.bot, inter, 'avatar', member)

    # Цвет по аватарке
    @color_inter.sub_command(
        name=disnake.Localized('repair', key='REPAIR_NAME'),
        description='Восстанавливает ваш цвет из базы данных, если он был поврежден'
    )
    async def color_inter_repair(
        self,
        inter: disnake.ApplicationCommandInteraction,
        member: disnake.Member = commands.Param(
            name=disnake.Localized('member', key='MEMBER_NAME'),
            description="Пользователь, которому починить цвет (по умолчанию вы)",
            default=None,
        )
    ):
        await processColorUniversal(self.bot, inter, 'repair', member)
        
    # Сброс цвета
    @color_inter.sub_command(
        name=disnake.Localized('reset', key='RESET_NAME'),
        description='Сбрасывает ваш цвет'
    )
    async def color_inter_reset(
        self,
        inter: disnake.ApplicationCommandInteraction,
        member: disnake.Member = commands.Param(
            name=disnake.Localized('member', key='MEMBER_NAME'),
            description="Пользователь, которому сбросить цвет (по умолчанию вы)",
            default=None,
        )    ):
        await processColorUniversal(self.bot, inter, 'reset', member)
        
    @commands.guild_only()
    @commands.user_command(name='Скопировать цвет участника')
    async def copy_role_user(self, inter: disnake.ApplicationCommandInteraction, user: disnake.Member):
        await processColorUserMessageCommand(self.bot, inter, user)

    @commands.guild_only()
    @commands.message_command(name='Скопировать цвет участника')
    async def copy_role_message(self, inter: disnake.ApplicationCommandInteraction, message: disnake.Message):
        await processColorUserMessageCommand(self.bot, inter, message.author)