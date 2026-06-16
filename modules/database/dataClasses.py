from dataclasses import dataclass, field
from modules.color import Color

@dataclass
class DataColor:
    role_id: int
    hex_color: str = field(repr=False)
    color: Color = field(init=False)

    def __post_init__(self):
        self.color = Color(self.hex_color)