import disnake
import asyncio
from typing import Literal
from disnake.ext import commands

from modules.ui import UniversalUiMessage, ConfirmView, cd
from modules.color import randomColor, Color, ColorFormateException
from modules.colorNames import findByName
from modules.config import cfg, emoji
from modules.database import colorTable
from cogs.settingsCommand import checkMemberAccess

from .roles import checkBotPermissions, generateRole, removeUserRoles, moveRole
from .images import generateColorPreview, generateColorSwatch, getDominantColors, generateFiveColorsImage
from .views import ColorChoiseView

async def sendHelp(ui: UniversalUiMessage) -> None:
    '''Справка по использованию команд бота'''
    embed = disnake.Embed(
        description=(
            f"## {emoji.HELP} Справка по командам бота\n"
            "> Управление персональными цветами ролей на сервере.\n"
            "-# Обозначения: `<обязательно>`, `[опционально]`. Указывать `@цель` могут только с правом `Управление ролями`.\n\n"

            f"### {emoji.PAINT} Создание цвета\n"
            "Устанавливает цвет ника по названию или HEX-коду. Палитру можно подобрать на [сайте](https://soto4ka37.ru/tools/color).\n"
            "> </color create:1327037046778364026> `<HEX / имя>` `[@цель]`\n"
            "-# Префиксы: `!цвет <код>`, `!color`, `!colour`\n\n"

            f"### {emoji.DICE} Случайный цвет\n"
            "Генерирует и применяет случайный оттенок.\n"
            "> </color random:1327037046778364026> `[@цель]`\n"
            "-# Префиксы: `!цвет рандом`, `!color random`\n\n"

            f"### {emoji.LOUPE} Анализ аватара\n"
            "Подбирает палитру подходящих цветов на основе вашей или чужой аватарки.\n"
            "> </color avatar:1327037046778364026> `[@источник]`\n"
            "-# Префикс: `!цвет аватар`\n\n"

            f"### {emoji.SHIELD} Восстановление роли\n"
            "Пересоздаёт роль цвета, если она сбилась или пропала из-за настроек сервера.\n"
            "> </color repair:1327037046778364026> `[@цель]`\n"
            "-# Префикс: `!цвет починить`\n\n"

            f"### {emoji.HAMMER} Сброс цвета\n"
            "Удаляет созданную роль и возвращает стандартный цвет ника.\n"
            "> </color reset:1327037046778364026> `[@цель]`\n"
            "-# Префиксы: `!цвет сброс`, `!цвет -`, `!color reset`\n\n"

            f"### {emoji.CHAT} Быстрые действия\n"
            "Кликните **ПКМ по участнику** (или зажмите на телефоне) → **Приложения**:\n"
            "- Скопировать цвет роли\n"
            "- Скопировать цвет аватара\n\n"

            f"## {emoji.GEAR} Настройки доступа\n"
            "> Доступно только участникам с правом `Управление ролями`.\n\n"
            f"**{emoji.KEY} Белый список ролей**\n"
            "По умолчанию **отключён** (бот доступен всем). Если добавить хотя бы одну роль, использовать команды смогут только её владельцы.\n"
            "- </settings access list:1414915966839820370> — список ролей в доступе\n"
            "- </settings access add:1425581992619278349> `<роль>` — разрешить роль\n"
            "- </settings access remove:1425581992619278349> `<роль>` — забрать доступ у роли\n\n"

            f"-# {emoji.CLOCK} Задержка: менять цвет можно не чаще одного раза в 10 секунд."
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
    embed.set_image(file=disnake.File(await generateColorPreview(member, color), filename=f'preview-{color.text}.webp'))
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
    embed.set_image(file=disnake.File(await generateColorSwatch(color), filename=f'preview-{color.text}.webp'))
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
            try:
                color = Color(hex_color)  # HEX имеет приоритет над названием
            except ColorFormateException:
                rgb = findByName(hex_color)
                if rgb is None:
                    raise  # это не HEX и не известное название цвета
                color = Color(f'#{rgb:06x}')
            dialogResult = await acceptColor(ui, member, color)
            if dialogResult is None:
                return await sendTimeout(ui)
            elif dialogResult is False:
                return await sendCancel(ui)

        if not color: return

        if member.bot:
            return await ui.edit(disnake.Embed(description=f'{emoji.CROSS} Нельзя менять цвет ботам!', color=cfg.ERROR_COLOR))

        if color.hex == '#000000':
            await ui.sendChild(disnake.Embed(
                description=(
                    f"{emoji.WARNING} **Цвет `#000000` автоматически заменён на `#000001`**\n"
                    "> В Discord код `#000000` считается отсутствием цвета (ник останется стандартным серым/белым). "
                    "Установлен ближайший возможный!Ёцв оттенок."
                ), 
                color=cfg.ERROR_COLOR
            ))
            color = Color("#000001")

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