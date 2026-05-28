import disnake
import traceback
from modules.colorFunctions import Color
from modules.database import colorTable
from disnake.ext import commands

async def checkBotPermissions(guild: disnake.Guild):
    '''Проверяет права бота для выполнения действий'''
    bot_member = guild.me
    permissions = []
    if not bot_member.guild_permissions.manage_roles:
        permissions.append("manage_roles")
    
    if len(permissions) > 0:
        raise permissions
    return True

async def generateRole(member: disnake.Member, color: Color) -> disnake.Role:
    '''Создаёт роль согласно заданному цвету и сохраняет в базе данных'''
    try:
        role = await member.guild.create_role(
            name=f'ЦВЕТ-{color.text}',
            color=color.disnakeColor,
            reason=f'Создание персонального цвета для @{member} ({member.id})'
        )
        await colorTable.addRole(member.guild.id, member.id, role.id, color)
        return role
    except disnake.Forbidden:
        raise commands.BotMissingPermissions(['manage_roles'])

    
async def removeRole(guild: disnake.Guild, role_id: int) -> bool:
    '''Удаляет роль из базы данных и сервера возвращает True если успешно'''
    role = guild.get_role(role_id)
    if not role:
        await colorTable.removeRole(guild.id, role_id)
        return True
    try:
        await role.delete(reason='Удаление персональной роли')
        await colorTable.removeRole(guild.id, role_id)
        return True
    except disnake.Forbidden:
        return False

async def removeUserRoles(guild: disnake.Guild, user_id: int) -> list[int]:
    '''Удаляет все роли пользователя с сервера и из базы данных, возвращает список не удалённых ролей'''
    data_colors = await colorTable.getAllByUser(guild.id, user_id)
    not_removed: list[int] = []
    for data_color in data_colors:
        role = guild.get_role(data_color.role_id)
        if role:
            try:
                await role.delete(reason='Удаление персональной роли')
            except disnake.Forbidden:
                not_removed.append(role.id)
    await colorTable.removeUser(guild.id, user_id)
    return not_removed
    
async def moveRole(member: disnake.Member, role: disnake.Role, _limit: int = 1) -> list[str]:
    '''Перемещает роль на уровень пользователя или максимально возможный, возвращает список предупреждений'''    
    warnings: list[str] = []
    guild = member.guild
    me = guild.me
    if _limit > 3:
        return ['За три попытки не удалось поместить роль на нужную позицию.']

    max_pos = me.top_role.position - 1
    if max_pos <= 0: 
        warnings.append(f"Недостаточно прав. Невозможно перемещать роли. Проверьте, переместите роль бота ({me.top_role.mention}) выше ролей пользователей которые должны менять цвет.")
        return warnings

    target_pos = member.top_role.position + 1

    # warnings.append(f'DEBUG: {max_pos=} {target_pos=} {member.top_role.position=}, {me.top_role.position=}')

    if target_pos > max_pos:
        target_pos = max_pos
        warnings.append(
            f"Недостаточно прав. Роль бота ниже роли пользователя ({member.top_role.mention}), "
            "установлен максимально возможный уровень."
        )

    if role.position == target_pos:
        return warnings

    if role.position >= me.top_role.position:
        warnings.append("Недостаточно прав. Роль бота ниже или равна изменяемой роли.")
        return warnings

    # warnings.append(f'DEBUG: Ожидаемая позиция: {target_pos}')

    try:
        await role.edit(
            position=target_pos,
        )

        # Проверка на ошибки
        try:
            role = await guild.fetch_role(role.id)
            # warnings.append(f'DEBUG: Итоговая позиция: {role.position}')
            # Повторная попытка
            if role.position != target_pos:
                return await moveRole(member, role, _limit+1)
        except:
            pass

    except disnake.Forbidden:
        warnings.append("Недостаточно прав для изменения позиции роли.") 
        return warnings
    except disnake.HTTPException:
        warnings.append(f"Ошибка Discord API при изменении позиции роли.\n```py\n{traceback.format_exc()}```")
        return warnings

    return warnings