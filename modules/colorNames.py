# -*- coding: utf-8 -*-
'''Названия цветов по палитре XKCD — на русском и английском.

Оптимизации:
- Палитра (949 цветов) хранится в готовом виде в модульных данных
  `colorNamesData`, поэтому здесь НЕ импортируется тяжёлая matplotlib.
- Все названия (русские и английские) вычисляются ОДИН раз при импорте модуля:
  дальше поиск имени — это словарное обращение по индексу ближайшего цвета.
- Ближайший цвет ищется перебором по numpy: палитра всего из 949 цветов,
  это микросекунды, а KD-дерево не оправдывает зависимость scipy (~120 МБ).
- Повторные запросы кэшируются (lru_cache), а точное совпадение с цветом
  палитры распознаётся мгновенно по словарю (расстояние 0).
- Поиск выполняется синхронно и занимает микросекунды, поэтому выносить его в
  ProcessPoolExecutor (runBlocking) избыточно: накладные расходы на передачу
  данных между процессами на порядки больше самого поиска. '''

from functools import lru_cache

import numpy as np

from modules.colorNamesData import NAMES_HEX

# --- Палитра (предвычисляется один раз при импорте) ---

NAMES_EN_RAW: tuple[str, ...] = tuple(name for name, _ in NAMES_HEX)

_PACKED: tuple[int, ...] = tuple(int(hex_value, 16) for _, hex_value in NAMES_HEX)

_RGB: np.ndarray = np.array(
    [[(p >> 16) & 0xFF, (p >> 8) & 0xFF, p & 0xFF] for p in _PACKED],
    dtype=np.int32,
)


# Максимальное евклидово расстояние в RGB-кубе: sqrt(3) * 255.
_MAX_DIST: float = 441.67295593


def _ruPrefix(full: str) -> str | None:
    '''Автоматическая префиксная форма: "тёмный" -> "тёмно-", "синий" -> "сине-".'''
    if full.endswith(('ый', 'ой')):
        return full[:-2] + 'о-'
    if full.endswith('ий'):
        stem = full[:-2]
        return stem + ('о-' if stem and stem[-1] in 'кгх' else 'е-')
    return None


def _full(entry) -> str:
    '''Полная форма слова из словаря.'''
    return entry if isinstance(entry, str) else entry[0]


def _prefixOf(entry) -> str | None:
    '''Префиксная форма слова из словаря (None — префикса нет).'''
    return _ruPrefix(entry) if isinstance(entry, str) else entry[1]


def _composeRu(name: str) -> str | None:
    '''Собирает русское название из английских слов по словарю _WORDS.
    Возвращает None, если в названии есть незнакомое слово — тогда
    останется английский вариант.'''
    tokens = name.replace('/', ' ').split()
    if not tokens:
        return None
    base = _WORDS.get(tokens[-1])
    if base is None:
        return None
    fulls: list[str] = []
    adjectives: list[str] = []
    for token in tokens[:-1]:
        if token in _ADVERBS:
            fulls.append(_ADVERBS[token])
        else:
            adjectives.append(token)
    chain = ''
    if adjectives:
        # Последнее прилагательное прирастает к базе цепочкой ("тёмно-синий"),
        # предыдущие остаются отдельными словами и идут в исходном порядке
        # ("светлый лесной зелёный", "тёмный пастельно-зелёный").
        for token in adjectives[:-1]:
            entry = _WORDS.get(token)
            if entry is None:
                return None
            fulls.append(_full(entry))
        last_entry = _WORDS.get(adjectives[-1])
        if last_entry is None:
            return None
        last_prefix = _prefixOf(last_entry)
        if last_prefix is None:
            fulls.append(_full(last_entry))
        else:
            chain = last_prefix
    head = ' '.join(fulls)
    tail = chain + _full(base)
    return f'{head} {tail}' if head else tail


# --- Публичный API (NAMES/NAMES_RU/NAMES_EN/_EXACT определяются ниже) ---

def _searchNearest(rgb: int) -> tuple[int, float]:
    '''Ближайший цвет палитры перебором по numpy (949 цветов — микросекунды).'''
    r, g, b = (rgb >> 16) & 0xFF, (rgb >> 8) & 0xFF, rgb & 0xFF
    # Целочисленные квадраты расстояний: сравнение точное, без float-ошибок,
    # временных float-массивов нет, sqrt — один раз для победителя.
    dist2 = (_RGB[:, 0] - r) ** 2 + (_RGB[:, 1] - g) ** 2 + (_RGB[:, 2] - b) ** 2
    idx = int(np.argmin(dist2))
    return idx, float(np.sqrt(dist2[idx]))


@lru_cache(maxsize=16384)
def _nearestCached(rgb: int) -> tuple[int, float]:
    '''Кэш ближайшего цвета: точное совпадение из палитры -> мгновенно.'''
    idx = _EXACT.get(rgb)
    if idx is not None:
        return idx, 0.0
    return _searchNearest(rgb)


def nearestIndex(rgb: int) -> tuple[int, float]:
    '''Индекс ближайшего цвета палитры и расстояние до него (евклидово в RGB).'''
    return _nearestCached(int(rgb) & 0xFFFFFF)


def similarity(dist: float) -> str:
    '''Строка похожести по расстоянию, как и раньше: "95%".'''
    sim = max(0.0, 100.0 * (1.0 - dist / _MAX_DIST))
    return f'{int(round(sim, 2))}%'


def getName(rgb: int, lang: str = 'ru') -> tuple[str, str]:
    '''(название, похожесть) для цвета 0xRRGGBB.
    lang: 'ru' (по умолчанию) или 'en'; неизвестный язык -> русский.'''
    idx, dist = _nearestCached(int(rgb) & 0xFFFFFF)
    key = lang.lower() if isinstance(lang, str) else ''
    table = NAMES.get(key, NAMES_RU)
    return table[idx], similarity(dist)


def getBoth(rgb: int) -> tuple[str, str, str]:
    '''(русское название, английское название, похожесть).'''
    idx, dist = _nearestCached(int(rgb) & 0xFFFFFF)
    return NAMES_RU[idx], NAMES_EN[idx], similarity(dist)


# --- Словарь перевода слов XKCD-названий ---
# Значение: 'полная форма' (префикс выводится автоматически) либо
# ('полная форма', 'префикс-'/None), где None = слова-префикса не бывает.

_ADVERBS: dict[str, str] = {
    'very': 'очень', 'really': 'очень', 'almost': 'почти',
    'slightly': 'слегка', 'kinda': 'слегка', 'sorta': 'слегка',
}

_WORDS: dict[str, str | tuple[str, str | None]] = {
    # Базовые цвета
    'red': 'красный', 'orange': 'оранжевый', 'yellow': 'жёлтый',
    'green': 'зелёный', 'blue': 'синий', 'purple': 'фиолетовый',
    'pink': 'розовый', 'brown': 'коричневый', 'black': 'чёрный',
    'white': 'белый', 'grey': 'серый', 'teal': 'бирюзовый',
    'cyan': 'циановый', 'magenta': 'маджентовый', 'violet': 'фиолетовый',
    'lavender': 'лавандовый', 'lavendar': 'лавандовый',
    'lilac': 'сиреневый', 'liliac': 'сиреневый', 'mauve': 'лиловый',
    'maroon': 'бордовый', 'burgundy': 'бордовый', 'bordeaux': 'бордовый',
    'claret': 'бордовый', 'crimson': 'багровый', 'scarlet': 'алый',
    'olive': 'оливковый', 'khaki': ('хаки', None), 'beige': 'бежевый',
    'cream': 'кремовый', 'creme': 'кремовый', 'tan': ('бежево-коричневый', 'бежево-'),
    'gold': 'золотой', 'golden': 'золотистый', 'goldenrod': 'золотистый',
    'silver': 'серебристый', 'amber': 'янтарный', 'turquoise': 'бирюзовый',
    'aqua': 'аквамариновый', 'aquamarine': 'аквамариновый', 'azure': 'лазурный',
    'cerulean': 'лазурный', 'indigo': ('индиго', None),
    'ultramarine': ('ультрамарин', None), 'fuchsia': ('фуксия', None),
    'cocoa': ('какао', None), 'sepia': ('сепия', None), 'sienna': ('сиена', None),
    'siena': ('сиена', None), 'umber': ('умбра', None), 'lime': 'лаймовый',
    'mint': 'мятный', 'jade': 'нефритовый', 'chartreuse': 'салатовый',
    'celery': 'салатовый', 'kiwi': ('салатовый', 'салатово-'),
    'plum': 'сливовый', 'peach': 'персиковый', 'peachy': 'персиковый',
    'salmon': 'лососевый', 'coral': 'коралловый', 'rose': 'розовый',
    'cherry': 'вишнёвый', 'raspberry': 'малиновый', 'strawberry': 'клубничный',
    'ruby': 'рубиновый',
    # Оттеночные базы (природа, камни, металлы, ткани)
    'blood': 'кровавый', 'wine': 'винный', 'merlot': 'винный',
    'bile': 'желчный', 'clay': 'глиняный', 'copper': 'медный',
    'bronze': 'бронзовый', 'brass': 'латунный', 'steel': 'стальной',
    'iron': 'железный', 'denim': 'джинсовый', 'slate': 'аспидный',
    'stone': 'каменный', 'cement': 'цементный', 'sand': 'песочный',
    'sandy': 'песочный', 'sandstone': 'песчаниковый', 'dust': 'пыльный',
    'dusty': 'пыльный', 'dirt': 'грязный', 'dirty': 'грязный',
    'mud': 'грязный', 'muddy': 'грязный', 'ash': 'пепельный',
    'smoke': 'дымчатый', 'charcoal': 'угольный', 'graphite': 'графитовый',
    'moss': ('моховый', 'мохово-'), 'mossy': 'мшистый',
    'grass': 'травянистый', 'grassy': 'травянистый', 'leaf': 'лиственный',
    'leafy': 'лиственный', 'fern': 'папоротниковый', 'pine': 'хвойный',
    'spruce': 'еловый', 'algae': 'водорослевый', 'seaweed': 'водорослевый',
    'swamp': 'болотный', 'sea': 'морской', 'seafoam': ('серо-бирюзовый', 'серо-бирюзово-'),
    'sky': 'небесный', 'cloudy': 'облачный', 'ice': 'ледяной',
    'snow': 'снежный', 'night': 'ночной', 'midnight': 'полночный',
    'dusk': 'сумеречный', 'dusky': 'сумеречный', 'twilight': 'сумеречный',
    'stormy': 'штормовой', 'ocean': ('океанский', None), 'marine': 'морской',
    'fire': 'огненный', 'lava': 'лавовый', 'sun': 'солнечный',
    'sunny': 'солнечный', 'sunshine': 'солнечный', 'sunflower': 'подсолнуховый',
    'lemon': 'лимонный', 'honey': 'медовый', 'caramel': 'карамельный',
    'chocolate': 'шоколадный', 'mocha': 'шоколадный', 'coffee': 'кофейный',
    'vanilla': 'ванильный', 'milk': 'молочный', 'butter': 'маслянистый',
    'mustard': 'горчичный', 'pumpkin': 'тыквенный', 'squash': 'тыквенный',
    'carrot': 'морковный', 'tomato': 'томатный', 'tangerine': 'мандариновый',
    'melon': 'дынный', 'banana': 'банановый', 'mango': 'манговый',
    'grapefruit': 'грейпфрутовый', 'watermelon': 'арбузный',
    'pea': ('гороховый', 'горохово-'), 'bean': 'бобовый', 'peanut': 'арахисовый',
    'wheat': 'пшеничный', 'straw': 'соломенный',
    'sage': 'шалфейный', 'minty': 'мятный', 'spearmint': 'мятный',
    'tea': 'чайный', 'sap': 'смолистый', 'lichen': 'лишайниковый',
    'cranberry': 'клюквенный',
}

# Модификаторы степени и характера
_WORDS.update({
    'dark': 'тёмный', 'light': 'светлый', 'pale': 'бледный',
    'bright': 'яркий', 'hot': ('яркий', 'ярко-'), 'dull': 'тусклый',
    'drab': 'блёклый', 'faded': ('выцветший', None), 'flat': 'матовый',
    'soft': ('мягкий', None), 'warm': ('тёплый', None), 'cool': 'холодный',
    'deep': 'глубокий', 'rich': ('насыщенный', None), 'vivid': ('насыщенный', None),
    'vibrant': ('яркий', None), 'strong': ('насыщенный', None),
    'pure': ('чистый', None), 'clear': 'прозрачный', 'true': ('чистый', None),
    'old': ('старый', None), 'fresh': ('свежий', None), 'raw': ('натуральный', None),
    'dried': ('высохший', None), 'nasty': 'мерзкий', 'gross': 'противный',
    'ugly': ('уродливый', None), 'weird': ('странный', None),
    'bland': 'невзрачный', 'boring': ('скучный', None), 'sick': 'болезненный',
    'sickly': 'болезненный', 'icky': 'мерзкий', 'toxic': 'токсичный',
    'poison': 'ядовитый', 'radioactive': 'радиоактивный',
    'fluorescent': 'флуоресцентный', 'fluro': 'флуоресцентный',
    'electric': ('электрический', None), 'neon': ('неоновый', None),
    'pastel': 'пастельный', 'metallic': ('металлический', None),
    'darkish': 'темноватый', 'lightish': 'светловатый',
    'lighter': ('более светлый', None),
    'mid': 'средний', 'medium': 'средний', 'primary': ('основной', None),
    'acid': 'кислотный', 'highlighter': 'маркерный',
    'hospital': ('больничный', None), 'hunter': ('охотничий', None),
    # Формы "-ish/-y"
    'bluey': 'синеватый', 'bluish': 'синеватый', 'greenish': 'зеленоватый',
    'greeny': 'зеленоватый', 'yellowish': 'желтоватый', 'yellowy': 'желтоватый',
    'reddish': 'красноватый', 'reddy': 'красноватый', 'brownish': 'коричневатый',
    'browny': 'коричневатый', 'greyish': 'сероватый', 'pinkish': 'розоватый',
    'pinky': 'розоватый', 'purpleish': 'фиолетоватый', 'purpley': 'фиолетоватый',
    'purplish': 'фиолетоватый', 'purply': 'фиолетоватый',
    'orangeish': 'оранжеватый', 'orangey': 'оранжеватый', 'orangish': 'оранжеватый',
    'tealish': 'бирюзоватый',
    # Слитные имена из палитры ("darkblue" и т.п.)
    'darkblue': ('тёмно-синий', None), 'darkgreen': ('тёмно-зелёный', None),
    'lightblue': ('голубой', 'голубо-'), 'lightgreen': ('светло-зелёный', None),
    'bluegreen': ('сине-зелёный', None), 'greenblue': ('сине-зелёный', None),
    'bluegrey': ('серо-синий', None), 'greyblue': ('серо-синий', None),
    'orangered': ('оранжево-красный', None), 'yellowgreen': ('жёлто-зелёный', None),
})

# Фрукты, еда, животные, предметы и «странности» XKCD
_WORDS.update({
    'baby': ('нежный', 'нежно-'), 'apple': 'яблочный', 'apricot': 'абрикосовый',
    'avocado': 'авокадовый', 'aubergine': 'баклажановый', 'eggplant': 'баклажановый',
    'auburn': 'каштановый', 'chestnut': 'каштановый', 'hazel': 'ореховый',
    'berry': 'ягодный', 'butterscotch': 'карамельный',
    'bubblegum': 'жвачный', 'gum': 'жвачный', 'bubble': 'пузырчатый',
    'barbie': ('барби', None), 'barney': ('барни', None),
    'battleship': ('броненосный', None), 'bottle': 'бутылочный',
    'brick': 'кирпичный', 'british': ('британский', None),
    'racing': ('гоночный', None), 'bruise': 'синяковый',
    'buff': ('бежево-жёлтый', None), 'burnt': ('жжёный', None),
    'cadet': ('кадетский', None), 'camel': ('верблюжий', None),
    'camo': 'камуфляжный', 'camouflage': 'камуфляжный',
    'army': ('армейский', None), 'military': ('армейский', None),
    'canary': 'канареечный', 'candy': 'конфетный', 'carmine': 'карминовый',
    'carnation': 'гвоздичный', 'carolina': ('каролинский', None),
    'celadon': 'селадоновый', 'cerise': ('вишнёво-розовый', None),
    'cheese': 'сырный', 'cinnamon': 'коричный', 'cobalt': 'кобальтовый',
    'cornflower': 'васильковый', 'custard': ('заварной', None),
    'dandelion': 'одуванчиковый', 'desert': 'пустынный',
    'diarrhea': 'болезненный', 'dodger': ('сочный', 'сочно-'),
    'duck': ('утиный', None), 'earth': 'земляной', 'easter': 'пасхальный',
    'ecru': ('серо-бежевый', None), 'egg': 'яичный',
    'eggshell': ('яично-белый', None), 'emerald': 'изумрудный',
    'engine': 'моторный', 'evergreen': ('вечнозелёный', None),
    'fawn': 'палевый', 'foam': 'пенный', 'forest': ('лесной', None),
    'forrest': ('лесной', None), 'french': ('французский', None),
    'frog': ('лягушачий', None), 'heather': 'вересковый',
    'heliotrope': 'гелиотроповый', 'gunmetal': ('тёмно-стальной', None),
    'indian': ('индийский', None), 'iris': 'ирисовый',
    'irish': ('ирландский', None), 'jungle': ('джунглевый', None),
    'kelly': ('яркий', 'ярко-'), 'kelley': ('яркий', 'ярко-'),
    'kermit': 'кермитовый', 'key': 'ключевой', 'lawn': ('газонный', None),
    'leather': ('кожаный', None), 'lipstick': ('алый', 'ало-'),
    'macaroni': 'макаронный', 'mahogany': 'махагоновый',
    'maize': 'кукурузный', 'manilla': ('манильский', None),
    'marigold': 'солнечный', 'mushroom': ('грибной', None),
    'mulberry': 'шелковичный', 'muted': ('приглушённый', None),
    'murky': ('мутный', 'мутно-'), 'navy': ('тёмно-синий', None),
    'nice': ('симпатичный', None), 'off': ('бледный', 'бледно-'),
    'orchid': ('сиреневый', 'сиренево-'), 'parchment': 'пергаментный',
    'peacock': ('павлиний', None), 'pear': 'грушевый',
    'periwinkle': ('лавандовый', 'лавандово-'),
    'perrywinkle': ('лавандовый', 'лавандово-'), 'petrol': 'бирюзовый',
    'pig': ('свиной', 'свино-'), 'piss': ('мутный', 'мутно-'),
    'pistachio': 'фисташковый', 'poo': 'грязный', 'poop': 'грязный',
    'shit': 'грязный', 'puke': 'рвотный', 'barf': 'рвотный',
    'vomit': 'рвотный', 'powder': ('пудровый', 'пудрово-'),
    'prussian': ('прусский', None), 'puce': ('лилово-коричневый', None),
    'putty': ('бежево-серый', None), 'rod': ('стальной', None),
    'rosa': 'розовый', 'rosy': 'розоватый', 'rouge': 'румяный',
    'royal': ('королевский', None), 'russet': ('красновато-коричневый', None),
    'rust': 'ржавый', 'rusty': 'ржавый', 'saffron': 'шафрановый',
    'sapphire': 'сапфировый', 'shamrock': 'клеверный',
    'shell': 'ракушечный', 'shocking': ('шокирующий', None),
    'slime': 'слизистый', 'snot': 'сопливый', 'soup': 'суповый',
    'spring': 'весенний', 'taupe': ('серо-коричневый', None),
    'toupe': ('серо-коричневый', None), 'terra': 'терракотовый',
    'cotta': 'терракотовый', 'terracota': 'терракотовый',
    'terracotta': 'терракотовый', 'tiffany': ('бирюзово-голубой', None),
    'topaz': 'топазовый', 'tree': 'древесный', 'turtle': 'черепаховый',
    'urple': 'фиолетовый', 'velvet': 'бархатный',
    'vermillion': 'киноварный', 'viridian': 'изумрудный',
    'wisteria': 'глициниевый', 'windows': 'оконный',
    'wintergreen': 'мятный', 'water': 'водянистый',
    'adobe': 'терракотовый', 'asparagus': 'спаржевый',
    'booger': 'сопливый', 'blurple': ('сине-фиолетовый', None),
    'burple': ('сине-фиолетовый', None),
    # Дозаполнение словаря (первая заливка была неполной)
    'amethyst': 'аметистовый', 'azul': 'синий', 'blueberry': 'черничный',
    'blush': 'румяный', 'grape': 'виноградный',
    'ocher': 'охристый', 'ochre': 'охристый', 'ocre': 'охристый',
})

# --- Точные замены отдельных названий (устойчивые идиомы и фразы) ---

_NAME_OVERRIDES: dict[str, str] = {
    'macaroni and cheese': 'макароны с сыром',
    'blue with a hint of purple': 'синий с лёгким оттенком фиолетового',
    "robin's egg": 'бирюзово-голубой',
    "robin's egg blue": 'бирюзово-голубой',
    'british racing green': 'тёмно-зелёный',
    'fire engine red': 'огненно-красный',
    'terra cotta': 'терракотовый',
    'washed out green': 'выцветший зелёный',
    'pea soup green': 'болотно-зелёный',
    'pea soup': 'болотно-зелёный',
    'sea foam green': 'серо-бирюзовый',
    'dried blood': 'тёмно-бордовый',
    'bubblegum pink': 'сочно-розовый',
    'bubble gum pink': 'сочно-розовый',
    'dodger blue': 'сочно-голубой',
    'windows blue': 'сочно-голубой',
    'sky blue': 'небесно-голубой',
    'carolina blue': 'небесно-голубой',
    'powder blue': 'светло-голубой',
    'off white': 'молочно-белый',
    'egg shell': 'молочно-белый',
    'ivory': 'слоновая кость',
    'baby blue': 'нежно-голубой',
    'baby puke green': 'болезненно-зелёный',
    'pig pink': 'нежно-розовый',
    'piss yellow': 'грязно-жёлтый',
    'petrol blue': 'тёмно-бирюзовый',
    'tiffany blue': 'бирюзово-голубой',
    'kermit green': 'лягушачий зелёный',
    'key lime': 'лаймовый',
    'lipstick red': 'алый',
    'burnt sienna': 'жжёная сиена',
    'raw sienna': 'натуральная сиена',
    'burnt umber': 'жжёная умбра',
    'raw umber': 'натуральная умбра',
    'snot': 'болезненно-зелёный',
    'booger': 'болезненно-зелёный',
    'poo': 'грязно-коричневый',
    'poop': 'грязно-коричневый',
    'shit': 'грязно-коричневый',
    'puke': 'рвотно-зелёный',
    'barney': 'сочно-фиолетовый',
    'aqua marine': 'аквамариновый',
    'barbie pink': 'сочно-розовый',
    'barney purple': 'сочно-фиолетовый',
    'battleship grey': 'стально-серый',
    'baby poo': 'грязно-жёлтый',
    'baby poop': 'грязно-жёлтый',
    'baby poop green': 'болезненно-зелёный',
    'baby shit green': 'болезненно-зелёный',
    'baby shit brown': 'болезненно-коричневый',
    'navy blue': 'тёмно-синий',
    'navy green': 'тёмно-сине-зелёный',
    'dark navy': 'тёмно-синий',
    'dark navy blue': 'тёмно-синий',
    'light navy': 'светло-синий',
    'light navy blue': 'светло-синий',
    'dark fuchsia': 'тёмно-фуксиевый',
    'burnt siena': 'жжёная сиена',
    'duck egg blue': 'бледно-бирюзовый',
    'eggshell blue': 'бледно-голубой',
    'golden rod': 'золотистый',
    'indigo blue': 'сине-фиолетовый',
    'ultramarine blue': 'тёмно-синий',
    'red wine': 'винно-красный',
    'robin egg blue': 'бирюзово-голубой',
    'rose pink': 'насыщенно-розовый',
    'rosy pink': 'светло-розовый',
}


def _capitalize(name: str) -> str:
    '''Первая буква — заглавная (для вывода в интерфейсе).'''
    return name[0].upper() + name[1:] if name else name


def _buildNames() -> tuple[tuple[str, ...], tuple[str, ...]]:
    '''Русские и английские названия всей палитры (вычисляется один раз).'''
    ru_list: list[str] = []
    en_list: list[str] = []
    for name in NAMES_EN_RAW:
        ru = _NAME_OVERRIDES.get(name) or _composeRu(name) or name
        ru_list.append(_capitalize(ru))
        en_list.append(_capitalize(name))
    return tuple(ru_list), tuple(en_list)


# --- Предвычисленные таблицы (главная оптимизация: имя = обращение по индексу) ---

NAMES_RU, NAMES_EN = _buildNames()

NAMES: dict[str, tuple[str, ...]] = {'ru': NAMES_RU, 'en': NAMES_EN}
LANGS: tuple[str, ...] = ('ru', 'en')
PALETTE_SIZE: int = len(NAMES_EN)

# Точные цвета палитры -> индекс (мгновенное распознавание, расстояние 0)
_EXACT: dict[int, int] = {packed: idx for idx, packed in enumerate(_PACKED)}


# --- Поиск цвета по названию (рус./англ.) ---

def _composeRuVariants(name: str) -> list[str]:
    '''Все формы русского названия ("тёмно-зелёный", "тёмный зелёный", ...)
    для индекса поиска: каждое прилагательное даёт варианты
    "префиксная/полная", а пробелы и дефисы в ключах всё равно стираются.'''
    tokens = name.replace('/', ' ').split()
    if not tokens:
        return []
    base = _WORDS.get(tokens[-1])
    if base is None:
        return []
    modifiers: list[list[str]] = []
    for token in tokens[:-1]:
        if token in _ADVERBS:
            modifiers.append([_ADVERBS[token]])
            continue
        entry = _WORDS.get(token)
        if entry is None:
            return []
        options = [_full(entry)]
        prefix = _prefixOf(entry)
        if prefix is not None:
            options.insert(0, prefix)  # префиксная форма — основная
        modifiers.append(options)
    combos: list[str] = ['']
    for options in modifiers:  # декартово произведение вариантов слов
        combos = [head + option for head in combos for option in options]
    return [combo + _full(base) for combo in combos]


def _nameKey(text: str) -> str:
    '''Нормализация названия: нижний регистр, ё -> е, только буквы.'''
    return ''.join(ch for ch in text.lower().replace('ё', 'е') if ch.isalpha())


def _buildNameIndex() -> tuple[dict[str, int], tuple[str, ...], tuple[str, ...]]:
    '''Индекс "название -> цвет" и ключи для префиксного поиска.
    Приоритет ключей: точные русские названия, английские, затем варианты
    написания — поэтому набранное имя всегда указывает на цвет,
    который отображается этим же именем.'''
    index: dict[str, int] = {}
    ru_keys: list[str] = []
    en_keys: list[str] = []
    for idx, (ru, en) in enumerate(zip(NAMES_RU, NAMES_EN)):
        ru_key, en_key = _nameKey(ru), _nameKey(en)
        ru_keys.append(ru_key)
        en_keys.append(en_key)
        if ru_key and ru_key not in index:
            index[ru_key] = _PACKED[idx]
    for idx, en in enumerate(NAMES_EN):
        en_key = _nameKey(en)
        if en_key and en_key not in index:
            index[en_key] = _PACKED[idx]
    for idx, en in enumerate(NAMES_EN_RAW):
        # Все способы написания ("тёмно-зелёный", "тёмный зелёный", ...)
        for variant in _composeRuVariants(en):
            key = _nameKey(variant)
            if key and key not in index:
                index[key] = _PACKED[idx]
    return index, tuple(ru_keys), tuple(en_keys)


_NAME_TO_RGB: dict[str, int]
_RU_NAME_KEYS: tuple[str, ...]
_EN_NAME_KEYS: tuple[str, ...]
_NAME_TO_RGB, _RU_NAME_KEYS, _EN_NAME_KEYS = _buildNameIndex()


def findByName(query: str) -> int | None:
    '''Цвет 0xRRGGBB по названию ("красный", "sky blue", "тёмно-зелёный").
    Возвращает None, если название неизвестно. Регистр, пробелы, дефисы,
    знаки и буква ё не влияют.'''
    if not isinstance(query, str):
        return None
    return _NAME_TO_RGB.get(_nameKey(query))


def findByNamePrefix(query: str, limit: int = 25) -> list[str]:
    '''Русские названия цветов, начинающиеся с query (для автодополнения).
    Совпадения ищутся и среди русских, и среди английских названий;
    одинаковые подписи разных цветов показываются один раз.'''
    key = _nameKey(query) if isinstance(query, str) else ''
    if not key:
        return []
    result: list[str] = []
    seen_names: set[str] = set()
    for keys in (_RU_NAME_KEYS, _EN_NAME_KEYS):
        for idx, name_key in enumerate(keys):
            if not name_key.startswith(key):
                continue
            name = NAMES_RU[idx]
            if name in seen_names:
                continue
            seen_names.add(name)
            result.append(name)
            if len(result) >= limit:
                return result
    return result

