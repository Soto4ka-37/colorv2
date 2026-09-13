# -*- coding: utf-8 -*-
'''Класс Color: разбор HEX, свойства цвета и названия цветов (рус./англ.).

Названия цветов считает модуль colorNames (KD-дерево + кэш, все таблицы
предвычисляются при импорте — см. его докстринг). Сам поиск занимает
микросекунды, поэтому runBlocking здесь не используется: накладные расходы
ProcessPoolExecutor на порядки больше самого поиска. '''

import random

import disnake

from modules.colorNames import getName as _getNameOf, getBoth as _getBothOf

class ColorFormateException(Exception):
    pass

_WRONG_FORMAT = 'Неверный формат цвета! Используйте HEX, например #FFA500 или fafafa.'

class Color:
    def __init__(self, hex_color: str | None):
        '''Класс для работы с цветами
        hex_color: строка в формате HEX, например #FFA500, FFA500 или #FA0
        Свойства:
        - int: цвет в формате 0xRRGGBB
        - hex: цвет в формате #RRGGBB
        - text: цвет в формате RRGGBB (без #)
        - rgb: цвет в формате (R, G, B)
        - disnakeColor: цвет в формате disnake.Color
        '''

        if hex_color is None:
            raise ColorFormateException(_WRONG_FORMAT)
        if isinstance(hex_color, Color):
            self.int = hex_color.int
            self.hex = hex_color.hex
            self.text = hex_color.text
            self.rgb = hex_color.rgb
            self.disnakeColor = hex_color.disnakeColor
            return
        s = hex_color.strip().lstrip('#')
        if len(s) == 3:
            # CSS-сокращение: #f00 -> ff0000 (раньше int('f00', 16) молча
            # давал тёмно-зелёный 0x000f00 вместо красного)
            s = ''.join(ch * 2 for ch in s)
        if len(s) != 6:
            raise ColorFormateException(_WRONG_FORMAT)
        try:
            v = int(s, 16)
        except ValueError:
            raise ColorFormateException(_WRONG_FORMAT)

        self.int = v
        self.hex = f"#{v:06x}".upper()
        self.text = f"{v:06x}".upper()
        self.rgb = Color.hexToRgbTuple(self.hex)
        self.disnakeColor = disnake.Color(self.int)

    async def getName(self, lang: str = 'ru') -> tuple[str, str]:
        '''Название цвета: (название, похожесть).
        lang: 'ru' (по умолчанию) или 'en'.'''
        return _getNameOf(self.int, lang)

    async def getBothNames(self) -> tuple[str, str, str]:
        '''(русское название, английское название, похожесть).'''
        return _getBothOf(self.int)

    def __str__(self):
        return self.hex

    def __repr__(self):
        return f"Color({self.hex})"

    @staticmethod
    def hexToRgbTuple(hex_color: str) -> tuple[int, int, int]:
        """Конвертация hex в RGB кортеж"""
        hex_color = hex_color.lstrip('#')
        return (int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16))

def randomColor() -> Color:
    '''Генерирует случайный цвет'''
    return Color(f'#{random.randint(0, 0xFFFFFF):06x}')

