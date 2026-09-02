import disnake
import asyncio
from typing import Literal
from disnake.ext import commands

from modules.ui import UniversalUiMessage, ConfirmView, cd
from modules.color import randomColor, Color
from modules.config import cfg, emoji
from modules.database import colorTable
from cogs.settingsCommand import checkMemberAccess

from .roles import checkBotPermissions, generateRole, removeUserRoles, moveRole
from .images import generateColorImage, getDominantColors, generateFiveColorsImage
from .views import ColorChoiseView

async def sendHelp(ui: UniversalUiMessage) -> None:
    '''Справка по использованию команды color'''
    embed = disnake.Embed(
        description=(            
            f"# {emoji.HELP} Справка по использованию бота\n"
            'Поля помеченные `[*]` являются обязательными. Использовать цель могут только участники с правом `manage_roles`.\n'
            
            f'### {emoji.PAINT} Смена цвета\n'
            'Устанавливает указанный цвет, в формате `HEX`\n'
            'Команды: </color create:1327037046778364026> или `!цвет` или `!color` (`!colour`)\n'
            'Поля: `[*HEX]`, `[@цель]`\n'
            
            f'### {emoji.DICE} Случайный цвет\n'
            'Генерирует и устанавливает случайный цвет\n'
            'Команды: </color random:1327037046778364026> или `!цвет рандом` или `!color random`\n'
            'Поля: `[@цель]`\n'

            f'### {emoji.LOUPE} Анализ аватара\n'
            'Предлагает цвета на основе аватарки\n'
            'Команды: </color avatar:1327037046778364026> или `!цвет аватар`\n'
            'Поля: `[@источник]`\n'

            f'### {emoji.SHIELD} Восстановление цвета\n'
            'Пересоздаёт ваш текущий цвет\n'
            'Команды: </color repair:1327037046778364026> или `!цвет починить`\n'
            'Поля: `[@цель]`\n'

            f'### {emoji.HAMMER} Сброс цвета\n'
            'Удаляет текущий цвет\n'
            'Команды: </color reset:1327037046778364026> или `!цвет -` или `!цвет сброс` или `!color reset`\n'
            'Поля: `[@цель]`\n'

            f'### {emoji.CHAT} Взаимодействия\n'
            'ПКМ по пользователю -> Приложения:\n'
            '- Скопировать цвет роли\n'
            '- Скопировать цвет аватара\n'

            f'### {emoji.INFO} О формате HEX\n'
            'Формат: `#RRGGBB` (Например: `#FFA500` или `ff0000`)\n'
            '[Выбрать цвет с помощью палитры](https://csscolor.ru/)\n'
            '[Таблица цветов](https://colorswall.com/ru/colors/xkcd)\n'

            f'### {emoji.CLOCK} Ограничения\n'
            '- Один участник может менять свой цвет не чаще, чем раз в 10 секунд\n'
            
            f'# {emoji.GEAR} Настройки\n'
            f'Использовать эти команды могут участники с правом `manage_roles`.\n'
            
            f'### {emoji.KEY} Белый список\n'
            'По умолчанию **отключён**, чтобы включить нужно добавить хотя бы одну роль. Люди без ролей в белом списке не смогут использовать бота\n'
            '- </settings access list:1414915966839820370> - список ролей в белом списке\n'
            '- </settings access add:1425581992619278349> `[*роль]` - добавить роль в белый список\n'
            '- </settings access remove:1425581992619278349> `[*роль]` - убрать роль из белого списка'
        ),
        color=cfg.MAIN_COLOR
    )
    await ui.edit(embed)
    
async def sendTimeout(ui: UniversalUiMessage):
    await ui.edit(disnake.Embed(description=f'{emoji.CLOCK} Действие оставалось без ответа слишком долго!', color=cfg.ERROR_COLOR))
    
async def sendCancel(ui: UniversalUiMessage):
    await ui.edit(disnake.Embed(description=f'{emoji.CROSS} Действие отменено пользователем.', color=cfg.ERROR_COLOR))

async def acceptColor(ui: UniversalUiMessage, member: disnake.Member, color: Color) -> bool | None:
    color_name, percent = await color.getName()
    desc = f'## {emoji.PAINT} {color_name.upper()} ({percent})\nВы уверены что хотите установить этот цвет?'
    if ui.owner.id != member.id:
        desc = f'## {emoji.PAINT} {color_name.upper()} ({percent})\nУстановить цвет для `{member.name}`?'
        
    embed = disnake.Embed(description=desc, color=color.disnakeColor)
    embed.set_thumbnail(file=disnake.File(await generateColorImage(color), filename=f'{color.text}.webp'))
    view = ConfirmView(ui)
    await ui.edit(embed, view)
    return await view.wait()

async def choiseAndAcceptColor(ui: UniversalUiMessage, member: disnake.Member, colors: list[Color]):
    for _ in range(5):
        embed = disnake.Embed(description=f"## {emoji.LOUPE} Выберите цвет", color=cfg.MAIN_COLOR)
        image = await generateFiveColorsImage(colors)
        embed.set_image(file=disnake.File(image, filename='colors.webp'))
        
        view = ColorChoiseView(ui, colors)
        await ui.edit(embed, view)
        color = await view.wait()
        
        if color is None: return None
        if color is False: return False
        
        result = await acceptColor(ui, member, color)
        if result is None: return None
        if result is True: return color
    return None

async def changeColor(ui: UniversalUiMessage, member: disnake.Member, color: Color):
    failed = await removeUserRoles(member.guild, member.id)
    if failed:
        lines = [f"{emoji.ERROR} Не удалось удалить следующие роли:"]
        for i in failed:
            lines.append(f'<@&{i}>')
        await ui.sendChild(disnake.Embed(description=f'\n'.join(lines), color=cfg.ERROR_COLOR))
    
    new_role = await generateRole(member, color)
    warnings = await moveRole(member, new_role)
    for warning in warnings:
        await ui.sendChild(disnake.Embed(description=f'{emoji.ERROR} {warning}', color=cfg.ERROR_COLOR))
    
    await member.add_roles(new_role, reason='Персональный цвет')
    color_name, percent = await color.getName()
    
    lines = [f'## {emoji.PAINT} {color_name.upper()} ({percent})']
    lines.append(
        f'{emoji.CHECKMARK} Цвет ника участника `{member.name}` успешно обновлён!'
            if ui.owner.id != member.id else 
        f'{emoji.CHECKMARK} Ваш цвет ника успешно обновлён!'
    )

    embed = disnake.Embed(
        description='\n'.join(lines),
        color=color.disnakeColor
    )
    embed.set_thumbnail(file=disnake.File(await generateColorImage(color), filename=f'{color.text}.webp'))
    await ui.edit(embed)

async def processColorUniversal(bot: commands.Bot, ctx: disnake.Interaction | commands.Context | UniversalUiMessage, hex_color: str, member: disnake.Member = None):
    try:
        if isinstance(ctx, UniversalUiMessage):
            ui = ctx
            ctx = ui.ctx
        else:
            ui = await (UniversalUiMessage()).init(ctx)
        
        if hex_color in [None, 'помощь', 'help', '?']:
            return await sendHelp(ui)
            
        await checkBotPermissions(ctx.guild)
        if not await checkMemberAccess(ctx.author):
            return await ui.edit(disnake.Embed(description=f'{emoji.FORBIDDEN} Команда доступна только участникам с определёнными ролями!', color=cfg.MAIN_COLOR))
            
        member = member or ctx.author
        if member.bot:
            return await ui.edit(disnake.Embed(description=f'{emoji.CROSS} Нельзя менять цвет ботам!', color=cfg.ERROR_COLOR))
            
        if member != ctx.author and not await bot.is_owner(ui.owner) and hex_color not in ['аватар'] and not ctx.author.guild_permissions.manage_roles:
            raise commands.MissingPermissions(['manage_roles'])

        color = None
        if hex_color in ['сброс', 'reset', '-']:
            await removeUserRoles(member.guild, member.id)
            return await ui.edit(disnake.Embed(description=(
                f'{emoji.CHECKMARK} Цвет ника участника `{member.name}` успешно сброшен!'
                    if ui.owner.id != member.id else 
                f'{emoji.CHECKMARK} Ваш цвет ника успешно сброшен!'
            ), color=cfg.MAIN_COLOR))
        elif hex_color in ['случайный', 'рандом', 'random']:
            color = randomColor()
            dialogResult = await acceptColor(ui, member, color)
            if dialogResult is None:
                return await sendTimeout(ui)
            elif dialogResult is False:
                return await sendCancel(ui)
        elif hex_color in ['аватар', 'avatar', 'аватарка']:
            await ui.edit(embed=disnake.Embed(description=f'{emoji.LOADING} Изучаю цвета...', color=cfg.MAIN_COLOR))
            colors = await getDominantColors(member, 5)
            color = await choiseAndAcceptColor(ui, ctx.author, colors)
            member = ctx.author
            if color is None:
                return await sendTimeout(ui)
            elif color is False:
                return await sendCancel(ui)

        elif hex_color in ['починить', 'repair']:
            db_color = await colorTable.getLastByUser(ui.guild.id, member.id)
            if not db_color: return await ui.edit(disnake.Embed(description="У вас нет цвета! Установить вы его можете командой </color create:1327037046778364026> или `!цвет`.", color=cfg.ERROR_COLOR))
            color = db_color.color
        else:
            color = Color(hex_color)
            dialogResult = await acceptColor(ui, member, color)
            if dialogResult is None:
                return await sendTimeout(ui)
            elif dialogResult is False:
                return await sendCancel(ui)

        if not color: return
        
        cdwn = cd.check(ui.owner.id, cd.t.COLOR, 10)
        if cdwn:
            name, percent = await color.getName()
            return await ui.edit(disnake.Embed(description=(
                f'{emoji.CLOCK} Вы меняете цвет слишком часто! Подождите ещё `{cdwn}` секунд перед следующим обновлением!\n'
                f'> Цвет: **{name}** ({percent})\n'
                f'> HEX: `{color.hex}`'
            ), color=cfg.ERROR_COLOR))
            
        await ui.edit(disnake.Embed(description=f'{emoji.LOADING} Осталось совсем немного...', color=cfg.MAIN_COLOR))
        await asyncio.wait_for(changeColor(ui, member, color), timeout=7)
        
    except Exception as e:
        await ui.delete()
        raise e

async def processColorUserMessageCommand(bot: commands.Bot, inter: disnake.Interaction, user: disnake.Member):
    ui = await (UniversalUiMessage()).init(inter)
    if inter.author.id == user.id:
        embed = disnake.Embed(color=cfg.ERROR_COLOR, description=f"{emoji.CROSS} Нельзя использовать данный тип команд на себе.")
        await ui.edit(embed=embed)
        return
    
    await processColorUniversal(bot, ui, f"{user.color.value:06x}", ui.owner)