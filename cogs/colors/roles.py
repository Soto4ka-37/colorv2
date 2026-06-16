import disnake
from disnake.ext import commands
from modules.database import colorTable
from modules.color import Color

async def checkBotPermissions(guild: disnake.Guild):
    bot_member = guild.me
    permissions = []
    if not bot_member.guild_permissions.manage_roles:
        permissions.append("manage_roles")
    
    if len(permissions) > 0:
        raise permissions
    return True

async def generateRole(member: disnake.Member, color: Color) -> disnake.Role:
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
    warnings: list[str] = []
    guild = member.guild
    me = guild.me

    if not me.guild_permissions.manage_roles:
        return ["Недостаточно прав. Невозможно перемещать роли."]

    roles = list(guild.roles)

    if role in roles:
        roles.remove(role)

    user_top = member.top_role
    bot_top = me.top_role

    try:
        user_idx = roles.index(user_top)
    except ValueError:
        user_idx = 0

    try:
        bot_idx = roles.index(bot_top)
    except ValueError:
        bot_idx = len(roles) - 1

    target_idx = user_idx + 1

    if target_idx > bot_idx:
        target_idx = bot_idx
        warnings.append(
            f"Недостаточно прав. Роль бота ниже или равна роли пользователя ({user_top.mention}). "
            "Установлен максимально возможный уровень."
        )

    roles.insert(target_idx, role)

    updates = {}
    for i, role in enumerate(roles):
        if i == 0 or role == guild.default_role:
            continue
            
        if role.position != i:
            updates[role] = i

    if not updates:
        return warnings

    try:
        await guild.edit_role_positions(
            positions=updates, 
            reason=f"Установка цвета для {member.name}"
        )
    except disnake.Forbidden:
        warnings.append("Недостаточно прав для изменения позиции роли (ошибка API).")
    except disnake.HTTPException as e:
        warnings.append(f"Ошибка Discord API при обновлении позиций ролей.\n```py\n{e}```")

    return warnings