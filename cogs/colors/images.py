from PIL import Image, ImageDraw, ImageFont
from datetime import datetime
from io import BytesIO
import numpy as np
import aiohttp
import disnake

from modules.kMeans import kMeans
from modules.runBlocking import runBlocking
from modules.color import Color
from modules.config import cfg

def _loadFont(path: str, size: int, cache: dict) -> ImageFont.FreeTypeFont:
    '''Шрифт из кэша или с диска; при отсутствии файла — дефолтный.'''
    font = cache.get(size)
    if font is not None:
        return font
    try:
        font = ImageFont.truetype(path, size)
    except (IOError, OSError):
        font = ImageFont.load_default(size=size)
    cache[size] = font
    return font


# Специальный шрифт для HEX / цифр (font.ttf) и шрифт Discord (Inter.ttf).
_COLOR_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}
_DISCORD_FONT_CACHE: dict[int, ImageFont.FreeTypeFont] = {}


def _colorFont(size: int) -> ImageFont.FreeTypeFont:
    '''Шрифт цвета (font.ttf) нужного размера с кэшем.'''
    return _loadFont(cfg.COLOR_FONT_PATH, size, _COLOR_FONT_CACHE)

def _discordFont(size: int) -> ImageFont.FreeTypeFont:
    '''Шрифт Discord (Inter) нужного размера с кэшем.'''
    return _loadFont(cfg.DISCORD_FONT_PATH, size, _DISCORD_FONT_CACHE)

class DownloadAvatarException(Exception):
    pass

def contrastColorWCAG(color: Color) -> str:
    r, g, b = color.rgb
    def to_linear(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    R, G, B = to_linear(r), to_linear(g), to_linear(b)
    L_bg = 0.2126 * R + 0.7152 * G + 0.0722 * B

    contrast_black = (L_bg + 0.05) / 0.05
    contrast_white = (1.05) / (L_bg + 0.05)
    return '#000000' if contrast_black > contrast_white else '#FFFFFF'

def _generateFiveColorsImage(colors: list[Color]) -> BytesIO:
    '''Таблица выбора: квадраты цветов с номером кнопки.'''
    square_size = 250
    count = len(colors)
    width, height = square_size * count, square_size
    image = Image.new('RGB', (width, height), '#FFFFFF')
    draw = ImageDraw.Draw(image)
    font = _colorFont(140)

    for i, color in enumerate(colors):
        x0 = i * square_size
        draw.rectangle([x0, 0, x0 + square_size, square_size], fill=color.hex)

        text = str(i + 1)
        text_bbox = draw.textbbox((0, 0), text, font=font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]
        text_x = x0 + (square_size - text_width) / 2
        text_y = (square_size - text_height) / 2.5
        draw.text((text_x, text_y), text, fill=contrastColorWCAG(color), font=font)

    img_io = BytesIO()
    image.save(img_io, format='WEBP')
    img_io.seek(0)
    return img_io

async def generateFiveColorsImage(colors: list[Color]) -> BytesIO:
    return await runBlocking(_generateFiveColorsImage, colors)


# --- Предпросмотр цвета: «сообщение Discord» ---
# Структура картинки (800×~520):
#   1) верхняя полоса — заливка цветом с HEX специальным шрифтом (_colorFont);
#   2) под ней три одинаковых полосы «сообщения Discord» — аватар, ник, время,
#      сообщение «hi» — на фонах: чёрный, тёмная тема #1A1A1E, белый.
# Оптимизации: в event loop только сеть (сырые байты аватара), декод и ресайз
# аватара — один раз в воркере, круг и шрифты переиспользуются на 3 полосы,
# холст компактный, WEBP кодируется method=0 (скорость).

# Фоны полос: чёрный, тёмная тема Discord, белый.
_PREVIEW_BG_BLACK = '#000000'
_PREVIEW_BG_DARK = '#1A1A1E'
_PREVIEW_BG_WHITE = '#FFFFFF'
# Цвета текста сообщения/времени: по референсу время почти белое на тёмных
# фонах и приглушённое на белом (там же серый, не чисто чёрный).
_PREVIEW_TEXT_DARK_BG = '#FFFFFF'
_PREVIEW_TIME_DARK_BG = '#C4C9CE'
_PREVIEW_TEXT_WHITE_BG = '#08080A'
_PREVIEW_TIME_WHITE_BG = '#6D6F78'
_PREVIEW_AVATAR_FALLBACK = '#5865F2'
_PREVIEW_MESSAGE_TEXT = 'Посмотрите на мой новый цвет!'

# Размеры макета полосы (px).
_PREVIEW_WIDTH = 800
_PREVIEW_AVATAR_SIZE = 104
_PREVIEW_PAD = 14
_PREVIEW_GAP = 16
_PREVIEW_NICK_GAP = 14
_PREVIEW_LINE_GAP = 8
# Ник и сообщение — один размер (как в клиенте Discord); время мельче и на 8px
# ниже (базовые линии ника и времени в Inter совпадают), поэтому высота
# первой строки берётся по никнейму — см. _previewMetrics.
_PREVIEW_NICK_SIZE = 38
_PREVIEW_MSG_SIZE = 38
_PREVIEW_TIME_SIZE = 24
_PREVIEW_TIME_OFFSET = 8
# Верхняя полоса-заливка цветом: HEX специальным шрифтом, с воздухом по краям.
_PREVIEW_SWATCH_SIZE = 130
_PREVIEW_SWATCH_FONT_SIZE = 84
_PREVIEW_SWATCH_MAX_WIDTH = 560

def _makeCircleAvatar(avatar: Image.Image | None, size: int) -> Image.Image:
    '''Круглая аватарка нужного размера; без аватара — заглушка Discord-блюрпл.'''
    if avatar is not None:
        avatar = avatar.convert('RGBA').resize((size, size), Image.LANCZOS)
    else:
        avatar = Image.new('RGBA', (size, size), _PREVIEW_AVATAR_FALLBACK)
        fallback_draw = ImageDraw.Draw(avatar)
        q_font = _discordFont(int(size * 0.55))
        q_bbox = fallback_draw.textbbox((0, 0), '?', font=q_font)
        q_w = q_bbox[2] - q_bbox[0]
        q_h = q_bbox[3] - q_bbox[1]
        fallback_draw.text(
            ((size - q_w) / 2 - q_bbox[0], (size - q_h) / 2 - q_bbox[1]),
            '?', fill='#FFFFFF', font=q_font,
        )
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    avatar.putalpha(mask)
    return avatar

def _truncateNick(draw: ImageDraw.ImageDraw, nick: str, font, max_width: float) -> str:
    '''Обрезать ник с «…», чтобы влез в доступную ширину.'''
    if draw.textlength(nick, font=font) <= max_width:
        return nick
    while nick and draw.textlength(nick + '…', font=font) > max_width:
        nick = nick[:-1]
    return (nick + '…') if nick else '…'

def _renderPreviewStripe(bg_color: str, text_color: str, time_color: str,
                         nick_color: str, nick: str, time_text: str, msg_y: int,
                         avatar_circle: Image.Image,
                         nick_font, msg_font, time_font,
                         stripe_height: int) -> Image.Image:
    '''Одна полоса: аватар + ник цветом + время + сообщение «hi».'''
    stripe = Image.new('RGB', (_PREVIEW_WIDTH, stripe_height), bg_color)
    draw = ImageDraw.Draw(stripe)

    stripe.paste(avatar_circle, (_PREVIEW_PAD, _PREVIEW_PAD), avatar_circle)

    text_x = _PREVIEW_PAD + _PREVIEW_AVATAR_SIZE + _PREVIEW_GAP
    draw.text((text_x, _PREVIEW_PAD), nick, fill=nick_color, font=nick_font)
    draw.text((text_x + draw.textlength(nick, font=nick_font) + _PREVIEW_NICK_GAP,
               _PREVIEW_PAD + _PREVIEW_TIME_OFFSET), time_text, fill=time_color, font=time_font)
    draw.text((text_x, msg_y), _PREVIEW_MESSAGE_TEXT, fill=text_color, font=msg_font)
    return stripe

def _previewMetrics(probe: ImageDraw.ImageDraw, nick: str, nick_font) -> tuple[int, int, int]:
    '''Вертикальная раскладка полосы: (высота 1-й строки, y сообщения, высота полосы).

    Высота 1-й строки — по никнейму: базовые линии ника и времени в Inter
    совпадают, а время мельче. Полоса = верх + max(аватар, текст) + низ.
    '''
    first_row_height = probe.textbbox((0, 0), nick, font=nick_font)[3]
    msg_y = _PREVIEW_PAD + first_row_height + _PREVIEW_LINE_GAP
    content = max(_PREVIEW_AVATAR_SIZE, first_row_height + _PREVIEW_LINE_GAP + _PREVIEW_MSG_SIZE)
    stripe_height = _PREVIEW_PAD + content + _PREVIEW_PAD
    return first_row_height, msg_y, stripe_height

def _renderPreviewSwatch(color_hex: str, text_color: str) -> Image.Image:
    '''Верхняя полоса: заливка цветом + HEX специальным шрифтом (_colorFont).

    Шрифт подбирается так, чтобы текст занимал не больше ~70% ширины
    и влезал по высоте с воздухом — без вылезания за края.
    '''
    swatch = Image.new('RGB', (_PREVIEW_WIDTH, _PREVIEW_SWATCH_SIZE), color_hex)
    draw = ImageDraw.Draw(swatch)
    size = _PREVIEW_SWATCH_FONT_SIZE
    font = _colorFont(size)
    # Уменьшаем, пока не влезет и по ширине, и по высоте.
    while size > 10:
        bbox = draw.textbbox((0, 0), color_hex, font=font)
        text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if text_w <= _PREVIEW_SWATCH_MAX_WIDTH and text_h <= _PREVIEW_SWATCH_SIZE - 24:
            break
        size -= 4
        font = _colorFont(size)
    bbox = draw.textbbox((0, 0), color_hex, font=font)
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((_PREVIEW_WIDTH - text_w) / 2 - bbox[0], (_PREVIEW_SWATCH_SIZE - text_h) / 2 - bbox[1]),
              color_hex, fill=text_color, font=font)
    return swatch

def _generateColorPreview(color_hex: str, display_name: str, time_text: str,
                          avatar_bytes: bytes | None) -> BytesIO:
    '''Собрать картинку: сверху заливка цветом, ниже 3 полосы сообщений.'''
    avatar = None
    if avatar_bytes:
        try:
            avatar = Image.open(BytesIO(avatar_bytes)).convert('RGBA')
        except Exception:
            avatar = None
    # Один ресайз и одни шрифты на весь рендер.
    avatar_circle = _makeCircleAvatar(avatar, _PREVIEW_AVATAR_SIZE)
    nick_font = _discordFont(_PREVIEW_NICK_SIZE)
    msg_font = _discordFont(_PREVIEW_MSG_SIZE)
    time_font = _discordFont(_PREVIEW_TIME_SIZE)

    probe = ImageDraw.Draw(Image.new('RGB', (8, 8)))
    time_width = probe.textlength(time_text, font=time_font)
    max_nick_width = _PREVIEW_WIDTH - (_PREVIEW_PAD + _PREVIEW_AVATAR_SIZE + _PREVIEW_GAP) \
                     - _PREVIEW_PAD - time_width - _PREVIEW_NICK_GAP
    nick = _truncateNick(probe, display_name, nick_font, max_nick_width)
    _, msg_y, stripe_height = _previewMetrics(probe, nick, nick_font)

    swatch = _renderPreviewSwatch(color_hex, contrastColorWCAG(Color(color_hex)))
    stripes = [
        _renderPreviewStripe(_PREVIEW_BG_BLACK, _PREVIEW_TEXT_DARK_BG, _PREVIEW_TIME_DARK_BG,
                             color_hex, nick, time_text, msg_y, avatar_circle,
                             nick_font, msg_font, time_font, stripe_height),
        _renderPreviewStripe(_PREVIEW_BG_DARK, _PREVIEW_TEXT_DARK_BG, _PREVIEW_TIME_DARK_BG,
                             color_hex, nick, time_text, msg_y, avatar_circle,
                             nick_font, msg_font, time_font, stripe_height),
        _renderPreviewStripe(_PREVIEW_BG_WHITE, _PREVIEW_TEXT_WHITE_BG, _PREVIEW_TIME_WHITE_BG,
                             color_hex, nick, time_text, msg_y, avatar_circle,
                             nick_font, msg_font, time_font, stripe_height),
    ]
    total_height = _PREVIEW_SWATCH_SIZE + stripe_height * len(stripes)
    image = Image.new('RGB', (_PREVIEW_WIDTH, total_height), '#FFFFFF')
    image.paste(swatch, (0, 0))
    for i, stripe in enumerate(stripes):
        image.paste(stripe, (0, _PREVIEW_SWATCH_SIZE + i * stripe_height))

    img_io = BytesIO()
    # Скорость: method=0 + quality=90 — кодирование ~6 мс вместо ~16 мс
    # при том же размере файла; для графики/текста разницы с q95/m4 нет.
    image.save(img_io, format='WEBP', quality=90, method=0)
    img_io.seek(0)
    return img_io

def _generateColorSwatch(color_hex: str) -> BytesIO:
    '''Только полоса-заливка цветом (для финального «успешно обновлён»).'''
    swatch = _renderPreviewSwatch(color_hex, contrastColorWCAG(Color(color_hex)))

    img_io = BytesIO()
    image = Image.new('RGB', (_PREVIEW_WIDTH, _PREVIEW_SWATCH_SIZE), '#FFFFFF')
    image.paste(swatch, (0, 0))
    image.save(img_io, format='WEBP', quality=90, method=0)
    img_io.seek(0)
    return img_io


async def generateColorSwatch(color: Color) -> BytesIO:
    '''Одна полоска с цветом (без аватара/сети): финал смены цвета.'''
    return await runBlocking(_generateColorSwatch, color.hex)


async def _fetchAvatarBytes(user: disnake.User | disnake.Member) -> bytes | None:
    '''Скачать сырые байты аватара без PIL в event loop (декод — в воркере).'''
    # with_size(128): аватар на рендере 104px, качать больше — лишний трафик и IPC.
    avatar = user.display_avatar.with_size(128) if user.avatar else user.default_avatar.with_size(128)
    url = avatar.url
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    return await resp.read()
    except Exception:
        pass
    return None

async def generateColorPreview(user: disnake.User | disnake.Member, color: Color) -> BytesIO:
    '''Предпросмотр цвета: сверху заливка, ниже сообщение «hi» на 3 фонах.

    В loop только сеть (байты), тяжёлый рендер — через runBlocking.
    Время — текущее локальное (ЧЧ:ММ), считается до воркера (там picklable строка).
    Если аватар не скачался, рисуется круглая заглушка — исключение не пробрасывается.
    '''
    avatar_bytes = await _fetchAvatarBytes(user)
    display_name = getattr(user, 'display_name', None) or getattr(user, 'name', 'user')
    time_text = datetime.now().strftime('%H:%M')
    return await runBlocking(_generateColorPreview, color.hex, display_name, time_text, avatar_bytes)

async def fetchAvatar(user: disnake.User) -> Image.Image:
    url = user.display_avatar.with_format('webp').url if user.avatar else user.default_avatar.with_format('webp').url
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.read()
                    return Image.open(BytesIO(data)).convert('RGBA')
                raise DownloadAvatarException('Не удалось скачать аватар пользователя.')
    except:
        raise DownloadAvatarException('Не удалось скачать аватар пользователя.')

def _getDominantColors(image: Image.Image, count=5, sample_size=50_000):
    if image.mode != 'RGB':
        image = image.convert('RGB')

    img_array = np.array(image)
    pixels = img_array.reshape(-1, 3)

    if len(pixels) > sample_size:
        idx = np.random.choice(len(pixels), size=sample_size, replace=False)
        pixels = pixels[idx]

    # Кластеризуем уникальные цвета с весами-частотами: одинаковые пиксели
    # учитываются одним элементом, поэтому типичные аватарки считаются в разы
    # быстрее. Математически это тот же k-means по всем пикселям выборки.
    packed = (pixels[:, 0].astype(np.int32) << 16) | (pixels[:, 1].astype(np.int32) << 8) | pixels[:, 2]
    unique_packed, weights = np.unique(packed, return_counts=True)
    unique_pixels = np.stack((
        (unique_packed >> 16) & 0xFF,
        (unique_packed >> 8) & 0xFF,
        unique_packed & 0xFF,
    ), axis=1)
    centers, _inertia = kMeans(unique_pixels, count, weights=weights, random_state=42)
    return centers.astype(int)

async def getDominantColors(user: disnake.User, count=5) -> list[Color]:
    image = await fetchAvatar(user)
    colors = await runBlocking(_getDominantColors, image, count)
    return [Color(f'#{r:02x}{g:02x}{b:02x}') for r, g, b in colors]