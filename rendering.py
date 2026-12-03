"""Procedural 2D scenery and animated placeholder sprites for the RPG."""

from __future__ import annotations

import math
import re
from collections import deque
from pathlib import Path
import pygame

from mobs import DRAGON_ATTACK_DURATION, MOB_ATTACK_DURATION


PALETTE = {
    "village": (66, 108, 72), "forest": (40, 83, 58), "mountain": (93, 105, 103),
    "cave": (47, 49, 61), "plains": (128, 150, 83), "farm": (112, 126, 70),
    "county": (103, 127, 86), "port": (57, 108, 127), "church": (95, 118, 103),
    "capital": (137, 132, 107), "nether": (91, 49, 43),
}
_HUB_MAP_PATH = Path(__file__).resolve().parent / "places" / "Map hub.jfif"
_HUB_MAP_FALLBACK_PATH = Path(__file__).resolve().parent / "places" / "hub map.jfif"
_HUB_MAP: pygame.Surface | None = None
_HUB_MAP_LOADED = False
_HUB_MAP_SCALED: pygame.Surface | None = None
_HUB_MAP_SCALED_SIZE: tuple[int, int] | None = None
_FARM_MAP_PATH = Path(__file__).resolve().parent / "places" / "Miller's Farm.jfif"
_FARM_MAP: pygame.Surface | None = None
_FARM_MAP_LOADED = False
_FARM_MAP_SCALED: pygame.Surface | None = None
_FARM_MAP_SCALED_SIZE: tuple[int, int] | None = None
_CAVE_MAP_PATH = Path(__file__).resolve().parent / "mobs" / "monster bat" / "bat cave" / "Caves.jfif"
_CAVE_MAP: pygame.Surface | None = None
_CAVE_MAP_LOADED = False
_CAVE_MAP_SCALED: pygame.Surface | None = None
_CAVE_MAP_SCALED_SIZE: tuple[int, int] | None = None
_NETHER_MAP_PATH = Path(__file__).resolve().parent / "places" / "netherworldmap.jfif"
_NETHER_MAP: pygame.Surface | None = None
_NETHER_MAP_LOADED = False
_NETHER_MAP_SCALED: pygame.Surface | None = None
_NETHER_MAP_SCALED_SIZE: tuple[int, int] | None = None
_CAPITAL_MAP_PATH = Path(__file__).resolve().parent / "places" / "capital.jfif"
_CAPITAL_MAP: pygame.Surface | None = None
_CAPITAL_MAP_LOADED = False
_CAPITAL_MAP_SCALED: pygame.Surface | None = None
_CAPITAL_MAP_SCALED_SIZE: tuple[int, int] | None = None
_CHURCH_MAP_PATH = Path(__file__).resolve().parent / "places" / "Church.jfif"
_CHURCH_MAP: pygame.Surface | None = None
_CHURCH_MAP_LOADED = False
_CHURCH_MAP_SCALED: pygame.Surface | None = None
_CHURCH_MAP_SCALED_SIZE: tuple[int, int] | None = None
_COUNTY_MAP_PATH = Path(__file__).resolve().parent / "places" / "county.jfif"
_COUNTY_MAP: pygame.Surface | None = None
_COUNTY_MAP_LOADED = False
_COUNTY_MAP_SCALED: pygame.Surface | None = None
_COUNTY_MAP_SCALED_SIZE: tuple[int, int] | None = None
_PORT_MAP_PATH = Path(__file__).resolve().parent / "places" / "port.jfif"
_PORT_MAP: pygame.Surface | None = None
_PORT_MAP_LOADED = False
_PORT_MAP_SCALED: pygame.Surface | None = None
_PORT_MAP_SCALED_SIZE: tuple[int, int] | None = None
_PLAINS_MAP_PATH = Path(__file__).resolve().parent / "places" / "plains.jfif"
_PLAINS_MAP: pygame.Surface | None = None
_PLAINS_MAP_LOADED = False
_PLAINS_MAP_SCALED: pygame.Surface | None = None
_PLAINS_MAP_SCALED_SIZE: tuple[int, int] | None = None
_WOODS_MAP_PATH = Path(__file__).resolve().parent / "places" / "woods.jfif"
_WOODS_MAP: pygame.Surface | None = None
_WOODS_MAP_LOADED = False
_WOODS_MAP_SCALED: pygame.Surface | None = None
_WOODS_MAP_SCALED_SIZE: tuple[int, int] | None = None
_MOUNTAINS_MAP_PATH = Path(__file__).resolve().parent / "places" / "mountains"
_MOUNTAINS_MAP: pygame.Surface | None = None
_MOUNTAINS_MAP_LOADED = False
_MOUNTAINS_MAP_SCALED: pygame.Surface | None = None
_MOUNTAINS_MAP_SCALED_SIZE: tuple[int, int] | None = None
_MONSTER_BAT_ANIMATION: dict[str, list[pygame.Surface]] = {}
_DRAGON_ANIMATION: dict[tuple[str, bool], list[pygame.Surface]] = {}
_MOB_SPRITE_ANIMATION: dict[tuple[str, str, str], list[pygame.Surface]] = {}
_SLIME_ANIMATIONS: dict[str, list[pygame.Surface]] = {}
_SLIME_BACKGROUND_COLOR = (162, 162, 162)
_WARRIOR_ANIMATION_CACHE: dict[tuple[str, str], list[pygame.Surface]] = {}
_HERO_ANIMATION_CACHE: dict[tuple[str, str], tuple[list[pygame.Surface], pygame.Surface | None]] = {}
_MAGE_BASIC_ATTACK_FRAMES: list[pygame.Surface] | None = None
_MAGE_LIGHTNING_ATTACK_FRAMES: list[pygame.Surface] | None = None
_MARKSMAN_ATTACK_FRAMES: list[pygame.Surface] | None = None
_MARKSMAN_ARROW: pygame.Surface | None = None
_BALL_LIGHTNING: pygame.Surface | None = None
_MAGE_SKILL_PROJECTILES: dict[str, pygame.Surface] = {}
_MARKSMAN_SKILL_PROJECTILES: dict[str, pygame.Surface] = {}
_SCALED_FRAME_CACHE: dict[
    tuple[int, tuple[int, int]], tuple[pygame.Surface, pygame.Surface]
] = {}
MOB_SPRITE_SIZE = (48, 48)
CAPITAL_SHOP_ICON_ITEMS = {
    "wooden_sword", "iron_sword", "wooden_staff", "angelic_staff", "holy_sword",
    "ancient_bow", "wooden_bow", "magic_sword", "magic_bow", "magic_staff",
    "health_potion", "full_health", "mana_potion", "full_mana", "stamina_potion",
}
_CAPITAL_SHOP_ICON_CACHE: dict[str, pygame.Surface] = {}
_CAPITAL_SHOP_ICON_SIZE = (42, 42)
NPC_SPRITE_MAP = {
    ("village", "Guild Master"): "guild_master",
    ("village", "Guild Assistant"): "guild_assistant",
    ("village", "Village Shopkeeper"): "village_shopkeeper",
    ("village", "Villager"): "villager",
    ("village", "Farmer"): "farmer",
    ("county", "County Reeve"): "guild_master",
    ("county", "Villager"): "county_villager",
    ("county", "Traveler Merchant"): "traveler_merchant",
    ("port", "Fisher"): "fisher",
    ("farm", "Farmer"): "farmer",
    ("church", "Bishop"): "bishop",
    ("capital", "Capital Shopkeeper"): "capital_shopkeeper",
    ("capital", "King"): "king",
    ("capital", "Royal Guard"): "royal_guard",
}
HERO_RENDERED_SPRITE_SIZE = 52
NPC_SPRITE_SIZE = (HERO_RENDERED_SPRITE_SIZE, HERO_RENDERED_SPRITE_SIZE)
NPC_SPRITE_SIZE_OVERRIDES = {
    "bishop": (60, 60),
    "traveler_merchant": (64, 64),
}
_NPC_SPRITE_CACHE: dict[str, pygame.Surface] = {}
DRAGON_SIZE_MULTIPLIER = 5


def _smoothscale_cached(image: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    key = (id(image), size)
    cached = _SCALED_FRAME_CACHE.get(key)
    if cached is not None and cached[0] is image:
        return cached[1]
    scaled = pygame.transform.smoothscale(image, size)
    _SCALED_FRAME_CACHE[key] = (image, scaled)
    return scaled


def _strip_background(image: pygame.Surface, background_color: tuple[int, int, int] = (255, 255, 255), tolerance: int = 12) -> pygame.Surface:
    """Remove a solid background color while preserving the sprite body."""
    cleaned = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    cleaned.blit(image, (0, 0))
    background_mask = pygame.mask.from_threshold(
        image,
        background_color,
        (tolerance + 1, tolerance + 1, tolerance + 1),
    )
    background_mask.to_surface(surface=cleaned, setcolor=(0, 0, 0, 0), unsetcolor=None)
    return cleaned


def _strip_edge_connected_background(
    image: pygame.Surface,
    background_color: tuple[int, int, int] = (255, 255, 255),
    tolerance: int = 18,
) -> pygame.Surface:
    cleaned = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    cleaned.blit(image, (0, 0))
    background_mask = pygame.mask.from_threshold(
        image,
        background_color,
        (tolerance + 1, tolerance + 1, tolerance + 1, 255),
    )
    edge_background = pygame.mask.Mask(image.get_size())
    width, height = image.get_size()
    for component in background_mask.connected_components():
        bounds = component.get_bounding_rects()
        if any(
            rect.left == 0 or rect.top == 0 or rect.right == width or rect.bottom == height
            for rect in bounds
        ):
            edge_background.draw(component, (0, 0))
    edge_background.to_surface(surface=cleaned, setcolor=(0, 0, 0, 0), unsetcolor=None)
    return cleaned


def _strip_hero_sprite_background(image: pygame.Surface, hero_class: str) -> pygame.Surface:
    cleaned = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    cleaned.blit(image, (0, 0))
    width, height = image.get_size()
    visited = pygame.mask.Mask((width, height))
    queue = deque()

    def is_background(x: int, y: int) -> bool:
        color = image.get_at((x, y))
        if color.a == 0:
            return False
        if hero_class == "mage":
            return all(abs(color[index] - target) <= 24 for index, target in enumerate((188, 227, 226)))
        return color.b >= 90 and color.b - color.r >= 40 and color.b - color.g >= 25

    for x in range(width):
        queue.append((x, 0))
        queue.append((x, height - 1))
    for y in range(height):
        queue.append((0, y))
        queue.append((width - 1, y))

    while queue:
        x, y = queue.popleft()
        if visited.get_at((x, y)) or not is_background(x, y):
            continue
        visited.set_at((x, y))
        for offset_x in (-1, 0, 1):
            for offset_y in (-1, 0, 1):
                next_x, next_y = x + offset_x, y + offset_y
                if 0 <= next_x < width and 0 <= next_y < height and not visited.get_at((next_x, next_y)):
                    queue.append((next_x, next_y))

    for x in range(width):
        for y in range(height):
            if visited.get_at((x, y)):
                color = cleaned.get_at((x, y))
                cleaned.set_at((x, y), (color.r, color.g, color.b, 0))
    return cleaned


def _load_monster_bat_frames(direction: str) -> list[pygame.Surface]:
    key = direction.lower()
    if key in _MONSTER_BAT_ANIMATION:
        return _MONSTER_BAT_ANIMATION[key]
    base = Path(__file__).resolve().parent / "mobs" / "monster bat"
    frames: list[pygame.Surface] = []
    for index in range(1, 5):
        path = base / f"fly {direction} {index}.png"
        if not path.is_file():
            continue
        try:
            image = pygame.image.load(str(path))
            image = _strip_background(image)
            frames.append(pygame.transform.smoothscale(image, (44, 32)))
        except (OSError, pygame.error):
            continue
    if not frames:
        path = base / "idle when battle.png"
        try:
            if path.is_file():
                image = pygame.image.load(str(path))
                image = _strip_background(image)
                frames = [pygame.transform.smoothscale(image, (44, 32))]
        except (OSError, pygame.error):
            frames = []
    _MONSTER_BAT_ANIMATION[key] = frames
    return frames


def _monster_bat_frame(direction: str, tick: float, phase: float = 0.0) -> pygame.Surface | None:
    frames = _load_monster_bat_frames(direction)
    if not frames:
        return None
    frame_index = int((tick * 10 + phase) % len(frames))
    return frames[frame_index]


def _load_dragon_frames(direction: str, attacking: bool = False) -> list[pygame.Surface]:
    key = (direction.lower(), attacking)
    if key not in _DRAGON_ANIMATION:
        base = Path(__file__).resolve().parent / "mobs" / "Dragon" / "frames"
        frame_count = 7 if attacking else 3
        prefix = f"attack_{key[0]}" if attacking else key[0]
        _DRAGON_ANIMATION[key] = [
            pygame.image.load(str(base / f"{prefix}_{index}.png"))
            for index in range(1, frame_count + 1)
        ]
    return _DRAGON_ANIMATION[key]


def _dragon_frame(
    direction: str,
    tick: float,
    phase: float = 0.0,
    attacking: bool = False,
    attack_timer: float = 0.0,
) -> pygame.Surface:
    frames = _load_dragon_frames(direction, attacking)
    if attacking:
        elapsed = DRAGON_ATTACK_DURATION - attack_timer
        frame_index = min(len(frames) - 1, max(0, int(elapsed * len(frames) / DRAGON_ATTACK_DURATION)))
    else:
        frame_index = int((tick * 1.2 + phase * 0.15) % len(frames))
    return frames[frame_index]


def _load_slime_frames(variant: str = "Green Slime") -> list[pygame.Surface]:
    name = variant if variant in {"Green Slime", "Blue Slime", "Red Slime"} else "Green Slime"
    if name in _SLIME_ANIMATIONS:
        return _SLIME_ANIMATIONS[name]
    color = name.split()[0]
    base = Path(__file__).resolve().parent / "mobs" / f"{color} Slimes"
    if color == "Green":
        walk_names = [f"walk_{index:02d}.png" for index in range(1, 9)]
        idle_names = [f"idle_{index:02d}.png" for index in range(1, 9)]
    else:
        walk_names = [f"WALK {index}.png" for index in range(1, 9)]
        idle_names = [f"IDLE {index}.png" if index != 6 else "IDLE6.png" for index in range(1, 9)]
    frames: list[pygame.Surface] = []
    for filename in walk_names + idle_names:
        path = base / filename
        if not path.is_file():
            continue
        try:
            image = pygame.image.load(str(path))
            if color == "Green":
                image = _strip_background(image, _SLIME_BACKGROUND_COLOR, tolerance=20)
            else:
                white_background = pygame.mask.from_threshold(image, (255, 255, 255), (61, 61, 61, 255))
                gray_background = pygame.mask.from_threshold(image, _SLIME_BACKGROUND_COLOR, (20, 20, 20, 255))
                white_background.draw(gray_background, (0, 0))
                background = pygame.mask.Mask(image.get_size())
                for component in white_background.connected_components():
                    if any(
                        bounds.left == 0
                        or bounds.top == 0
                        or bounds.right == image.get_width()
                        or bounds.bottom == image.get_height()
                        for bounds in component.get_bounding_rects()
                    ):
                        background.draw(component, (0, 0))
                cleaned = pygame.Surface(image.get_size(), pygame.SRCALPHA)
                cleaned.blit(image, (0, 0))
                background.to_surface(surface=cleaned, setcolor=(0, 0, 0, 0), unsetcolor=None)
                image = cleaned
            bounds = image.get_bounding_rect().inflate(12, 12).clip(image.get_rect())
            if bounds.width and bounds.height:
                image = image.subsurface(bounds).copy()
                image = pygame.transform.smoothscale(image, (42, 28))
                for x in range(image.get_width()):
                    for y in range(image.get_height()):
                        if image.get_at((x, y)).a < 64:
                            image.set_at((x, y), (0, 0, 0, 0))
                frames.append(image)
        except (OSError, pygame.error):
            continue
        if len(frames) == 8:
            break
    _SLIME_ANIMATIONS[name] = frames
    return frames


def _slime_frame(tick: float, phase: float = 0.0, variant: str = "Green Slime") -> pygame.Surface | None:
    frames = _load_slime_frames(variant)
    if not frames:
        return None
    frame_index = int((tick * 8 + phase) % len(frames))
    return frames[frame_index]


def draw_landscape(surface: pygame.Surface, zone_key: str, width: int, top: int, height: int, tick: float) -> None:
    if zone_key == "village" and _draw_hub_map(surface, width, top, height):
        return
    if zone_key == "farm" and _draw_farm_map(surface, width, top, height):
        return
    if zone_key == "cave" and _draw_cave_map(surface, width, top, height):
        return
    if zone_key == "nether" and _draw_nether_map(surface, width, top, height):
        return
    if zone_key == "capital" and _draw_capital_map(surface, width, top, height):
        return
    if zone_key == "church" and _draw_church_map(surface, width, top, height):
        return
    if zone_key == "county" and _draw_county_map(surface, width, top, height):
        return
    if zone_key == "port" and _draw_port_map(surface, width, top, height):
        return
    if zone_key == "plains" and _draw_plains_map(surface, width, top, height):
        return
    if zone_key == "forest" and _draw_woods_map(surface, width, top, height):
        return
    if zone_key == "mountain" and _draw_mountains_map(surface, width, top, height):
        return

    base = PALETTE.get(zone_key, PALETTE["village"])
    surface.fill(base, (0, top, width, height))
    for row in range(top + 9, top + height, 34):
        for col in range(10, width, 43):
            offset = 10 if (row // 34) % 2 else 0
            x = col + offset
            shade = (4, 7, 3) if ((x // 43 + row // 34) % 3) else (9, 8, 4)
            pygame.draw.line(surface, tuple(max(0, min(255, v + d)) for v, d in zip(base, shade)), (x, row), (x + 4, row - 5), 1)

    if zone_key == "village":
        _draw_village_roads(surface, width, top, height)

    if zone_key in {"village", "county", "capital", "farm"}:
        _building(surface, (width * .12, top + 128), 112, 78, (177, 142, 98))
        _building(surface, (width * .73, top + 166), 130, 91, (160, 124, 86))
        if zone_key == "capital":
            _building(surface, (width * .38, top + 38), 250, 155, (184, 177, 155), castle=True)
        elif zone_key == "village":
            _tree(surface, (width * .51, top + 130), 1.75)
            pygame.draw.circle(surface, (117, 148, 77), (int(width * .51), int(top + 123)), 57, 2)
        elif zone_key == "farm":
            for index in range(4):
                rect = pygame.Rect(int(width * .24 + index * 92), top + 300, 74, 74)
                pygame.draw.rect(surface, (95, 69, 47), rect, border_radius=3)
                for line in range(1, 4):
                    pygame.draw.line(surface, (137, 100, 63), (rect.left + 3, rect.top + line * 18), (rect.right - 3, rect.top + line * 18), 2)
        elif zone_key == "county":
            pygame.draw.rect(surface, (129, 113, 83), (int(width * .25), top + 100, 240, 16), border_radius=5)
    elif zone_key == "forest":
        for x, y, scale in [(85, 180, 1.1), (235, 330, .8), (420, 150, 1.25), (660, 250, 1.0), (800, 410, .9)]:
            _tree(surface, (x, top + y), scale)
    elif zone_key == "mountain":
        for x, peak, size in [(65, 110, 180), (250, 65, 250), (505, 125, 195), (740, 70, 250)]:
            pygame.draw.polygon(surface, (80, 89, 91), [(x-size//2, top+350), (x, top+peak), (x+size//2, top+350)])
            pygame.draw.polygon(surface, (164, 169, 157), [(x, top+peak), (x+size//7, top+peak+54), (x-size//8, top+peak+37)])
    elif zone_key == "cave":
        for x in range(25, width, 115):
            pygame.draw.polygon(surface, (30, 32, 42), [(x, top), (x+28, top+118), (x+52, top)])
            pygame.draw.polygon(surface, (31, 32, 40), [(x+42, top+height), (x+69, top+height-114), (x+90, top+height)])
        pygame.draw.ellipse(surface, (19, 20, 29), (width//2-185, top+170, 370, 320))
        pygame.draw.ellipse(surface, (66, 57, 64), (width//2-187, top+170, 374, 322), 5)
    elif zone_key == "plains":
        for x in range(70, width, 120):
            pygame.draw.line(surface, (174, 183, 102), (x, top+370), (x+6, top+342), 2)
            pygame.draw.line(surface, (174, 183, 102), (x+9, top+372), (x+5, top+348), 2)
    elif zone_key == "port":
        pygame.draw.rect(surface, (49, 111, 145), (0, top + 365, width, height - 365))
        wave = int(math.sin(tick * 2.2) * 4)
        for row in range(top + 383, top + height, 27):
            pygame.draw.line(surface, (91, 157, 176), (20 + wave, row), (width - 20, row), 2)
        pygame.draw.polygon(surface, (137, 101, 67), [(width * .38, top+360), (width * .57, top+360), (width * .68, top+height), (width * .44, top+height)])
        for x in range(int(width*.43), int(width*.64), 36):
            pygame.draw.line(surface, (96, 66, 48), (x, top+380), (x+42, top+height), 3)
    elif zone_key == "church":
        pygame.draw.rect(surface, (175, 161, 125), (width//2-118, top+112, 236, 266), border_radius=7)
        pygame.draw.polygon(surface, (72, 81, 76), [(width//2-145, top+120), (width//2, top+35), (width//2+145, top+120)])
        pygame.draw.rect(surface, (94, 72, 57), (width//2-24, top+275, 48, 103), border_radius=16)
        for x in (width//2-80, width//2+80):
            pygame.draw.rect(surface, (217, 209, 176), (x-12, top+175, 24, 55), border_radius=10)
        pygame.draw.circle(surface, (123, 177, 174), (int(width*.75), int(top+320)), 56, 3)
    elif zone_key == "nether":
        pygame.draw.polygon(surface, (160, 55, 30), [(0, top+330), (width*.19, top+280), (width*.36, top+370), (width*.6, top+286), (width*.79, top+355), (width, top+295), (width, top+height), (0, top+height)])
        pygame.draw.polygon(surface, (235, 113, 43), [(0, top+420), (width*.23, top+379), (width*.4, top+457), (width*.68, top+386), (width, top+445), (width, top+510), (0, top+520)])
        for x, y, size in [(85,160,60),(310,215,50),(650,145,72),(810,220,57)]:
            pygame.draw.polygon(surface, (65, 46, 44), [(x-size,top+y+110),(x,top+y),(x+size,top+y+110)])
    pygame.draw.line(surface, (232, 204, 147), (12, top+5), (width-12, top+5), 2)


def _load_hub_map() -> pygame.Surface | None:
    global _HUB_MAP, _HUB_MAP_LOADED
    if not _HUB_MAP_LOADED:
        _HUB_MAP_LOADED = True
        for path in (_HUB_MAP_PATH, _HUB_MAP_FALLBACK_PATH):
            try:
                image = pygame.image.load(str(path))
                if pygame.display.get_init() and pygame.display.get_surface():
                    image = image.convert()
                _HUB_MAP = image
                break
            except (OSError, pygame.error):
                _HUB_MAP = None
    return _HUB_MAP


def _draw_hub_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _HUB_MAP_SCALED, _HUB_MAP_SCALED_SIZE
    image = _load_hub_map()
    if image is None:
        return False

    target_size = (width, height)
    if _HUB_MAP_SCALED_SIZE != target_size:
        _HUB_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _HUB_MAP_SCALED_SIZE = target_size
    surface.blit(_HUB_MAP_SCALED, (0, top))
    return True


def _load_farm_map() -> pygame.Surface | None:
    global _FARM_MAP, _FARM_MAP_LOADED
    if not _FARM_MAP_LOADED:
        _FARM_MAP_LOADED = True
        try:
            _FARM_MAP = pygame.image.load(str(_FARM_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _FARM_MAP = _FARM_MAP.convert()
        except (OSError, pygame.error):
            _FARM_MAP = None
    return _FARM_MAP


def _draw_farm_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _FARM_MAP_SCALED, _FARM_MAP_SCALED_SIZE
    image = _load_farm_map()
    if image is None:
        return False

    target_size = (width, height)
    if _FARM_MAP_SCALED_SIZE != target_size:
        _FARM_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _FARM_MAP_SCALED_SIZE = target_size
    surface.blit(_FARM_MAP_SCALED, (0, top))
    return True


def _load_cave_map() -> pygame.Surface | None:
    global _CAVE_MAP, _CAVE_MAP_LOADED
    if not _CAVE_MAP_LOADED:
        _CAVE_MAP_LOADED = True
        try:
            _CAVE_MAP = pygame.image.load(str(_CAVE_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _CAVE_MAP = _CAVE_MAP.convert()
        except (OSError, pygame.error):
            _CAVE_MAP = None
    return _CAVE_MAP


def _draw_cave_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _CAVE_MAP_SCALED, _CAVE_MAP_SCALED_SIZE
    image = _load_cave_map()
    if image is None:
        return False

    target_size = (width, height)
    if _CAVE_MAP_SCALED_SIZE != target_size:
        _CAVE_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _CAVE_MAP_SCALED_SIZE = target_size
    surface.blit(_CAVE_MAP_SCALED, (0, top))
    return True


def _load_netherworld_map() -> pygame.Surface | None:
    global _NETHER_MAP, _NETHER_MAP_LOADED
    if not _NETHER_MAP_LOADED:
        _NETHER_MAP_LOADED = True
        try:
            _NETHER_MAP = pygame.image.load(str(_NETHER_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _NETHER_MAP = _NETHER_MAP.convert()
        except (OSError, pygame.error):
            _NETHER_MAP = None
    return _NETHER_MAP


def _draw_nether_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _NETHER_MAP_SCALED, _NETHER_MAP_SCALED_SIZE
    image = _load_netherworld_map()
    if image is None:
        return False

    target_size = (width, height)
    if _NETHER_MAP_SCALED_SIZE != target_size:
        _NETHER_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _NETHER_MAP_SCALED_SIZE = target_size
    surface.blit(_NETHER_MAP_SCALED, (0, top))
    return True


def _load_capital_map() -> pygame.Surface | None:
    global _CAPITAL_MAP, _CAPITAL_MAP_LOADED
    if not _CAPITAL_MAP_LOADED:
        _CAPITAL_MAP_LOADED = True
        try:
            _CAPITAL_MAP = pygame.image.load(str(_CAPITAL_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _CAPITAL_MAP = _CAPITAL_MAP.convert()
        except (OSError, pygame.error):
            _CAPITAL_MAP = None
    return _CAPITAL_MAP


def _draw_capital_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _CAPITAL_MAP_SCALED, _CAPITAL_MAP_SCALED_SIZE
    image = _load_capital_map()
    if image is None:
        return False

    target_size = (width, height)
    if _CAPITAL_MAP_SCALED_SIZE != target_size:
        _CAPITAL_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _CAPITAL_MAP_SCALED_SIZE = target_size
    surface.blit(_CAPITAL_MAP_SCALED, (0, top))
    return True


def _load_church_map() -> pygame.Surface | None:
    global _CHURCH_MAP, _CHURCH_MAP_LOADED
    if not _CHURCH_MAP_LOADED:
        _CHURCH_MAP_LOADED = True
        try:
            _CHURCH_MAP = pygame.image.load(str(_CHURCH_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _CHURCH_MAP = _CHURCH_MAP.convert()
        except (OSError, pygame.error):
            _CHURCH_MAP = None
    return _CHURCH_MAP


def _draw_church_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _CHURCH_MAP_SCALED, _CHURCH_MAP_SCALED_SIZE
    image = _load_church_map()
    if image is None:
        return False

    target_size = (width, height)
    if _CHURCH_MAP_SCALED_SIZE != target_size:
        _CHURCH_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _CHURCH_MAP_SCALED_SIZE = target_size
    surface.blit(_CHURCH_MAP_SCALED, (0, top))
    return True


def _load_county_map() -> pygame.Surface | None:
    global _COUNTY_MAP, _COUNTY_MAP_LOADED
    if not _COUNTY_MAP_LOADED:
        _COUNTY_MAP_LOADED = True
        try:
            _COUNTY_MAP = pygame.image.load(str(_COUNTY_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _COUNTY_MAP = _COUNTY_MAP.convert()
        except (OSError, pygame.error):
            _COUNTY_MAP = None
    return _COUNTY_MAP


def _draw_county_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _COUNTY_MAP_SCALED, _COUNTY_MAP_SCALED_SIZE
    image = _load_county_map()
    if image is None:
        return False

    target_size = (width, height)
    if _COUNTY_MAP_SCALED_SIZE != target_size:
        _COUNTY_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _COUNTY_MAP_SCALED_SIZE = target_size
    surface.blit(_COUNTY_MAP_SCALED, (0, top))
    return True


def _load_port_map() -> pygame.Surface | None:
    global _PORT_MAP, _PORT_MAP_LOADED
    if not _PORT_MAP_LOADED:
        _PORT_MAP_LOADED = True
        try:
            _PORT_MAP = pygame.image.load(str(_PORT_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _PORT_MAP = _PORT_MAP.convert()
        except (OSError, pygame.error):
            _PORT_MAP = None
    return _PORT_MAP


def _draw_port_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _PORT_MAP_SCALED, _PORT_MAP_SCALED_SIZE
    image = _load_port_map()
    if image is None:
        return False

    target_size = (width, height)
    if _PORT_MAP_SCALED_SIZE != target_size:
        _PORT_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _PORT_MAP_SCALED_SIZE = target_size
    surface.blit(_PORT_MAP_SCALED, (0, top))
    return True


def _load_plains_map() -> pygame.Surface | None:
    global _PLAINS_MAP, _PLAINS_MAP_LOADED
    if not _PLAINS_MAP_LOADED:
        _PLAINS_MAP_LOADED = True
        try:
            _PLAINS_MAP = pygame.image.load(str(_PLAINS_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _PLAINS_MAP = _PLAINS_MAP.convert()
        except (OSError, pygame.error):
            _PLAINS_MAP = None
    return _PLAINS_MAP


def _draw_plains_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _PLAINS_MAP_SCALED, _PLAINS_MAP_SCALED_SIZE
    image = _load_plains_map()
    if image is None:
        return False

    target_size = (width, height)
    if _PLAINS_MAP_SCALED_SIZE != target_size:
        _PLAINS_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _PLAINS_MAP_SCALED_SIZE = target_size
    surface.blit(_PLAINS_MAP_SCALED, (0, top))
    return True


def _load_woods_map() -> pygame.Surface | None:
    global _WOODS_MAP, _WOODS_MAP_LOADED
    if not _WOODS_MAP_LOADED:
        _WOODS_MAP_LOADED = True
        try:
            _WOODS_MAP = pygame.image.load(str(_WOODS_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _WOODS_MAP = _WOODS_MAP.convert()
        except (OSError, pygame.error):
            _WOODS_MAP = None
    return _WOODS_MAP


def _draw_woods_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _WOODS_MAP_SCALED, _WOODS_MAP_SCALED_SIZE
    image = _load_woods_map()
    if image is None:
        return False

    target_size = (width, height)
    if _WOODS_MAP_SCALED_SIZE != target_size:
        _WOODS_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _WOODS_MAP_SCALED_SIZE = target_size
    surface.blit(_WOODS_MAP_SCALED, (0, top))
    return True


def _load_mountains_map() -> pygame.Surface | None:
    global _MOUNTAINS_MAP, _MOUNTAINS_MAP_LOADED
    if not _MOUNTAINS_MAP_LOADED:
        _MOUNTAINS_MAP_LOADED = True
        try:
            _MOUNTAINS_MAP = pygame.image.load(str(_MOUNTAINS_MAP_PATH))
            if pygame.display.get_init() and pygame.display.get_surface():
                _MOUNTAINS_MAP = _MOUNTAINS_MAP.convert()
        except (OSError, pygame.error):
            _MOUNTAINS_MAP = None
    return _MOUNTAINS_MAP


def _draw_mountains_map(surface: pygame.Surface, width: int, top: int, height: int) -> bool:
    global _MOUNTAINS_MAP_SCALED, _MOUNTAINS_MAP_SCALED_SIZE
    image = _load_mountains_map()
    if image is None:
        return False

    target_size = (width, height)
    if _MOUNTAINS_MAP_SCALED_SIZE != target_size:
        _MOUNTAINS_MAP_SCALED = pygame.transform.smoothscale(image, target_size)
        _MOUNTAINS_MAP_SCALED_SIZE = target_size
    surface.blit(_MOUNTAINS_MAP_SCALED, (0, top))
    return True


def _draw_village_roads(surface: pygame.Surface, width: int, top: int, height: int) -> None:
    center_x = width // 2
    center_y = top + height // 2
    junction = (center_x, center_y)
    paths = (
        [(center_x, top), (center_x, top+55), (center_x+50, top+100),
         (center_x+95, top+185), (center_x+110, top+235), (center_x+70, top+275), junction],
        [(0, center_y), (110, center_y), (240, center_y-18), (335, center_y-18),
         (405, center_y-5), junction],
        [(width, center_y), (width-110, center_y), (width-235, center_y+14),
         (center_x+160, center_y+14), junction],
        [(center_x, top+height), (center_x, top+height-85), (center_x-38, top+height-145),
         (center_x-42, top+height-195), junction],
    )
    for path in paths:
        pygame.draw.lines(surface, (81, 66, 48), False, path, 70)
        pygame.draw.lines(surface, (143, 113, 76), False, path, 62)
        pygame.draw.lines(surface, (157, 128, 88), False, path, 52)


def _building(surface: pygame.Surface, pos: tuple[float, float], width: int, height: int, wall: tuple[int, int, int], castle: bool = False) -> None:
    x, y = int(pos[0]), int(pos[1])
    pygame.draw.rect(surface, (35, 38, 34), (x+5, y+height-7, width+3, 15), border_radius=4)
    pygame.draw.rect(surface, wall, (x, y, width, height), border_radius=4)
    pygame.draw.polygon(surface, (93, 65, 51), [(x-9,y+8),(x+width//2,y-38),(x+width+9,y+8)])
    pygame.draw.rect(surface, (95, 68, 49), (x+width//2-12, y+height-35, 24, 35), border_radius=9)
    for window_x in (x+18, x+width-34):
        pygame.draw.rect(surface, (215, 191, 130), (window_x, y+24, 16, 23), border_radius=3)
    if castle:
        for tower_x in (x-18, x+width-15):
            pygame.draw.rect(surface, (164, 157, 137), (tower_x, y-35, 38, height+36))
            pygame.draw.polygon(surface, (83, 83, 77), [(tower_x-8,y-35),(tower_x+19,y-62),(tower_x+46,y-35)])
        pygame.draw.rect(surface, (112, 75, 59), (x+width//2-28, y+height-75, 56, 75), border_radius=26)


def _tree(surface: pygame.Surface, pos: tuple[float, float], scale: float = 1.0) -> None:
    x, y = int(pos[0]), int(pos[1])
    pygame.draw.ellipse(surface, (33, 48, 37), (x-32*scale, y+30*scale, 66*scale, 17*scale))
    pygame.draw.rect(surface, (105, 74, 47), (x-7*scale, y, 14*scale, 48*scale), border_radius=4)
    pygame.draw.circle(surface, (40, 77, 52), (x, y), int(30*scale))
    pygame.draw.circle(surface, (57, 105, 64), (int(x-17*scale), int(y-10*scale)), int(20*scale))
    pygame.draw.circle(surface, (78, 126, 69), (int(x+16*scale), int(y-13*scale)), int(17*scale))


def _load_warrior_animation_frames(folder_name: str, direction: str) -> list[pygame.Surface]:
    key = (folder_name.lower(), direction.lower())
    if key in _WARRIOR_ANIMATION_CACHE:
        return _WARRIOR_ANIMATION_CACHE[key]

    base_dir = Path(__file__).resolve().parent / "heroes" / "warrior" / folder_name
    frame_size = (58, 58) if folder_name.lower() == "walking" else (64, 64)
    frames: list[tuple[int, bool, pygame.Surface]] = []
    if base_dir.is_dir():
        for path in sorted(base_dir.iterdir(), key=lambda item: item.name.lower()):
            if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp"}:
                continue
            stem = path.stem.lower().replace("_", " ").replace("-", " ")
            if direction == "left":
                if "left" not in stem:
                    continue
            elif direction == "right":
                if "right" not in stem and "righ" not in stem:
                    continue
            elif direction == "up":
                if "up" not in stem:
                    continue
            elif direction == "down":
                if "down" not in stem:
                    continue
            try:
                image = pygame.image.load(str(path))
                try:
                    image = image.convert_alpha()
                except (pygame.error, ValueError):
                    converted = pygame.Surface(image.get_size(), pygame.SRCALPHA)
                    converted.blit(image, (0, 0))
                    image = converted
                image = _strip_background(image, tolerance=18)
                frame_number = int(match.group()) if (match := re.search(r"\d+", stem)) else 0
                is_idle = "idle" in stem
                frames.append((
                    1 if is_idle else frame_number,
                    is_idle,
                    pygame.transform.smoothscale(image, frame_size),
                ))
            except (OSError, pygame.error, ValueError):
                continue

    frames.sort(key=lambda item: (item[1], item[0]))
    loaded_frames = [frame for _, _, frame in frames]
    _WARRIOR_ANIMATION_CACHE[key] = loaded_frames
    return loaded_frames


def _load_hero_animation_frames(
    hero_class: str,
    direction: str,
) -> tuple[list[pygame.Surface], pygame.Surface | None]:
    key = (hero_class.lower(), direction.lower())
    if key in _HERO_ANIMATION_CACHE:
        return _HERO_ANIMATION_CACHE[key]

    if key[0] == "warrior":
        frames = _load_warrior_animation_frames("walking", key[1])
        result = (frames[:-1], frames[-1]) if frames else ([], None)
        _HERO_ANIMATION_CACHE[key] = result
        return result

    class_directory = {"mage": "Mage", "marksman": "Marksman"}.get(key[0])
    if class_directory is None:
        return [], None

    base_dir = Path(__file__).resolve().parent / "heroes" / class_directory
    walking_frames: list[tuple[int, pygame.Surface]] = []
    idle_frame: pygame.Surface | None = None
    if base_dir.is_dir():
        for path in base_dir.iterdir():
            if path.suffix.lower() != ".png":
                continue
            stem = path.stem.lower().replace("_", " ").replace("-", " ")
            if "walk" not in stem or direction.lower() not in stem:
                continue
            try:
                image = pygame.image.load(str(path))
                try:
                    image = image.convert_alpha()
                except pygame.error:
                    image = image.copy()
                image = _strip_hero_sprite_background(image, key[0])
                if "idle" in stem:
                    idle_frame = image
                    continue
                frame_number = int(match.group()) if (match := re.search(r"\d+", stem)) else 0
                walking_frames.append((frame_number, image))
            except (OSError, pygame.error, ValueError):
                continue

    def fit_sprite(image: pygame.Surface) -> pygame.Surface:
        width, height = image.get_size()
        scale = HERO_RENDERED_SPRITE_SIZE / max(width, height)
        target_size = (max(1, round(width * scale)), max(1, round(height * scale)))
        return pygame.transform.smoothscale(image, target_size)

    result = (
        [fit_sprite(image) for _, image in sorted(walking_frames, key=lambda item: item[0])],
        fit_sprite(idle_frame) if idle_frame else None,
    )
    _HERO_ANIMATION_CACHE[key] = result
    return result


def _load_marksman_attack_frames() -> list[pygame.Surface]:
    global _MARKSMAN_ATTACK_FRAMES
    if _MARKSMAN_ATTACK_FRAMES is not None:
        return _MARKSMAN_ATTACK_FRAMES

    base_dir = Path(__file__).resolve().parent / "heroes" / "Marksman" / "Marksman Attack"
    frames: list[pygame.Surface] = []
    for path in sorted(base_dir.glob("basic attack *.png")):
        image = pygame.image.load(str(path))
        image = _strip_hero_sprite_background(image, "marksman")
        width, height = image.get_size()
        scale = HERO_RENDERED_SPRITE_SIZE / max(width, height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        frames.append(pygame.transform.smoothscale(image, size))
    _MARKSMAN_ATTACK_FRAMES = frames
    return frames


def _load_mage_basic_attack_frames() -> list[pygame.Surface]:
    global _MAGE_BASIC_ATTACK_FRAMES
    if _MAGE_BASIC_ATTACK_FRAMES is not None:
        return _MAGE_BASIC_ATTACK_FRAMES

    base_dir = Path(__file__).resolve().parent / "heroes" / "Mage" / "Mage Attack"
    frames: list[pygame.Surface] = []
    for path in sorted(base_dir.glob("basic attack *.png")):
        image = pygame.image.load(str(path))
        image = _strip_hero_sprite_background(image, "mage")
        width, height = image.get_size()
        scale = HERO_RENDERED_SPRITE_SIZE / max(width, height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        frames.append(pygame.transform.smoothscale(image, size))
    _MAGE_BASIC_ATTACK_FRAMES = frames
    return frames


def _load_mage_lightning_attack_frames() -> list[pygame.Surface]:
    global _MAGE_LIGHTNING_ATTACK_FRAMES
    if _MAGE_LIGHTNING_ATTACK_FRAMES is not None:
        return _MAGE_LIGHTNING_ATTACK_FRAMES

    base_dir = Path(__file__).resolve().parent / "heroes" / "Mage" / "Mage Attack"
    frames: list[pygame.Surface] = []
    for path in sorted(base_dir.glob("Lightning attack *.png")):
        image = pygame.image.load(str(path))
        image = _strip_hero_sprite_background(image, "mage")
        width, height = image.get_size()
        scale = HERO_RENDERED_SPRITE_SIZE / max(width, height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        frames.append(pygame.transform.smoothscale(image, size))
    _MAGE_LIGHTNING_ATTACK_FRAMES = frames
    return frames


def _load_capital_shop_icon(item_id: str) -> pygame.Surface | None:
    if item_id not in CAPITAL_SHOP_ICON_ITEMS:
        return None
    if item_id not in _CAPITAL_SHOP_ICON_CACHE:
        path = Path(__file__).resolve().parent / "items" / "shop_icons" / f"{item_id}.png"
        image = pygame.image.load(str(path))
        _CAPITAL_SHOP_ICON_CACHE[item_id] = pygame.transform.smoothscale(image, _CAPITAL_SHOP_ICON_SIZE)
    return _CAPITAL_SHOP_ICON_CACHE[item_id]


def _load_npc_sprite(label: str, zone_key: str) -> pygame.Surface | None:
    sprite_name = NPC_SPRITE_MAP.get((zone_key, label))
    if sprite_name is None:
        return None
    if sprite_name not in _NPC_SPRITE_CACHE:
        path = Path(__file__).resolve().parent / "NPC" / "sprites" / f"{sprite_name}.png"
        image = pygame.image.load(str(path))
        bounds = image.get_bounding_rect()
        if not bounds.width or not bounds.height:
            raise ValueError(f"NPC sprite has no visible pixels: {path}")
        image = image.subsurface(bounds).copy()
        width, height = image.get_size()
        sprite_size = NPC_SPRITE_SIZE_OVERRIDES.get(sprite_name, NPC_SPRITE_SIZE)
        scale = min((sprite_size[0] - 2) / width, (sprite_size[1] - 2) / height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        image = pygame.transform.smoothscale(image, size)
        sprite = pygame.Surface(sprite_size, pygame.SRCALPHA)
        sprite.blit(image, image.get_rect(center=(sprite_size[0] // 2, sprite_size[1] // 2)))
        _NPC_SPRITE_CACHE[sprite_name] = sprite
    return _NPC_SPRITE_CACHE[sprite_name]


def _load_marksman_arrow() -> pygame.Surface:
    global _MARKSMAN_ARROW
    if _MARKSMAN_ARROW is None:
        path = (
            Path(__file__).resolve().parent
            / "heroes" / "Marksman" / "Marksman Attack" / "arrow"
            / "Untitled Design (51).png"
        )
        source = pygame.image.load(str(path))
        transparent = _strip_background(source, tolerance=12)
        bounds = transparent.get_bounding_rect()
        arrow = transparent.subsurface(bounds).copy()
        _MARKSMAN_ARROW = pygame.transform.scale(arrow, (26, 7))
    return _MARKSMAN_ARROW


def _load_skill_projectile(
    path: Path,
    cache: dict[str, pygame.Surface],
    skill_key: str,
    size: int,
) -> pygame.Surface:
    if skill_key not in cache:
        image = pygame.image.load(str(path))
        try:
            image = image.convert_alpha()
        except pygame.error:
            image = image.copy()
        bounds = image.get_bounding_rect()
        if not bounds.width or not bounds.height:
            raise ValueError(f"Skill projectile has no visible pixels: {path}")
        image = image.subsurface(bounds).copy()
        width, height = image.get_size()
        scale = size / max(width, height)
        scaled_size = (max(1, round(width * scale)), max(1, round(height * scale)))
        cache[skill_key] = pygame.transform.smoothscale(image, scaled_size)
    return cache[skill_key]


def _load_mage_skill_projectile(skill_key: str) -> pygame.Surface:
    if skill_key not in ("j", "k", "l"):
        raise ValueError(f"Unknown Mage skill key: {skill_key}")
    path = (
        Path(__file__).resolve().parent
        / "heroes" / "Mage" / "Mage Attack" / "skill_projectiles" / f"{skill_key}.png"
    )
    return _load_skill_projectile(path, _MAGE_SKILL_PROJECTILES, skill_key, 42)


def _load_marksman_skill_projectile(skill_key: str) -> pygame.Surface:
    if skill_key not in ("j", "k", "l"):
        raise ValueError(f"Unknown Marksman skill key: {skill_key}")
    path = (
        Path(__file__).resolve().parent
        / "heroes" / "Marksman" / "Marksman Attack" / "arrow" / "skill_projectiles" / f"{skill_key}.png"
    )
    return _load_skill_projectile(path, _MARKSMAN_SKILL_PROJECTILES, skill_key, 48)


def _load_ball_lightning_sprite() -> pygame.Surface:
    global _BALL_LIGHTNING
    if _BALL_LIGHTNING is None:
        _BALL_LIGHTNING = _load_mage_skill_projectile("j")
    return _BALL_LIGHTNING


def _load_mob_sprite_frames(mob_name: str, action: str, direction: str = "right") -> list[pygame.Surface]:
    normalized_name = {"goblin": "Goblin", "orc": "Orc"}.get(mob_name.casefold())
    if normalized_name is None:
        return []
    cache_key = (normalized_name, action, direction)
    if cache_key in _MOB_SPRITE_ANIMATION:
        return _MOB_SPRITE_ANIMATION[cache_key]

    folder = Path(__file__).resolve().parent / "mobs" / normalized_name
    if action == "idle":
        paths = [folder / ("idle when battle.png" if normalized_name == "Goblin" else "idle.png")]
    elif action == "attack":
        pattern = "orc attack *.png" if normalized_name == "Goblin" else "goblin attack *.png"
        paths = list(folder.glob(pattern))
    elif action == "walk":
        walk_direction = "forward" if normalized_name == "Orc" and direction == "up" else direction
        paths = list(folder.glob(f"walk {walk_direction}*.png"))
    else:
        paths = []

    def frame_number(path: Path) -> int:
        match = re.search(r"\d+", path.stem)
        return int(match.group()) if match else 0

    frames: list[pygame.Surface] = []
    for path in sorted(paths, key=frame_number):
        image = pygame.image.load(str(path))
        try:
            image = image.convert_alpha()
        except pygame.error:
            image = image.copy()
        if normalized_name == "Orc" and action == "attack":
            image = _strip_edge_connected_background(image)
        bounds = image.get_bounding_rect()
        if not bounds.width or not bounds.height:
            continue
        image = image.subsurface(bounds).copy()
        width, height = image.get_size()
        scale = min(MOB_SPRITE_SIZE[0] / width, MOB_SPRITE_SIZE[1] / height)
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        frames.append(pygame.transform.smoothscale(image, size))
    _MOB_SPRITE_ANIMATION[cache_key] = frames
    return frames


def _mob_sprite_frame(mob, tick: float) -> pygame.Surface | None:
    if mob.attack_timer > 0:
        action = "attack"
    elif getattr(mob, "walking", False):
        action = "walk"
    else:
        action = "idle"
    direction = getattr(mob, "direction", "right")
    frames = _load_mob_sprite_frames(mob.name, action, direction)
    if not frames and action != "idle":
        action = "idle"
        frames = _load_mob_sprite_frames(mob.name, action, direction)
    if not frames:
        return None

    if action == "attack":
        progress = (MOB_ATTACK_DURATION - mob.attack_timer) / MOB_ATTACK_DURATION
        frame_index = min(len(frames) - 1, max(0, int(progress * len(frames))))
    else:
        frame_index = int((tick * 10 + mob.phase) % len(frames))
    frame = frames[frame_index]
    attack_facing = "left" if mob.name == "Goblin" else "right"
    if action == "attack" and direction in ("left", "right") and direction != attack_facing:
        frame = pygame.transform.flip(frame, True, False)
    return frame


def draw_arrow_projectiles(surface: pygame.Surface, projectiles: list[dict]) -> None:
    if not projectiles:
        return
    for projectile in projectiles:
        mob = projectile["mob"]
        fraction = min(1.0, projectile["elapsed"] / projectile["duration"])
        start_x, start_y = projectile["start"]
        dx, dy = mob.x - start_x, mob.y - start_y
        x = start_x + dx * fraction
        y = start_y + dy * fraction
        kind = projectile.get("kind", "arrow")
        if kind.startswith("mage_"):
            sprite = _load_mage_skill_projectile(kind[-1])
            surface.blit(sprite, sprite.get_rect(center=(round(x), round(y))))
        elif kind == "lightning":
            sprite = _load_ball_lightning_sprite()
            surface.blit(sprite, sprite.get_rect(center=(round(x), round(y))))
        elif kind.startswith("marksman_"):
            sprite = _load_marksman_skill_projectile(kind[-1])
            rotated = pygame.transform.rotate(sprite, -math.degrees(math.atan2(dy, dx)))
            surface.blit(rotated, rotated.get_rect(center=(round(x), round(y))))
        else:
            arrow = _load_marksman_arrow()
            rotated = pygame.transform.rotate(arrow, -math.degrees(math.atan2(dy, dx)))
            surface.blit(rotated, rotated.get_rect(center=(round(x), round(y))))


def draw_hero(surface: pygame.Surface, hero, x: float, y: float, tick: float, walking: bool, facing: int, attacking: bool = False, direction: str | None = None, basic_attacking: bool = False, skill_attacking: bool = False) -> None:
    direction_name = direction or ("right" if facing > 0 else "left")
    if hero.hero_class == "Warrior":
        if attacking:
            frames = _load_warrior_animation_frames("Swinging", direction_name)
            if frames:
                frame_index = int((tick * 12) % len(frames))
                frame = frames[frame_index]
                scaled = _smoothscale_cached(frame, (max(1, int(frame.get_width() * 0.9)), max(1, int(frame.get_height() * 0.9))))
                surface.blit(scaled, scaled.get_rect(center=(int(x), int(y))))
                return

    if hero.hero_class == "Mage" and attacking and skill_attacking:
        frames = _load_mage_lightning_attack_frames()
        if frames:
            frame = frames[int(tick * 12) % len(frames)]
            if direction_name == "left":
                frame = pygame.transform.flip(frame, True, False)
            surface.blit(frame, frame.get_rect(center=(int(x), int(y))))
            return

    if hero.hero_class == "Mage" and attacking and basic_attacking:
        frames = _load_mage_basic_attack_frames()
        if frames:
            frame = frames[int(tick * 12) % len(frames)]
            surface.blit(frame, frame.get_rect(center=(int(x), int(y))))
            return

    if hero.hero_class == "Marksman" and attacking:
        frames = _load_marksman_attack_frames()
        if frames:
            frame = frames[int(tick * 12) % len(frames)]
            if direction_name == "left":
                frame = pygame.transform.flip(frame, True, False)
            surface.blit(frame, frame.get_rect(center=(int(x), int(y))))
            return

    frames, idle_frame = _load_hero_animation_frames(hero.hero_class, direction_name)
    if walking and frames:
        frame = frames[int((tick * 10) % len(frames))]
        if hero.hero_class == "Warrior":
            frame = _smoothscale_cached(
                frame,
                (max(1, int(frame.get_width() * 0.9)), max(1, int(frame.get_height() * 0.9))),
            )
        surface.blit(frame, frame.get_rect(center=(int(x), int(y - 8))))
        return
    if idle_frame is not None:
        if hero.hero_class == "Warrior":
            idle_frame = _smoothscale_cached(
                idle_frame,
                (max(1, int(idle_frame.get_width() * 0.9)), max(1, int(idle_frame.get_height() * 0.9))),
            )
        surface.blit(idle_frame, idle_frame.get_rect(center=(int(x), int(y))))
        return

    bob = math.sin(tick * 12) * (3 if walking else 1)
    scale = 0.9
    x, y = int(x), int(y+bob)
    leg = int(math.sin(tick * 14) * 5) if walking else 0
    suit = {"Warrior": (91, 119, 105), "Mage": (92, 83, 143), "Marksman": (138, 116, 72)}[hero.hero_class]
    pygame.draw.ellipse(surface, (30, 37, 33), (x-int(24*scale), y+20, int(48*scale), 14))
    pygame.draw.line(surface, (42, 44, 47), (x-int(7*scale), y+4), (x-int(10*scale)+leg, y+22), max(4, int(6*scale)))
    pygame.draw.line(surface, (42, 44, 47), (x+int(7*scale), y+4), (x+int(10*scale)-leg, y+22), max(4, int(6*scale)))
    pygame.draw.polygon(surface, suit, [(x-int(14*scale),y-int(12*scale)),(x+int(14*scale),y-int(12*scale)),(x+int(19*scale),y+int(9*scale)),(x,y+int(18*scale)),(x-int(19*scale),y+int(9*scale))])
    pygame.draw.circle(surface, (223, 187, 144), (x, y-int(22*scale)), max(9, int(11*scale)))
    pygame.draw.arc(surface, (54, 40, 34), (x-int(11*scale),y-int(34*scale),int(22*scale),int(18*scale)), math.pi, math.tau, max(3, int(5*scale)))
    pygame.draw.line(surface, (214, 190, 145), (x+facing*int(14*scale),y-int(8*scale)), (x+facing*int(21*scale),y+int(5*scale)), max(3, int(4*scale)))
    if hero.hero_class == "Warrior":
        pygame.draw.line(surface, (195, 204, 198), (x+facing*int(18*scale),y+2), (x+facing*int(34*scale),y-int(18*scale)), max(3, int(4*scale)))
        pygame.draw.line(surface, (100, 70, 46), (x+facing*int(17*scale),y+3), (x+facing*int(23*scale),y-int(4*scale)), max(3, int(4*scale)))
    elif hero.hero_class == "Mage":
        pygame.draw.line(surface, (105, 73, 47), (x+facing*int(18*scale),y+9), (x+facing*int(18*scale),y-int(39*scale)), max(3, int(4*scale)))
        pygame.draw.circle(surface, (207, 181, 104), (x+facing*int(18*scale),y-int(42*scale)), max(4, int(5*scale)))
        pygame.draw.polygon(surface, (68, 58, 100), [(x-int(12*scale),y-int(28*scale)),(x,y-int(50*scale)),(x+int(12*scale),y-int(28*scale))])
    else:
        pygame.draw.arc(surface, (107, 67, 43), (x+facing*int(8*scale)-int(13*scale),y-int(19*scale),int(26*scale),int(35*scale)), 0, math.pi*2, max(2, int(3*scale)))
    if hero.hp < hero.max_hp:
        pygame.draw.rect(surface, (39, 40, 39), (x-int(22*scale),y-int(46*scale),int(44*scale),5), border_radius=3)
        pygame.draw.rect(surface, (198, 75, 67), (x-int(22*scale),y-int(46*scale),int((44*scale)*hero.hp/hero.max_hp),5), border_radius=3)


def draw_mob(surface: pygame.Surface, mob, tick: float) -> None:
    bob_speed = 2 if mob.name == "Dragon" else 5
    bob_height = 2 if mob.name == "Dragon" else 3
    x, y = int(mob.x), int(mob.y + math.sin(tick*bob_speed + mob.phase)*bob_height)
    radius = 31 if mob.boss else 17
    if mob.name == "Dragon":
        attacking = mob.attack_timer > 0
        direction = mob.attack_direction if attacking else mob.direction
        dragon_image = _dragon_frame(
            direction,
            tick,
            mob.phase,
            attacking=attacking,
            attack_timer=mob.attack_timer,
        )
        dragon_width = HERO_RENDERED_SPRITE_SIZE * DRAGON_SIZE_MULTIPLIER
        dragon_height = max(1, round(dragon_image.get_height() * dragon_width / dragon_image.get_width()))
        dragon_image = _smoothscale_cached(dragon_image, (dragon_width, dragon_height))
        pygame.draw.ellipse(surface, (33, 36, 32), (x-dragon_width//2, y+radius-4, dragon_width, 18))
        surface.blit(dragon_image, dragon_image.get_rect(midbottom=(x, y + radius)))
    elif mob.name == "Monster Bat":
        pygame.draw.ellipse(surface, (33, 36, 32), (x-radius, y+radius-4, radius*2, 12))
        direction = getattr(mob, "direction", "right")
        bat_image = _monster_bat_frame(direction, tick, mob.phase)
        if bat_image is not None:
            bob = int(math.sin(tick * 9 + mob.phase) * 3)
            surface.blit(bat_image, bat_image.get_rect(center=(x, y - 8 + bob)))
        else:
            pygame.draw.polygon(surface, mob.color, [(x-8,y),(x-34,y-21),(x-29,y+13),(x-4,y+8),(x+4,y+8),(x+29,y+13),(x+34,y-21),(x+8,y)])
            pygame.draw.ellipse(surface, mob.color, (x-11,y-13,22,28))
            pygame.draw.circle(surface, (234, 205, 133), (x-4,y-3), 2)
            pygame.draw.circle(surface, (234, 205, 133), (x+4,y-3), 2)
    elif mob.name == "Slime" or mob.name.endswith("Slime"):
        pygame.draw.ellipse(surface, (33, 36, 32), (x-radius, y+radius-4, radius*2, 12))
        slime_image = _slime_frame(tick, mob.phase, mob.name)
        if slime_image is not None:
            bob = int(math.sin(tick * 7 + mob.phase) * 2)
            surface.blit(slime_image, slime_image.get_rect(center=(x, y - 4 + bob)))
        else:
            pygame.draw.ellipse(surface, (33, 36, 32), (x-radius, y+radius-4, radius*2, 12))
            pygame.draw.ellipse(surface, mob.color, (x-radius,y-radius,radius*2,radius*2))
            pygame.draw.circle(surface, (240, 224, 181), (x-5,y-3), 3)
            pygame.draw.circle(surface, (240, 224, 181), (x+6,y-3), 3)
    elif mob.name in ("Goblin", "Orc"):
        sprite = _mob_sprite_frame(mob, tick)
        if sprite is None:
            pygame.draw.ellipse(surface, mob.color, (x-radius,y-radius,radius*2,radius*2))
            pygame.draw.circle(surface, (240, 224, 181), (x-5,y-3), 3)
            pygame.draw.circle(surface, (240, 224, 181), (x+6,y-3), 3)
            if mob.name == "Orc":
                pygame.draw.polygon(surface, (227, 220, 178), [(x-10,y+8),(x-6,y+18),(x-2,y+7)])
                pygame.draw.polygon(surface, (227, 220, 178), [(x+4,y+7),(x+8,y+18),(x+12,y+7)])
        else:
            pygame.draw.ellipse(surface, (33, 36, 32), (x-22, y+radius-4, 44, 12))
            surface.blit(sprite, sprite.get_rect(midbottom=(x, y + radius)))
    else:
        pygame.draw.ellipse(surface, mob.color, (x-radius,y-radius,radius*2,radius*2))
        pygame.draw.circle(surface, (240, 224, 181), (x-5,y-3), 3)
        pygame.draw.circle(surface, (240, 224, 181), (x+6,y-3), 3)
    bar_w = 100 if mob.boss else 48
    bar_x = x-bar_w//2
    bar_y = y + radius - dragon_height - 10 if mob.name == "Dragon" else y-radius-15
    pygame.draw.rect(surface, (39, 36, 35), (bar_x,bar_y,bar_w,5), border_radius=3)
    pygame.draw.rect(surface, (193, 72, 62), (bar_x,bar_y,int(bar_w*mob.hp/mob.max_hp),5), border_radius=3)


def draw_npc(surface: pygame.Surface, x: int, y: int, tick: float, color=(175, 137, 92)) -> None:
    bob = int(math.sin(tick*3+x)*2)
    pygame.draw.ellipse(surface, (37, 39, 34), (x-15,y+13,30,10))
    pygame.draw.rect(surface, color, (x-10,y-8+bob,20,25), border_radius=7)
    pygame.draw.circle(surface, (224, 184, 139), (x,y-16+bob), 9)
    pygame.draw.arc(surface, (72, 50, 39), (x-9,y-26+bob,18,15), math.pi, math.tau, 4)


def draw_named_npc(surface: pygame.Surface, x: int, y: int, tick: float, label: str, zone_key: str, color=(175, 137, 92)) -> None:
    sprite = _load_npc_sprite(label, zone_key)
    if sprite is None:
        draw_npc(surface, x, y, tick, color)
        return
    bob = int(math.sin(tick * 3 + x) * 2)
    pygame.draw.ellipse(surface, (37, 39, 34), (x - 15, y + 13, 30, 10))
    surface.blit(sprite, sprite.get_rect(midbottom=(x, y + 8 + bob)))
