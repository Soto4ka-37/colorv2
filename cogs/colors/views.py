import disnake
import asyncio
from typing import Literal
from modules.ui import UniversalUiMessage, sendNotYour
from modules.color import Color
from modules.config import emoji

class ColorChoiseView(disnake.ui.View):
    def __init__(self, ui: UniversalUiMessage, colors: list[Color]):
        super().__init__(timeout=60)
        self.ui = ui
        self.value: Color | None | Literal[False] = None
        self._event = asyncio.Event()
        self.colors = colors
        
    async def wait(self) -> Color | None:
        await self._event.wait()
        return self.value
    
    async def on_timeout(self):
        self.value = None
        self._event.set()
        self.stop()

    async def handle_color_selection(self, inter: disnake.Interaction, index: int):
        if inter.author.id != self.ui.owner.id:
            return await sendNotYour(self.ui, inter)
        self.value = self.colors[index]
        self._event.set()
        self.stop()
        await inter.response.defer()

    @disnake.ui.button(label="1", style=disnake.ButtonStyle.blurple)
    async def color1(self, button: disnake.ui.Button, inter: disnake.Interaction):
        await self.handle_color_selection(inter, 0)

    @disnake.ui.button(label="2", style=disnake.ButtonStyle.blurple)
    async def color2(self, button: disnake.ui.Button, inter: disnake.Interaction):
        await self.handle_color_selection(inter, 1)

    @disnake.ui.button(label="3", style=disnake.ButtonStyle.blurple)
    async def color3(self, button: disnake.ui.Button, inter: disnake.Interaction):
        await self.handle_color_selection(inter, 2)

    @disnake.ui.button(label="4", style=disnake.ButtonStyle.blurple)
    async def color4(self, button: disnake.ui.Button, inter: disnake.Interaction):
        await self.handle_color_selection(inter, 3)

    @disnake.ui.button(label="5", style=disnake.ButtonStyle.blurple)
    async def color5(self, button: disnake.ui.Button, inter: disnake.Interaction):
        await self.handle_color_selection(inter, 4)

    @disnake.ui.button(emoji=emoji.CROSS, label="Отмена", style=disnake.ButtonStyle.red)
    async def cancel(self, button: disnake.ui.Button, inter: disnake.Interaction):
        if inter.author.id != self.ui.owner.id:
            return await sendNotYour(self.ui, inter)
        self.value = False
        self._event.set()
        self.stop()