"""Great Oak RPG: a small, animated, top-down 2D medieval adventure."""

from __future__ import annotations

import json
import math
import os
import random
import sys
import time
from pathlib import Path

import pygame

from auth import AuthDatabase, AuthError, DeliveryError, LoginError, User
from hero import Hero
from mobs import BESTIARY, Mob, SLIME_NAMES
from quests import BISHOP_ITEM_REWARDS, BISHOP_WEAPON_REWARDS, Quest, REGIONAL_TARGETS, generate_quest, roll_bishop_rewards
from rendering import _load_capital_shop_icon, _monster_bat_frame, draw_arrow_projectiles, draw_hero, draw_landscape, draw_mob, draw_named_npc, draw_npc
from shops import CAPITAL_STOCK, CRAFTING_RECIPES, ITEMS, VILLAGE_STOCK, ShopError, owns_weapon, purchase
from world import ZONES, Exit, travel_requirement


WIDTH, HEIGHT = 1280, 800
VIEW_W, TOP, VIEW_H = 930, 92, 594
BOTTOM = TOP + VIEW_H
FPS = 60
_AUTH_BACKGROUND: pygame.Surface | None = None
VILLAGE_NPC_ANCHORS = {
    "Guild Master": (0.87, 0.94),
    "Guild Assistant": (0.77, 0.94),
    "Village Shopkeeper": (0.88, 0.37),
    "Villager": (0.50, 0.61),
    "Farmer": (0.14, 0.75),
}
INK = (26, 34, 34)
PANEL = (32, 42, 42)
PANEL_LIGHT = (42, 54, 52)
GOLD = (224, 190, 125)
PAPER = (234, 224, 198)
MUTED = (155, 166, 153)
GREEN = (121, 177, 127)
RED = (211, 107, 91)
CROP_GROWTH_SECONDS = 120
DRAGON_RESPAWN_SECONDS = 300
MOB_RESPAWN_INTERVAL = 5.5
MUSIC_VOLUME_STEP = 0.1
SHOP_PAGE_SIZE = 6
WARRIOR_ATTACK_RANGE = 82
MAGE_LIGHTNING_RANGE = 320
MARKSMAN_ATTACK_RANGE = 280
SHOP_ROW_TOP = 224
SHOP_ROW_STEP = 58
SHOP_ROW_HEIGHT = 50
INVENTORY_PAGE_SIZE = 18
TRAVELER_MERCHANT_PAGE_SIZE = 5
INVENTORY_FILTERS = (
    ("items", "ITEMS"),
    ("weapons", "WEAPONS"),
    ("potions", "POTIONS"),
    ("ability", "ABILITY ITEMS"),
    ("goods", "GOODS"),
    ("crops", "CROPS"),
)
HERO_CLASSES = ("Warrior", "Mage", "Marksman")
HERO_SKILLS = {
    "Warrior": {
        "j": {"name": "Power Slash", "multiplier": 2.0, "resource": "stamina", "cost": 18, "cooldown": 0.55},
        "k": {"name": "Shieldbreaker", "multiplier": 2.7, "resource": "stamina", "cost": 28, "cooldown": 0.75},
        "l": {"name": "Executioner", "multiplier": 3.6, "resource": "stamina", "cost": 42, "cooldown": 1.0},
    },
    "Mage": {
        "j": {"name": "Ball Lightning", "multiplier": 2.0, "resource": "mp", "cost": 20, "cooldown": 0.55},
        "k": {"name": "Water Ball", "multiplier": 2.7, "resource": "mp", "cost": 34, "cooldown": 0.75},
        "l": {"name": "Fire Ball", "multiplier": 3.6, "resource": "mp", "cost": 50, "cooldown": 1.0},
    },
    "Marksman": {
        "j": {"name": "Piercing Shot", "multiplier": 2.0, "resource": "stamina", "cost": 16, "cooldown": 0.55},
        "k": {"name": "Volley", "multiplier": 2.7, "resource": "stamina", "cost": 26, "cooldown": 0.75},
        "l": {"name": "Deadeye", "multiplier": 3.6, "resource": "stamina", "cost": 38, "cooldown": 1.0},
    },
}
STARTER_CLASS_WEAPONS = {"Mage": "wooden_staff", "Marksman": "wooden_bow"}
BACKGROUND_MUSIC_ZONES = {
    "soundtrack": frozenset({"village", "capital", "church", "county", "farm", "port"}),
    "mob_sound": frozenset({"caves", "mountains", "plains", "forest"}),
    "dragonplace": frozenset({"nether"}),
}


def _background_music_key(zone_key: str) -> str | None:
    return next(
        (music_key for music_key, zones in BACKGROUND_MUSIC_ZONES.items() if zone_key in zones),
        None,
    )


def _load_background_music_tracks() -> dict[str, Path]:
    music_dir = Path(__file__).resolve().parent / "sound track"
    audio_suffixes = {".crdownload", ".mp3", ".ogg", ".wav"}
    tracks = sorted(
        (
            path for path in music_dir.iterdir()
            if path.is_file() and path.suffix.lower() in audio_suffixes
        ),
        key=lambda path: path.stat().st_mtime,
    )
    if len(tracks) != len(BACKGROUND_MUSIC_ZONES):
        raise FileNotFoundError(
            f"Expected exactly {len(BACKGROUND_MUSIC_ZONES)} music files in {music_dir}, "
            f"found {len(tracks)}."
        )
    return dict(zip(BACKGROUND_MUSIC_ZONES, tracks))


def _has_advanced_class_weapon(hero: Hero) -> bool:
    starter_weapon = STARTER_CLASS_WEAPONS.get(hero.hero_class)
    if not starter_weapon:
        return True
    equipped = ITEMS.get(hero.equipment.get("weapon", ""), {})
    starter_attack = int(ITEMS[starter_weapon]["attack"])
    return (
        equipped.get("kind") == "weapon"
        and equipped.get("class") == hero.hero_class
        and int(equipped.get("attack", 0)) > starter_attack
    )


def _load_auth_background() -> pygame.Surface:
    global _AUTH_BACKGROUND
    if _AUTH_BACKGROUND is None:
        path = Path(__file__).resolve().parent / "Log in" / "login image.jfif"
        image = pygame.image.load(str(path))
        scale = max(WIDTH / image.get_width(), HEIGHT / image.get_height())
        size = (
            max(WIDTH, math.ceil(image.get_width() * scale)),
            max(HEIGHT, math.ceil(image.get_height() * scale)),
        )
        scaled = pygame.transform.smoothscale(image, size)
        left = (scaled.get_width() - WIDTH) // 2
        top = (scaled.get_height() - HEIGHT) // 2
        background = scaled.subsurface((left, top, WIDTH, HEIGHT)).copy()
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 72))
        background.blit(shade, (0, 0))
        _AUTH_BACKGROUND = background
    return _AUTH_BACKGROUND


FARM_SEEDS = {
    "seed": {"label": "BASIC", "crop": "crop", "yield": 2},
    "wheat_seed": {"label": "WHEAT", "crop": "wheat", "yield": 3},
    "cabbage_seed": {"label": "CABBAGE", "crop": "cabbage", "yield": 3},
    "corn_seed": {"label": "CORN", "crop": "corn", "yield": 3},
    "carrot_seed": {"label": "CARROT", "crop": "carrot", "yield": 3},
    "barley_seed": {"label": "BARLEY", "crop": "barley", "yield": 3},
    "rye_seed": {"label": "RYE", "crop": "rye", "yield": 3},
}
TRAVELER_MERCHANT_BUY_PRICES = {
    "milk": 18,
    "egg": 15,
    "wool": 16,
    "fish": 20,
    "seaweed": 12,
    "crop": 8,
    "wheat": 14,
    "cabbage": 15,
    "corn": 16,
    "carrot": 16,
    "barley": 14,
    "rye": 15,
    "herb": 8,
    "ore": 16,
    "glow_mushroom": 20,
    "wild_berry": 8,
    "green_slime_string": 5,
    "blue_slime_string": 5,
    "red_slime_string": 5,
}
CROP_ITEM_IDS = frozenset({"crop", "wheat", "cabbage", "corn", "carrot", "barley", "rye"})
TRADE_GOOD_IDS = frozenset({
    "milk", "egg", "wool", "fish", "seaweed", "mushroom",
    "green_slime_ball", "blue_slime_ball", "red_slime_ball",
    "green_slime_string", "blue_slime_string", "red_slime_string",
    "green_slime_core", "blue_slime_core", "red_slime_core",
})
FARM_CROP_IMAGE_SIZE = (48, 48)
_FARM_CROP_IMAGES: dict[tuple[str, bool], pygame.Surface | None] = {}
FARM_PLOT_ANCHORS = ((256, 427), (343, 427), (430, 427), (523, 427))
FARM_CROP_BASE_OFFSET = 40
FARM_LIVESTOCK_ANCHOR = (670, 430)
FARM_SEED_BUTTON = pygame.Rect(476, BOTTOM + 10, 104, 40)
FARM_SEED_BUTTON_GAP = 6
PORT_WALKWAYS = (
    pygame.Rect(0, TOP + 182, VIEW_W, 55),
    pygame.Rect(374, TOP + 235, 123, VIEW_H - 235),
    pygame.Rect(470, TOP + 374, 345, 79),
)
MAP_BARRIERS = {
    "village": (
        pygame.Rect(145, TOP + 105, 90, 145),
        pygame.Rect(300, TOP + 108, 115, 155),
        pygame.Rect(496, TOP + 126, 110, 145),
        pygame.Rect(626, TOP + 45, 195, 245),
        pygame.Rect(650, TOP + 266, 270, 250),
        pygame.Rect(0, TOP + 520, 130, 74),
    ),
    "farm": (
        pygame.Rect(100, TOP + 30, 132, 190),
        pygame.Rect(648, TOP + 50, 155, 210),
    ),
    "capital": (
        pygame.Rect(0, TOP, VIEW_W, 22),
        pygame.Rect(0, TOP, 22, 300),
        pygame.Rect(VIEW_W - 22, TOP, 22, 300),
        pygame.Rect(255, TOP + 10, 420, 290),
        pygame.Rect(94, TOP + 165, 155, 135),
        pygame.Rect(0, TOP + 265, 168, 285),
        pygame.Rect(88, TOP + 12, 150, 150),
        pygame.Rect(222, TOP + 205, 155, 165),
        pygame.Rect(560, TOP + 205, 140, 160),
        pygame.Rect(735, TOP + 45, 195, 175),
        pygame.Rect(718, TOP + 180, 165, 165),
        pygame.Rect(790, TOP + 345, 140, 245),
    ),
    "church": (
        pygame.Rect(0, TOP, 322, 195),
        pygame.Rect(175, TOP + 55, 415, 390),
        pygame.Rect(665, TOP + 125, 235, 210),
        pygame.Rect(904, TOP, 26, 355),
        pygame.Rect(835, TOP + 160, 38, 40),
    ),
    "county": (
        pygame.Rect(90, TOP + 145, 135, 145),
        pygame.Rect(670, TOP + 158, 202, 170),
        pygame.Rect(14, TOP + 425, 52, 42),
        pygame.Rect(380, TOP + 40, 22, 20),
        pygame.Rect(350, TOP + 280, 30, 24),
        pygame.Rect(850, TOP + 420, 42, 35),
    ),
    "plains": (
        pygame.Rect(14, TOP + 420, 55, 48),
        pygame.Rect(350, TOP + 195, 25, 22),
        pygame.Rect(425, TOP + 425, 38, 46),
        pygame.Rect(72, TOP + 425, 34, 48),
        pygame.Rect(328, TOP + 425, 34, 48),
        pygame.Rect(545, TOP + 425, 34, 48),
        pygame.Rect(700, TOP + 425, 34, 48),
        pygame.Rect(875, TOP + 425, 34, 48),
    ),
    "forest": (
        pygame.Rect(0, TOP + 100, 105, 180),
        pygame.Rect(210, TOP + 55, 100, 195),
        pygame.Rect(330, TOP + 65, 100, 190),
        pygame.Rect(705, TOP, 125, 190),
        pygame.Rect(600, TOP + 265, 70, 100),
        pygame.Rect(165, TOP + 375, 90, 165),
        pygame.Rect(275, TOP + 350, 125, 175),
        pygame.Rect(555, TOP + 335, 135, 190),
        pygame.Rect(817, TOP + 365, 113, 190),
        pygame.Rect(830, TOP + 200, 60, 100),
        pygame.Rect(102, TOP + 320, 38, 30),
        pygame.Rect(520, TOP + 210, 38, 30),
        pygame.Rect(740, TOP + 260, 35, 28),
    ),
    "mountain": (
        pygame.Rect(0, TOP + 55, 310, 310),
        pygame.Rect(300, TOP + 105, 180, 335),
        pygame.Rect(550, TOP + 110, 280, 330),
        pygame.Rect(315, TOP, 445, 145),
        pygame.Rect(0, TOP + 380, 180, 100),
        pygame.Rect(635, TOP + 350, 220, 115),
    ),
    "nether": (
        pygame.Rect(0, TOP, VIEW_W, 225),
    ),
}
MAP_WALKWAYS = {
    "village": (
        pygame.Rect(0, TOP + 265, VIEW_W, 88),
        pygame.Rect(338, TOP + 320, 70, VIEW_H - 320),
        pygame.Rect(770, TOP + 300, 60, VIEW_H - 300),
    ),
    "forest": (pygame.Rect(VIEW_W - 150, TOP + 260, 150, 100),),
    "county": (pygame.Rect(0, TOP + 260, VIEW_W, 110),),
}
SAFE_ZONE_SPAWNS = {
    "village": (VIEW_W / 2, TOP + 300),
    "forest": (VIEW_W / 2, TOP + VIEW_H / 2),
    "mountains": (VIEW_W / 2, BOTTOM - 60),
    "caves": (VIEW_W - 65, TOP + VIEW_H / 2),
    "plains": (VIEW_W / 2, TOP + 55),
    "farm": (VIEW_W - 65, TOP + VIEW_H / 2),
    "county": (68, TOP + VIEW_H / 2),
    "port": (68, TOP + 210),
    "church": (VIEW_W / 2, BOTTOM - 70),
    "capital": (VIEW_W / 2, BOTTOM - 60),
    "nether": (VIEW_W / 2, BOTTOM - 70),
}


def _port_walkable(x: float, y: float) -> bool:
    point = (round(x), round(y))
    return any(walkway.collidepoint(point) for walkway in PORT_WALKWAYS)


def _map_walkable(zone_key: str, x: float, y: float) -> bool:
    if zone_key == "port":
        return _port_walkable(x, y)
    footprint = pygame.Rect(round(x) - 10, round(y) - 7, 20, 14)
    if any(footprint.colliderect(walkway) for walkway in MAP_WALKWAYS.get(zone_key, ())):
        return True
    return not any(footprint.colliderect(barrier) for barrier in MAP_BARRIERS.get(zone_key, ()))


def _generate_fallback_crop_image(crop: str, grown: bool) -> pygame.Surface:
    image = pygame.Surface(FARM_CROP_IMAGE_SIZE, pygame.SRCALPHA)
    stem_color = (101, 155, 84) if grown else (77, 116, 70)
    leaf_color = (116, 184, 98) if grown else (99, 143, 82)
    accent_color = {
        "wheat": (214, 190, 125),
        "cabbage": (116, 184, 98),
        "corn": (228, 212, 101),
        "carrot": (226, 132, 69),
        "barley": (197, 176, 98),
        "rye": (164, 181, 92),
        "crop": (121, 177, 127),
    }.get(crop, leaf_color)
    x, y = image.get_size()
    pygame.draw.line(image, stem_color, (x // 2, y - 2), (x // 2, y - 13), 3)
    if grown:
        pygame.draw.ellipse(image, accent_color, (x // 2 - 10, y - 20, 18, 15))
        pygame.draw.ellipse(image, leaf_color, (x // 2 - 15, y - 18, 15, 12))
        pygame.draw.ellipse(image, leaf_color, (x // 2 + 2, y - 18, 15, 12))
        pygame.draw.circle(image, accent_color, (x // 2, y - 17), 4)
    else:
        pygame.draw.ellipse(image, leaf_color, (x // 2 - 8, y - 13, 16, 12))
        pygame.draw.ellipse(image, leaf_color, (x // 2 - 14, y - 16, 12, 10))
        pygame.draw.ellipse(image, leaf_color, (x // 2 + 4, y - 16, 12, 10))
    return image


def _load_farm_crop_image(crop: str, grown: bool) -> pygame.Surface | None:
    key = (crop, grown)
    if key not in _FARM_CROP_IMAGES:
        stage = "fully grown" if grown else "not grown"
        path = Path(__file__).resolve().parent / "Crops" / f"{crop} {stage}.png"
        image = None
        if path.is_file():
            try:
                image = pygame.image.load(str(path))
            except (FileNotFoundError, pygame.error):
                image = None
        if image is None:
            image = _generate_fallback_crop_image(crop, grown)
        else:
            image = pygame.transform.smoothscale(image, FARM_CROP_IMAGE_SIZE)
        _FARM_CROP_IMAGES[key] = image
    return _FARM_CROP_IMAGES[key]


class GreatOakGame:
    def __init__(self, *, headless: bool = False) -> None:
        if headless:
            os.environ["SDL_VIDEODRIVER"] = "dummy"
            os.environ["SDL_AUDIODRIVER"] = "dummy"
        pygame.init()
        if pygame.mixer.get_init() is None:
            pygame.mixer.init()
        self.music_tracks = _load_background_music_tracks()
        self.current_music_key: str | None = None
        self.music_volume = 1.0
        pygame.display.set_caption("Great Oak | Medieval Realms")
        self.fullscreen = False
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.title_font = pygame.font.SysFont("Georgia", 39, bold=True)
        self.heading_font = pygame.font.SysFont("Georgia", 24, bold=True)
        self.body_font = pygame.font.SysFont("Trebuchet MS", 17)
        self.small_font = pygame.font.SysFont("Trebuchet MS", 14)
        self.tiny_font = pygame.font.SysFont("Trebuchet MS", 12)
        self.reward_title_font = pygame.font.SysFont("Trebuchet MS", 18, bold=True)
        self.reward_chance_font = pygame.font.SysFont("Trebuchet MS", 16, bold=True)
        self.database = AuthDatabase()
        self.running = True
        self.screen_name = "welcome"
        self.form_fields = {"username": "", "email": "", "phone": "", "password": "", "identifier": "", "code": "", "new_password": ""}
        self.field_labels = []
        self.focused = ""
        self.selected_class = "Warrior"
        self.auth_message = ""
        self.auth_message_color = RED
        self.user: User | None = None
        self.hero: Hero | None = None
        self.character_saves: dict[str, dict] = {}
        self.zone_key = "village"
        self.player_x, self.player_y = VIEW_W / 2, TOP + VIEW_H / 2
        self.facing = 1
        self.player_direction = "down"
        self.walk_phase = 0.0
        self.tick = 0.0
        self.mobs: list[Mob] = []
        self.spawn_clock = 0.0
        self.dragon_respawn_at = 0.0
        self.attack_cooldown = 0.0
        self.mage_basic_attacking = False
        self.mage_skill_attacking = False
        self.projectiles: list[dict] = []
        self.invulnerability = 0.0
        self.toast = ""
        self.toast_until = 0.0
        self.quest: Quest | None = None
        self.modal = ""
        self.inventory_page = 0
        self.inventory_category = "items"
        self.merchant_page = 0
        self.shop_items: tuple[str, ...] = ()
        self.shop_page = 0
        self.shop_is_capital = False
        self.fishing_until = 0.0
        self.farm_plots: dict[int, float] = {}
        self.action_cooldown: dict[str, float] = {}
        self.last_autosave = 0.0
        self.player_hit_timer = 0.0

    def notify(self, message: str, color=GOLD, duration: float = 3.2) -> None:
        self.toast, self.toast_until = message, self.tick + duration
        self.toast_color = color

    def _set_screen(self, screen_name: str, focused: str = "") -> None:
        self.screen_name = screen_name
        self.focused = focused
        if screen_name in {"login", "register", "recover"}:
            pygame.key.start_text_input()
            self._update_text_input_rect()
        else:
            pygame.key.stop_text_input()

    def _update_text_input_rect(self) -> None:
        rect = next((rect for key, rect in self.field_rects() if key == self.focused), None)
        if rect is not None:
            pygame.key.set_text_input_rect(rect)

    def start_new_game(self, user: User, hero_class: str) -> None:
        self.user = user
        self.hero = Hero(user.username, hero_class)
        self.character_saves = {}
        self.modal = ""
        self.zone_key = "village"
        self.player_x, self.player_y = VIEW_W / 2, TOP + VIEW_H / 2
        self.player_direction = "down"
        self.quest = None
        self.farm_plots = {}
        self._load_save()
        self._set_screen("game")
        self.spawn_zone_mobs()
        self.save_game()
        self.notify(f"Welcome to Great Oak, {self.user.username}.")

    def _load_save(self) -> None:
        if not self.user:
            return
        payload = self.database.load_game(self.user.id)
        if payload:
            try:
                state = json.loads(payload)
                characters = state.get("characters")
                if isinstance(characters, dict):
                    self.character_saves = {
                        hero_class: profile
                        for hero_class, profile in characters.items()
                        if hero_class in HERO_CLASSES and isinstance(profile, dict)
                    }
                    active_class = state.get("active_character")
                    if active_class not in self.character_saves:
                        active_class = next(iter(self.character_saves), None)
                    if active_class:
                        self._load_character_state(self.character_saves[active_class])
                    return

                # Upgrade the previous single-character save in memory; it is
                # written in the new format the next time the game saves.
                legacy_hero = Hero.from_dict(state["hero"])
                self.character_saves = {legacy_hero.hero_class: state}
                self._load_character_state(state)
            except (ValueError, TypeError, KeyError):
                self.notify("A damaged save was skipped.", RED)

    def _load_character_state(self, state: dict) -> None:
        self.hero = Hero.from_dict(state["hero"])
        self.zone_key = state.get("zone", "village") if state.get("zone") in ZONES else "village"
        self.dragon_respawn_at = float(state.get("dragon_respawn_at", 0.0))
        self._restore_player_position(state)
        self.quest = Quest(**state["quest"]) if state.get("quest") else None
        self.farm_plots = {
            int(index): self._normalize_farm_plot(plot)
            for index, plot in state.get("farm_plots", {}).items()
        }

    def _character_state(self) -> dict:
        return {
            "hero": self.hero.to_dict(),
            "zone": getattr(self, "zone_key", "village"),
            "player_x": getattr(self, "player_x", 0.0),
            "player_y": getattr(self, "player_y", 0.0),
            "dragon_respawn_at": getattr(self, "dragon_respawn_at", 0.0),
            "quest": self.quest.__dict__ if self.quest else None,
            "farm_plots": getattr(self, "farm_plots", {}),
        }

    def save_game(self) -> None:
        user = getattr(self, "user", None)
        hero = getattr(self, "hero", None)
        if not user or not hero:
            return
        characters = getattr(self, "character_saves", {})
        characters[hero.hero_class] = self._character_state()
        self.character_saves = characters
        data = {"active_character": hero.hero_class, "characters": characters}
        self.database.save_game(user.id, json.dumps(data))

    def _restore_player_position(self, state: dict) -> None:
        try:
            x = float(state.get("player_x"))
            y = float(state.get("player_y"))
        except (TypeError, ValueError):
            x = y = math.nan

        in_bounds = 18 <= x <= VIEW_W - 18 and TOP + 40 <= y <= BOTTOM - 28
        if math.isfinite(x) and math.isfinite(y) and in_bounds and _map_walkable(self.zone_key, x, y):
            self.player_x, self.player_y = x, y
            return

        fallback = SAFE_ZONE_SPAWNS.get(self.zone_key, (VIEW_W / 2, TOP + VIEW_H / 2))
        if _map_walkable(self.zone_key, *fallback):
            self.player_x, self.player_y = fallback
            return

        for y in range(TOP + 40, BOTTOM - 28, 24):
            for x in range(18, VIEW_W - 18, 24):
                if _map_walkable(self.zone_key, x, y):
                    self.player_x, self.player_y = x, y
                    return

    def submit_register(self) -> None:
        try:
            user = self.database.register(
                self.form_fields["username"], self.form_fields["email"],
                self.form_fields["password"], self.form_fields["phone"], self.selected_class,
            )
            self.start_new_game(user, self.selected_class)
        except AuthError as error:
            self.auth_message, self.auth_message_color = str(error), RED

    def submit_login(self) -> None:
        try:
            user = self.database.authenticate(self.form_fields["identifier"], self.form_fields["password"])
            self.user = user
            self.character_saves = {}
            self.hero = Hero(user.username)
            self.zone_key = "village"
            self.dragon_respawn_at = 0.0
            self.quest = None
            self.farm_plots = {}
            self._load_save()
            if not self.character_saves:
                self.hero = Hero(user.username)
            self._restore_player_position(
                self.character_saves.get(self.hero.hero_class, {})
            )
            self._set_screen("game")
            self.spawn_zone_mobs()
            self.modal = "hero_select"
            self.notify(f"Welcome back, {user.username}.")
        except (AuthError, ValueError, KeyError, TypeError) as error:
            self.auth_message, self.auth_message_color = str(error), RED

    def request_reset(self) -> None:
        try:
            self.database.request_reset(self.form_fields["identifier"])
            self.auth_message = "If the account exists, a code was sent to its registered email or phone."
            self.auth_message_color = GREEN
        except DeliveryError as error:
            self.auth_message, self.auth_message_color = str(error), RED
        except AuthError as error:
            self.auth_message, self.auth_message_color = str(error), RED

    def submit_reset(self) -> None:
        try:
            self.database.reset_password(self.form_fields["identifier"], self.form_fields["code"], self.form_fields["new_password"])
            self.auth_message = "Password changed. You can sign in now."
            self.auth_message_color = GREEN
            self._set_screen("login", "identifier")
        except AuthError as error:
            self.auth_message, self.auth_message_color = str(error), RED

    def spawn_zone_mobs(self) -> None:
        self.mobs.clear()
        if self.zone_key == "nether":
            if self.dragon_respawn_at > time.time():
                return
            self.dragon_respawn_at = 0.0
        if self.zone_key not in BESTIARY:
            return
        count = 1 if self.zone_key == "nether" else random.randint(2, 4)
        for _ in range(count):
            self.mobs.append(Mob.for_zone(self.zone_key, self.hero.level, random.randint(100, VIEW_W-100), random.randint(TOP+140, BOTTOM-75)))

    def change_zone(self, exit_gate: Exit) -> None:
        reason = travel_requirement(exit_gate, self.hero.level, self.hero.capital_pass)
        if reason:
            self.notify(reason, RED, 4.0)
            return
        getattr(self, "projectiles", []).clear()
        origin_zone = self.zone_key
        self.zone_key = exit_gate.destination
        if self.zone_key == "port":
            self.player_x, self.player_y = 68, TOP + 210
        elif self.zone_key == "church" and origin_zone == "nether":
            self.player_x, self.player_y = 820, TOP + 373
        elif exit_gate.side == "north":
            self.player_x, self.player_y = VIEW_W / 2, BOTTOM - 48
        elif exit_gate.side == "south":
            self.player_x, self.player_y = VIEW_W / 2, TOP + 55
        elif exit_gate.side == "west":
            self.player_x, self.player_y = VIEW_W - 65, TOP + VIEW_H / 2
        elif exit_gate.side == "east":
            self.player_x, self.player_y = 68, TOP + VIEW_H / 2
        else:
            self.player_x, self.player_y = VIEW_W / 2, BOTTOM - 70
        self.spawn_zone_mobs()
        self.notify(f"Arrived: {ZONES[self.zone_key].name}.")
        self.save_game()

    def nearest_object(self):
        objects = self._objects_in_zone()
        close = [(math.hypot(x-self.player_x, y-self.player_y), kind, label, x, y) for kind, label, x, y in objects]
        close = [item for item in close if item[0] < 82]
        return min(close, default=None, key=lambda item: item[0])

    def _objects_in_zone(self):
        zone_key = getattr(self, "zone_key", "county")
        if zone_key == "village":
            village_npcs = (
                ("quest", "Guild Master"),
                ("assistant", "Guild Assistant"),
                ("shop", "Village Shopkeeper"),
                ("npc", "Villager"),
                ("quest", "Farmer"),
            )
            return [
                (kind, label, *self._village_map_point(label))
                for kind, label in village_npcs
            ]
        if zone_key == "county":
            return [
                ("quest", "County Reeve", 620, TOP+290),
                ("npc", "Villager", 780, TOP+410),
                ("traveler_merchant", "Traveler Merchant", 680, TOP+420),
            ]
        if zone_key == "port":
            return [("fish", "Fishing Pier", 745, TOP+450), ("npc", "Fisher", 795, TOP+410)]
        if zone_key == "farm":
            plots = [("farm", f"Crop Plot {i+1}", *point) for i, point in enumerate(FARM_PLOT_ANCHORS)]
            return plots + [("livestock", "Livestock", *FARM_LIVESTOCK_ANCHOR), ("quest", "Farmer", 160, TOP+280)]
        if zone_key == "church":
            return [("portal_capital", "Portal to Capital", 700, TOP+373), ("portal_nether", "Netherworld Portal", 820, TOP+373), ("quest", "Bishop", 330, TOP+500)]
        if zone_key == "capital":
            return [("shop_capital", "Capital Shopkeeper", 790, TOP+345), ("npc", "King", 240, TOP+320), ("npc", "Royal Guard", 370, TOP+400), ("portal_church", "Monument Portal", 570, TOP+550)]
        if zone_key == "nether" and getattr(self, "dragon_respawn_at", 0.0) > time.time() and not any(mob.alive for mob in getattr(self, "mobs", [])):
            return [("portal_church", "Portal to Chapel", 790, TOP+345)]
        return []

    @staticmethod
    def _village_map_point(label: str) -> tuple[int, int]:
        x_ratio, y_ratio = VILLAGE_NPC_ANCHORS[label]
        return round(VIEW_W * x_ratio), TOP + round(VIEW_H * y_ratio)

    def interact(self) -> None:
        nearest = self.nearest_object()
        if not nearest:
            self.notify("Nothing nearby to interact with.", MUTED)
            return
        _, kind, label, _, _ = nearest
        if kind == "quest":
            self._quest_interaction(label)
        elif kind == "assistant":
            if not self.hero.capital_pass and self.hero.level < 10:
                try:
                    self.notify(purchase(self.hero, "capital_pass"))
                except ShopError as error:
                    self.notify(f"Guild permits: {error} (Capital Pass costs 350 Gold.)", RED)
            else:
                self.notify("The guild assistant keeps the village records.", MUTED)
        elif kind in {"shop", "shop_capital"}:
            self.shop_items = VILLAGE_STOCK if kind == "shop" else CAPITAL_STOCK
            self.shop_page = 0
            self.shop_is_capital = kind == "shop_capital"
            self.modal = "shop"
        elif kind == "traveler_merchant":
            self.merchant_page = 0
            self.modal = "traveler_merchant"
        elif kind == "portal_capital":
            self.change_zone(Exit("portal", "capital", "Capital Monument", portal=True))
        elif kind == "portal_nether":
            self.change_zone(Exit("portal", "nether", "Netherworld Portal", "level30", portal=True))
        elif kind == "portal_church":
            self.change_zone(Exit("portal", "church", "Monument Portal", portal=True))
        elif kind == "fish":
            if self.fishing_until:
                self.notify("Your line is already in the water.", MUTED)
            else:
                self.fishing_until = self.tick + 2.3
                self.notify("Line cast. The tide is tugging...", GREEN)
        elif kind == "farm":
            index = self._farm_plot_index(nearest[3])
            planted = self.farm_plots.get(index)
            if planted is not None and time.time() - self._farm_plot_details(planted)[0] >= CROP_GROWTH_SECONDS:
                _, seed_id = self._farm_plot_details(planted)
                crop = FARM_SEEDS.get(seed_id, FARM_SEEDS["seed"])
                self.farm_plots.pop(index)
                self.hero.add_item(crop["crop"], crop["yield"])
                self._quest_item(crop["crop"])
                self.notify(f"Harvested {crop['yield']} {crop['crop'].replace('_', ' ')}.", GREEN)
                self.save_game()
            elif planted is not None:
                planted_at, _ = self._farm_plot_details(planted)
                remaining = max(1, int(CROP_GROWTH_SECONDS - (time.time() - planted_at)))
                minutes, seconds = divmod(remaining, 60)
                wait = f"{minutes}m {seconds}s" if minutes else f"{seconds}s"
                self.notify(f"The crop needs {wait} more to grow.", MUTED)
            else:
                self._plant_seed(index)
        elif kind == "livestock":
            if self.tick < self.action_cooldown.get("livestock", 0):
                self.notify("The animals need a moment.", MUTED)
            else:
                self.action_cooldown["livestock"] = self.tick + 5
                item = random.choice(("milk", "egg", "wool"))
                self.hero.add_item(item)
                self._quest_item(item)
                self.notify(f"Collected {item} from the farm.", GREEN)
        else:
            self.notify(f"{label}: The road is safer with a hero nearby.", MUTED)

    @staticmethod
    def _farm_plot_index(x: int) -> int:
        return min(range(len(FARM_PLOT_ANCHORS)), key=lambda index: abs(FARM_PLOT_ANCHORS[index][0] - x))

    @staticmethod
    def _farm_seed_button(index: int, count: int) -> pygame.Rect:
        width = min(
            FARM_SEED_BUTTON.width,
            (VIEW_W - FARM_SEED_BUTTON.x - 12 - FARM_SEED_BUTTON_GAP * (count - 1)) // count,
        )
        x = FARM_SEED_BUTTON.x + (width + FARM_SEED_BUTTON_GAP) * index
        return pygame.Rect(x, FARM_SEED_BUTTON.y, width, FARM_SEED_BUTTON.height)

    @staticmethod
    def _normalize_farm_plot(plot):
        if isinstance(plot, dict):
            seed_id = plot.get("seed", "seed")
            if seed_id not in FARM_SEEDS:
                seed_id = "seed"
            return {"planted_at": float(plot.get("planted_at", 0)), "seed": seed_id}
        return float(plot)

    @staticmethod
    def _farm_plot_details(plot) -> tuple[float, str]:
        if isinstance(plot, dict):
            return float(plot.get("planted_at", 0)), plot.get("seed", "seed")
        return float(plot), "seed"

    def _choose_hero_class(self, hero_class: str) -> None:
        if hero_class not in HERO_CLASSES:
            return
        self.save_game()
        if hero_class != self.hero.hero_class:
            profile = self.character_saves.get(hero_class)
            if profile:
                self._load_character_state(profile)
            else:
                self.hero = Hero(self.user.username, hero_class)
                self.zone_key = "village"
                self.player_x, self.player_y = VIEW_W / 2, TOP + VIEW_H / 2
                self.dragon_respawn_at = 0.0
                self.quest = None
                self.farm_plots = {}
            self.spawn_zone_mobs()
        self.modal = ""
        self.save_game()
        self.notify(f"You chose {hero_class}.", GREEN)

    def _available_farm_seeds(self) -> list[str]:
        if not self.hero:
            return []
        return [seed_id for seed_id in FARM_SEEDS if self.hero.inventory.get(seed_id, 0) > 0]

    def _inventory_page_items(self) -> tuple[list[tuple[str, int]], int]:
        items = self._inventory_items()
        page_count = max(1, (len(items) + INVENTORY_PAGE_SIZE - 1) // INVENTORY_PAGE_SIZE)
        self.inventory_page = max(0, min(getattr(self, "inventory_page", 0), page_count - 1))
        start = self.inventory_page * INVENTORY_PAGE_SIZE
        return items[start:start + INVENTORY_PAGE_SIZE], page_count

    def _pack_items(self) -> dict[str, int]:
        items = dict(self.hero.inventory)
        if self.hero.capital_pass:
            items["capital_pass"] = max(items.get("capital_pass", 0), 1)
        for item_id in self.hero.owned_weapons:
            items[item_id] = max(items.get(item_id, 0), 1)
        for item_id in self.hero.equipment.values():
            if item_id:
                items[item_id] = max(items.get(item_id, 0), 1)
        return items

    def _inventory_category(self, item_id: str) -> str:
        item = ITEMS.get(item_id, {})
        if item_id in CROP_ITEM_IDS or item_id in FARM_SEEDS or item_id.endswith("_seed") or item.get("kind") == "seed":
            return "crops"
        if item_id in TRADE_GOOD_IDS:
            return "goods"
        if item.get("kind") == "weapon":
            return "weapons"
        if item.get("kind") == "consumable":
            return "potions"
        return "ability"

    def _inventory_items(self) -> list[tuple[str, int]]:
        category = getattr(self, "inventory_category", "items")
        items = []
        for item_id, quantity in self._pack_items().items():
            item_category = self._inventory_category(item_id)
            if category == "items" and item_category in {"crops", "goods"}:
                continue
            if category not in {"items", item_category}:
                continue
            items.append((item_id, quantity))
        category_order = {"weapons": 0, "potions": 1, "ability": 2, "goods": 3, "crops": 4}
        return sorted(
            items,
            key=lambda entry: (
                category_order[self._inventory_category(entry[0])],
                ITEMS.get(entry[0], {}).get("name", entry[0].replace("_", " ")).casefold(),
            ),
        )

    def _plant_seed(self, index: int, seed_id: str = "seed") -> None:
        if self.farm_plots.get(index) is not None:
            self.notify("That plot is already planted.", MUTED)
            return
        if seed_id not in FARM_SEEDS or not self.hero.remove_item(seed_id):
            self.notify("You need seeds. Buy crop seeds from the village shopkeeper.", RED)
            return
        self.farm_plots[index] = {"planted_at": time.time(), "seed": seed_id}
        self._quest_planted()
        self.save_game()
        crop = FARM_SEEDS[seed_id]["crop"]
        self.notify(f"{crop.title()} planted. Check back in a couple of minutes.", GREEN)

    def _plant_nearby_plot(self, seed_id: str | None = None) -> None:
        nearest = self.nearest_object()
        if not nearest or nearest[1] != "farm":
            self.notify("Move close to an empty crop plot to plant.", MUTED)
            return
        index = self._farm_plot_index(nearest[3])
        if self.farm_plots.get(index) is not None:
            self.notify("That plot is occupied. Press E to check or harvest it.", MUTED)
            return
        available = self._available_farm_seeds()
        if seed_id is None:
            seed_id = available[0] if available else "seed"
        self._plant_seed(index, seed_id)

    def _quest_interaction(self, giver: str) -> None:
        if self.quest and self.quest.giver != giver:
            self.notify(f"Your active quest belongs to {self.quest.giver}.", MUTED, 4)
            return
        if giver == "Bishop" and (not self.quest or not self.quest.complete):
            self.modal = "bishop_rewards"
            return
        if self.quest and self.quest.complete:
            quest = self.quest
            self.hero.earn_gold(quest.gold_reward)
            levels = self.hero.gain_experience(quest.xp_reward)
            capped_rewards = []
            quest_item_added = 0
            if quest.item_reward and quest.item_reward_count:
                quest_item_added = self.hero.add_item(quest.item_reward, quest.item_reward_count)
                if quest_item_added < quest.item_reward_count:
                    name = ITEMS.get(quest.item_reward, {}).get("name", quest.item_reward.replace("_", " "))
                    capped_rewards.append(f"{quest.item_reward_count - quest_item_added} {name}")
            bishop_rewards = roll_bishop_rewards(self.hero.hero_class) if quest.giver == "Bishop" else {}
            drops = []
            for item, count in bishop_rewards.items():
                added = self.hero.add_item(item, count)
                if added:
                    name = ITEMS.get(item, {}).get("name", item.replace("_", " "))
                    drops.append(f"{added} {name}" if added > 1 else name)
                if added < count:
                    name = ITEMS.get(item, {}).get("name", item.replace("_", " "))
                    capped_rewards.append(f"{count - added} {name}")
            self.quest = None
            if quest.giver == "Bishop":
                reward = "Dragon bounty: " + (", ".join(drops) if drops else "no bonus items this time")
            else:
                reward = f"Quest complete: +{quest.gold_reward} Gold, +{quest.xp_reward} XP"
                if quest_item_added:
                    reward += f", +{quest_item_added} {quest.item_reward.replace('_', ' ')}"
            if capped_rewards:
                reward += ". Inventory limit reached; unable to carry " + ", ".join(capped_rewards)
            if levels:
                reward += f". Level {self.hero.level}!"
            self.notify(reward, GREEN, 5)
            self.save_game()
        elif self.quest:
            self.notify(f"{self.quest.description} ({self.quest.progress}/{self.quest.required})", GOLD, 5)
        else:
            self.quest = generate_quest(self.hero.level, giver)
            self.notify(f"Quest accepted: {self.quest.description}", GREEN, 5)
            self.save_game()

    def _accept_bishop_quest(self) -> None:
        if self.quest:
            self.modal = ""
            return
        self.quest = generate_quest(self.hero.level, "Bishop")
        self.modal = ""
        self.notify(f"Quest accepted: {self.quest.description}", GREEN, 5)
        self.save_game()

    def _quest_item(self, item: str) -> None:
        if self.quest and self.quest.kind == "gather" and self.quest.target == item:
            self.quest.progress = min(self.quest.required, self.quest.progress + 1)
            if self.quest.complete:
                self.notify("Gathering objective complete. Return to your quest giver.", GREEN, 4)

    def _quest_planted(self) -> None:
        if self.quest and self.quest.kind == "plant" and self.quest.target == "seed":
            self.quest.progress = min(self.quest.required, self.quest.progress + 1)
            if self.quest.complete:
                self.notify("Planting objective complete. Return to the Farmer.", GREEN, 4)

    def _attack(self, skill_key: str | None = None) -> None:
        if self.attack_cooldown > 0:
            return
        advanced_weapon = _has_advanced_class_weapon(self.hero)
        if skill_key and self.hero.hero_class in STARTER_CLASS_WEAPONS and not advanced_weapon:
            weapon_type = "staff" if self.hero.hero_class == "Mage" else "bow"
            self.notify(f"Upgrade your {weapon_type} to unlock class skills.", RED)
            return
        skill = HERO_SKILLS[self.hero.hero_class].get(skill_key) if skill_key else None
        if skill:
            resource = skill["resource"]
            if getattr(self.hero, resource) < skill["cost"]:
                resource_name = "Mana" if resource == "mp" else "Stamina"
                self.notify(f"Not enough {resource_name} for {skill['name']}.", RED)
                return
            reach = (
                MAGE_LIGHTNING_RANGE if self.hero.hero_class == "Mage"
                else MARKSMAN_ATTACK_RANGE if self.hero.hero_class == "Marksman"
                else WARRIOR_ATTACK_RANGE
            )
            damage = int(self.hero.attack * skill["multiplier"])
        else:
            reach = MARKSMAN_ATTACK_RANGE if self.hero.hero_class == "Marksman" else WARRIOR_ATTACK_RANGE
            damage = self.hero.attack
        targets = [(math.hypot(mob.x-self.player_x, mob.y-self.player_y), mob) for mob in self.mobs if mob.alive]
        candidates = [item for item in targets if item[0] <= reach]
        if not candidates:
            return
        _, mob = min(candidates, key=lambda item: item[0])
        if skill:
            setattr(self.hero, skill["resource"], getattr(self.hero, skill["resource"]) - skill["cost"])
            damage = int(damage * (1 + self.hero.ability * 0.05))
        self.attack_cooldown = skill["cooldown"] if skill else .35
        self.mage_basic_attacking = (
            self.hero.hero_class == "Mage" and skill is None
        )
        self.mage_skill_attacking = self.hero.hero_class == "Mage" and skill is not None

        if self.hero.hero_class == "Marksman":
            distance_x = mob.x - self.player_x
            distance_y = mob.y - self.player_y
            distance = math.hypot(distance_x, distance_y)
            direction_x = distance_x / max(1, distance)
            direction_y = distance_y / max(1, distance)
            self.player_direction = (
                "right" if direction_x > 0 else "left"
            ) if abs(direction_x) >= abs(direction_y) else (
                "down" if direction_y > 0 else "up"
            )
            self.facing = 1 if direction_x >= 0 else -1
            flight_duration = max(0.08, distance / 700)
            self.attack_cooldown = max(self.attack_cooldown, flight_duration)
            projectiles = getattr(self, "projectiles", [])
            projectiles.append({
                "mob": mob,
                "start": (
                    self.player_x + direction_x * 13,
                    self.player_y + direction_y * 13,
                ),
                "elapsed": 0.0,
                "duration": flight_duration,
                "damage": damage,
                "skill_name": skill["name"] if skill else None,
                "kind": f"marksman_{skill_key}" if skill else "arrow",
            })
            self.projectiles = projectiles
            return

        if self.hero.hero_class == "Mage" and skill:
            distance_x = mob.x - self.player_x
            distance_y = mob.y - self.player_y
            distance = math.hypot(distance_x, distance_y)
            direction_x = distance_x / max(1, distance)
            direction_y = distance_y / max(1, distance)
            self.player_direction = (
                "right" if direction_x > 0 else "left"
            ) if abs(direction_x) >= abs(direction_y) else (
                "down" if direction_y > 0 else "up"
            )
            self.facing = 1 if direction_x >= 0 else -1
            flight_duration = max(0.08, distance / 650)
            self.attack_cooldown = max(self.attack_cooldown, flight_duration)
            projectiles = getattr(self, "projectiles", [])
            projectiles.append({
                "mob": mob,
                "start": (
                    self.player_x + direction_x * 13,
                    self.player_y + direction_y * 13,
                ),
                "elapsed": 0.0,
                "duration": flight_duration,
                "damage": damage,
                "skill_name": skill["name"],
                "kind": f"mage_{skill_key}",
            })
            self.projectiles = projectiles
            return

        self._apply_attack_hit(mob, damage, skill["name"] if skill else None)

    def _update_projectiles(self, dt: float) -> None:
        pending = []
        for projectile in getattr(self, "projectiles", []):
            mob = projectile["mob"]
            if not mob.alive or mob not in self.mobs:
                continue
            projectile["elapsed"] += dt
            if projectile["elapsed"] >= projectile["duration"]:
                self._apply_attack_hit(mob, projectile["damage"], projectile["skill_name"])
            else:
                pending.append(projectile)
        self.projectiles = pending

    def _apply_attack_hit(self, mob: Mob, damage: int, skill_name: str | None = None) -> None:
        killed = mob.receive_hit(damage)
        if killed:
            if mob.name == "Dragon" and self.zone_key == "nether":
                self.dragon_respawn_at = time.time() + DRAGON_RESPAWN_SECONDS
            self.hero.kills += 1
            luck_multiplier = 1 + self.hero.luck_percent(time.time()) / 100
            gold_reward = int(round(mob.gold_reward * luck_multiplier))
            self.hero.earn_gold(gold_reward)
            extra_gold, drops = self._roll_mob_drops(mob, luck_multiplier)
            if extra_gold:
                self.hero.earn_gold(extra_gold)
                gold_reward += extra_gold
            xp = 60 + mob.level * 19 if mob.boss else 22 + mob.level * 8
            levels = self.hero.gain_experience(xp)
            target_matches = self.quest and (
                self.quest.target == mob.name
                or self.quest.target == "Slime" and mob.name in SLIME_NAMES
            )
            if self.quest and self.quest.kind == "slay" and target_matches and self.quest.region == self.zone_key:
                self.quest.progress = min(self.quest.required, self.quest.progress + 1)
            message = f"{mob.name} defeated: +{xp} XP, +{gold_reward} Gold."
            if drops:
                message += " Loot: " + ", ".join(drops) + "."
            if levels:
                message += f" Level {self.hero.level}!"
            self.notify(message, GREEN, 4.5)
            self.mobs.remove(mob)
            if self.zone_key in BESTIARY and self.zone_key != "nether" and not self.mobs:
                self.spawn_clock = MOB_RESPAWN_INTERVAL
            self.save_game()
        else:
            if skill_name:
                self.notify(f"{skill_name} hits {mob.name}: {mob.hp}/{mob.max_hp} HP", MUTED, 1.1)
            else:
                self.notify(f"{mob.name}: {mob.hp}/{mob.max_hp} HP", MUTED, 1.1)

    def _roll_mob_drops(self, mob: Mob, luck_multiplier: float) -> tuple[int, list[str]]:
        drops: list[str] = []
        bonus_gold = 0

        def drop(item_id: str, quantity: int = 1) -> None:
            self.hero.add_item(item_id, quantity)
            self._quest_item(item_id)
            name = ITEMS[item_id]["name"]
            drops.append(f"{quantity} {name}" if quantity > 1 else name)

        def succeeds(chance: float) -> bool:
            return random.random() < min(1.0, chance * luck_multiplier)

        if mob.name in SLIME_NAMES:
            color = mob.name.split()[0].lower()
            slime_drops = {
                "green": (
                    (0.50, f"{color}_slime_ball", lambda: 10),
                    (0.35, f"{color}_slime_string", lambda: random.randint(3, 5)),
                    (0.05, f"{color}_slime_ring", lambda: 1),
                    (0.01, f"{color}_slime_core", lambda: 1),
                ),
                "blue": (
                    (0.50, f"{color}_slime_ball", lambda: 10),
                    (0.35, f"{color}_slime_string", lambda: random.randint(5, 7)),
                    (0.05, f"{color}_slime_ring", lambda: 1),
                    (0.01, f"{color}_slime_core", lambda: 1),
                ),
                "red": (
                    (0.0001, f"{color}_slime_ring", lambda: 1),
                    (0.0001, f"{color}_slime_core", lambda: 1),
                ),
            }[color]
            for chance, item_id, quantity in slime_drops:
                if succeeds(chance):
                    drop(item_id, quantity())
            if color == "red":
                drop("red_slime_ball", random.randint(5, 10))
                drop("red_slime_string", random.randint(7, 10))
            if succeeds(0.25):
                gold_amount = random.randint(100, 150) if color == "red" else 100
                bonus_gold = int(round(gold_amount * luck_multiplier))

        if succeeds(0.36):
            item_id = random.choice(("herb", "ore", "glow_mushroom", "wild_berry"))
            self.hero.add_item(item_id)
            self._quest_item(item_id)
            drops.append(ITEMS[item_id]["name"])
        if succeeds(0.10):
            drop("mushroom")
        return bonus_gold, drops

    def use_item(self, item_id: str) -> None:
        item = ITEMS.get(item_id, {})
        if item.get("restore_stamina") and not self.hero.max_stamina:
            self.notify("This hero cannot use Stamina.", RED)
            return
        if item.get("eternity") and self.hero.eternity_used:
            self.notify("You have already used the Eternity Potion.", RED)
            return
        if not self.hero.remove_item(item_id):
            self.notify("You do not have that potion.", RED)
            return
        if item.get("eternity"):
            self.hero.eternity_used = True
            self.hero.hp = self.hero.max_hp
            self.notify("Eternity Potion used: maximum HP is permanently multiplied by 5.", GREEN)
            self.save_game()
            return
        if item.get("mp_multiplier"):
            now = time.time()
            already_active = now < self.hero.mp_expires_at
            self.hero.active_mp_multiplier = max(
                self.hero.active_mp_multiplier if already_active else 1.0,
                float(item["mp_multiplier"]),
            )
            self.hero.mp_expires_at = max(
                self.hero.mp_expires_at if already_active else 0.0,
                now + int(item["mp_duration"]),
            )
            if not already_active:
                self.hero.mp = min(self.hero.max_mp, self.hero.mp * int(item["mp_multiplier"]))
            self.notify(f"Used {item['name']}: maximum Mana doubled for {item['mp_duration'] // 60} minutes.", GREEN)
            self.save_game()
            return
        if item.get("full_hp"):
            self.hero.hp = self.hero.max_hp
        else:
            heal = (
                math.ceil(self.hero.max_hp * float(item["heal_percent"]))
                if "heal_percent" in item else int(item.get("heal", 0))
            )
            self.hero.restore(hp=heal)
        if item.get("full_mp"):
            self.hero.mp = self.hero.max_mp
        else:
            mana_restore = (
                math.ceil(self.hero.max_mp * float(item["restore_mp_percent"]))
                if "restore_mp_percent" in item else int(item.get("restore_mp", 0))
            )
            self.hero.restore(mp=mana_restore, stamina=int(item.get("restore_stamina", 0)))
        if item.get("luck_bonus"):
            now = time.time()
            current_bonus = self.hero.active_luck_bonus if now < self.hero.luck_expires_at else 0
            self.hero.active_luck_bonus = max(current_bonus, int(item["luck_bonus"]))
            active_until = self.hero.luck_expires_at if now < self.hero.luck_expires_at else 0
            self.hero.luck_expires_at = max(active_until, now + int(item["luck_duration"]))
            self.notify(f"Used {item['name']}: +{item['luck_bonus']}% Luck for {item['luck_duration'] // 60} minutes.", GREEN)
        else:
            self.notify(f"Used {item.get('name', item_id.replace('_', ' '))}.", GREEN)
        self.save_game()

    def _handle_movement(self, keys, dt: float) -> None:
        dx = float(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - float(keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = float(keys[pygame.K_s] or keys[pygame.K_DOWN]) - float(keys[pygame.K_w] or keys[pygame.K_UP])
        if not dx and not dy:
            return
        length = math.hypot(dx, dy)
        dx, dy = dx/length, dy/length
        if abs(dx) > abs(dy):
            self.player_direction = "right" if dx > 0 else "left"
        else:
            self.player_direction = "down" if dy > 0 else "up"
        sprint = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        speed = (215 if sprint and self.hero.max_stamina else 155) * (1 + self.hero.agility * 0.03)
        if sprint and self.hero.max_stamina:
            if self.hero.stamina > 0:
                self.hero.stamina = max(0, self.hero.stamina - int(26*dt))
            else:
                speed = 155
        elif self.hero.max_stamina:
            self.hero.stamina = min(self.hero.max_stamina, self.hero.stamina + int(17*dt))
        next_x = max(18, min(VIEW_W-18, self.player_x + dx*speed*dt))
        next_y = max(TOP+40, min(BOTTOM-28, self.player_y + dy*speed*dt))
        if not _map_walkable(self.zone_key, next_x, next_y):
            if _map_walkable(self.zone_key, next_x, self.player_y):
                self.player_x = next_x
            if _map_walkable(self.zone_key, self.player_x, next_y):
                self.player_y = next_y
        else:
            self.player_x, self.player_y = next_x, next_y
        self.walk_phase += dt
        if dx:
            self.facing = 1 if dx > 0 else -1
        for exit_gate in ZONES[self.zone_key].exits:
            if exit_gate.portal:
                continue
            at_gate = {
                "north": self.player_y <= TOP+42,
                "south": self.player_y >= BOTTOM-31,
                "east": self.player_x >= VIEW_W-19,
                "west": self.player_x <= 19,
                "southwest": self.player_x <= 100 and self.player_y >= BOTTOM-55,
            }.get(exit_gate.side, False)
            if at_gate:
                self.change_zone(exit_gate)
                break

    def update(self, dt: float) -> None:
        self.tick += dt
        if self.screen_name != "game" or not self.hero:
            return
        self._update_background_music()
        self.hero.update_effects(time.time())
        keys = pygame.key.get_pressed()
        if not self.modal:
            self._handle_movement(keys, dt)
        self.attack_cooldown = max(0, self.attack_cooldown-dt)
        self.invulnerability = max(0, self.invulnerability-dt)
        if self.fishing_until and self.tick >= self.fishing_until:
            self.fishing_until = 0
            item = random.choice(("fish", "fish", "seaweed"))
            self.hero.add_item(item)
            self._quest_item(item)
            self.notify(f"A good catch: {item.replace('_', ' ')}.", GREEN)
        if self.zone_key == "nether":
            if not self.mobs and self.dragon_respawn_at <= time.time():
                self.spawn_zone_mobs()
        elif self.zone_key in BESTIARY and len(self.mobs) < 5:
            self.spawn_clock += dt
            if self.spawn_clock > MOB_RESPAWN_INTERVAL:
                self.spawn_clock = 0
                self.mobs.append(Mob.for_zone(self.zone_key, self.hero.level, random.randint(65, VIEW_W-65), random.randint(TOP+120, BOTTOM-60)))
        for mob in self.mobs[:]:
            damage = mob.update(dt, self.player_x, self.player_y, self.tick)
            if damage and self.invulnerability <= 0:
                actual = self.hero.take_damage(damage, mob.name)
                self.invulnerability = .8
                self.player_hit_timer = 0.5
                self.notify(f"{mob.name} hits for {actual} damage.", RED, 1.1)
                if self.hero.hp <= 0:
                    getattr(self, "projectiles", []).clear()
                    self.zone_key = "village"
                    self.player_x, self.player_y = VIEW_W/2, TOP+VIEW_H/2
                    self.hero.hp = max(1, self.hero.max_hp//2)
                    self.hero.mp = max(0, self.hero.max_mp//2)
                    self.hero.gold = int(self.hero.gold*.92)
                    self.spawn_zone_mobs()
                    self.notify("The Guild Healers revived you. Some Gold was lost.", RED, 5)
        self._update_projectiles(dt)
        self.player_hit_timer = max(0.0, self.player_hit_timer - dt)
        if self.tick - self.last_autosave > 20:
            self.save_game()
            self.last_autosave = self.tick

    def _update_background_music(self) -> None:
        music_key = _background_music_key(self.zone_key)
        if music_key is None:
            if self.current_music_key is not None:
                pygame.mixer.music.stop()
                self.current_music_key = None
            return
        if music_key == self.current_music_key and pygame.mixer.music.get_busy():
            return
        pygame.mixer.music.load(str(self.music_tracks[music_key]))
        pygame.mixer.music.set_volume(self.music_volume)
        pygame.mixer.music.play(-1)
        self.current_music_key = music_key

    def _set_music_volume(self, volume: float) -> None:
        self.music_volume = round(max(0.0, min(1.0, volume)), 2)
        pygame.mixer.music.set_volume(self.music_volume)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.save_game()
            self.running = False
        elif event.type == pygame.TEXTINPUT and self.focused and self.screen_name in {"login", "register", "recover"}:
            self.form_fields[self.focused] += event.text
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._mouse_click(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            if self.screen_name == "game" and not self.modal:
                self._plant_nearby_plot()
        elif event.type == pygame.KEYDOWN:
            self._key_down(event)

    def _key_down(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_F11:
            self.fullscreen = not self.fullscreen
            flags = pygame.FULLSCREEN | pygame.SCALED if self.fullscreen else 0
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
            return
        if self.screen_name != "game":
            if event.key == pygame.K_ESCAPE:
                self._set_screen("welcome")
                self.auth_message = ""
            elif event.key == pygame.K_TAB:
                self._cycle_focus()
            elif event.key == pygame.K_BACKSPACE and self.focused:
                self.form_fields[self.focused] = self.form_fields[self.focused][:-1]
            elif event.key == pygame.K_RETURN:
                if self.screen_name == "login":
                    self.submit_login()
                elif self.screen_name == "register":
                    self.submit_register()
                elif self.screen_name == "recover":
                    self.request_reset() if not self.auth_message else self.submit_reset()
            elif self.screen_name == "register" and event.unicode in {"1", "2", "3"}:
                self.selected_class = {"1":"Warrior", "2":"Mage", "3":"Marksman"}[event.unicode]
            return
        if self.modal == "hero_select":
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self._choose_hero_class(HERO_CLASSES[event.key - pygame.K_1])
            elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                self.modal = ""
                self.save_game()
            return
        if event.key == pygame.K_ESCAPE:
            if self.modal:
                self._close_modal()
            else:
                self.modal = "menu"
        elif self.modal == "shop":
            if event.key == pygame.K_t:
                self.modal = "topup"
            elif event.key == pygame.K_c and getattr(self, "shop_is_capital", False):
                self.modal = "crafting"
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
                self.buy_shop_index(event.key - pygame.K_1)
        elif self.modal == "crafting":
            recipe_ids = tuple(CRAFTING_RECIPES)
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                index = event.key - pygame.K_1
                if index < len(recipe_ids):
                    self.craft_item(recipe_ids[index])
        elif self.modal == "attributes":
            attribute = {
                pygame.K_1: "agility",
                pygame.K_2: "ability",
                pygame.K_3: "hp_attribute",
                pygame.K_4: "luck",
                pygame.K_5: "mp_attribute",
            }.get(event.key)
            if attribute:
                self.allocate_attribute(attribute)
        elif self.modal == "traveler_merchant":
            if event.key == pygame.K_s:
                total, sold = self.sell_all_traveler_merchant_items()
                if sold:
                    self.notify(f"Sold {sold} items for {total} Gold.", GREEN)
                else:
                    self.notify("The merchant has no sellable items right now.", MUTED)
            elif event.key in (pygame.K_LEFT, pygame.K_PAGEUP):
                self._traveler_merchant_page_items()
                self.merchant_page = max(0, self.merchant_page - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_PAGEDOWN):
                _, page_count = self._traveler_merchant_page_items()
                self.merchant_page = min(page_count - 1, self.merchant_page + 1)
            elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                self.modal = ""
        elif self.modal == "bishop_rewards":
            if event.key in (pygame.K_RETURN, pygame.K_a) and not self.quest:
                self._accept_bishop_quest()
        elif self.modal == "inventory":
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.use_item({pygame.K_1: "health_potion", pygame.K_2: "mana_potion", pygame.K_3: "stamina_potion"}[event.key])
            elif event.key in (pygame.K_h, pygame.K_m):
                self.use_item("health_potion" if event.key == pygame.K_h else "mana_potion")
            elif event.key in (pygame.K_PAGEUP, pygame.K_LEFT):
                self.inventory_page = max(0, self.inventory_page - 1)
            elif event.key in (pygame.K_PAGEDOWN, pygame.K_RIGHT):
                _, page_count = self._inventory_page_items()
                self.inventory_page = min(page_count - 1, self.inventory_page + 1)
            elif event.key == pygame.K_i:
                self.modal = ""
        elif self.modal == "topup":
            if event.key in (pygame.K_ESCAPE, pygame.K_t, pygame.K_RETURN):
                self.modal = "shop"
        elif self.modal == "menu":
            if event.key == pygame.K_s:
                self.save_game()
                self.notify("Game saved.", GREEN)
            elif event.key == pygame.K_LEFT:
                self._set_music_volume(self.music_volume - MUSIC_VOLUME_STEP)
            elif event.key == pygame.K_RIGHT:
                self._set_music_volume(self.music_volume + MUSIC_VOLUME_STEP)
            elif event.key == pygame.K_c:
                self.modal = "controls"
            elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                self.modal = ""
            elif event.key == pygame.K_q:
                self.save_game()
                self.screen_name, self.modal = "welcome", ""
        elif self.modal == "controls":
            if event.key in (pygame.K_RETURN, pygame.K_c):
                self.modal = "menu"
        elif self.modal:
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                self.modal = ""
        elif event.key == pygame.K_e:
            self.interact()
        elif event.key == pygame.K_SPACE:
            self._attack()
        elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
            self.use_item({pygame.K_1: "health_potion", pygame.K_2: "mana_potion", pygame.K_3: "stamina_potion"}[event.key])
        elif event.key == pygame.K_h:
            self.use_item("health_potion")
        elif event.key == pygame.K_m:
            self.use_item("mana_potion")
        elif event.key == pygame.K_i:
            self.modal = "inventory"
        elif event.key == pygame.K_p:
            self.modal = "attributes"
        elif event.key in (pygame.K_j, pygame.K_k, pygame.K_l):
            skill_key = {pygame.K_j: "j", pygame.K_k: "k", pygame.K_l: "l"}[event.key]
            self._attack(skill_key=skill_key)
        elif event.key == pygame.K_t:
            self.modal = "topup"

    def _cycle_focus(self) -> None:
        fields = {"login": ["identifier", "password"], "register": ["username", "email", "phone", "password"], "recover": ["identifier", "code", "new_password"]}.get(self.screen_name, [])
        if fields:
            self.focused = fields[(fields.index(self.focused)+1) % len(fields)] if self.focused in fields else fields[0]
            self._update_text_input_rect()

    def _mouse_click(self, pos: tuple[int, int]) -> None:
        x, y = pos
        if self.screen_name == "game" and self.modal and self._modal_exit_rect().collidepoint(pos):
            self._close_modal()
            return
        if self.screen_name == "game" and not self.modal:
            if pygame.Rect(955, 714, 205, 32).collidepoint(pos):
                self.modal = "attributes"
                return
            nearest = self.nearest_object()
            if nearest and nearest[1] == "farm":
                index = self._farm_plot_index(nearest[3])
                if self.farm_plots.get(index) is None:
                    for seed_index, seed_id in enumerate(self._available_farm_seeds()):
                        button = self._farm_seed_button(seed_index, len(self._available_farm_seeds()))
                        if button.collidepoint(pos):
                            self._plant_nearby_plot(seed_id)
                            return
        if self.screen_name in {"welcome", "login", "register", "recover"}:
            if self.screen_name == "welcome":
                if pygame.Rect(135, 555, 218, 56).collidepoint(pos):
                    self._set_screen("login", "identifier")
                    self.auth_message = ""
                elif pygame.Rect(375, 555, 240, 56).collidepoint(pos):
                    self.form_fields = {key:"" for key in self.form_fields}
                    self.selected_class = "Warrior"
                    self._set_screen("register", "username")
                    self.auth_message = ""
            elif self.screen_name == "login":
                if pygame.Rect(430, 600, 220, 52).collidepoint(pos):
                    self.submit_login()
                elif pygame.Rect(675, 600, 220, 52).collidepoint(pos):
                    self._set_screen("recover", "identifier")
                    self.auth_message = ""
                else:
                    self._focus_from_pos(pos)
            elif self.screen_name == "register":
                class_rects = [pygame.Rect(340+i*190, 465, 175, 74) for i in range(3)]
                for i, rect in enumerate(class_rects):
                    if rect.collidepoint(pos):
                        self.selected_class = HERO_CLASSES[i]
                if pygame.Rect(520, 590, 250, 52).collidepoint(pos):
                    self.submit_register()
                else:
                    self._focus_from_pos(pos)
            elif self.screen_name == "recover":
                if pygame.Rect(490, 460, 205, 48).collidepoint(pos):
                    self.request_reset()
                elif pygame.Rect(715, 460, 205, 48).collidepoint(pos):
                    self.submit_reset()
                else:
                    self._focus_from_pos(pos)
            return
        if self.modal == "hero_select":
            class_rects = [pygame.Rect(174 + index * 310, 294, 270, 220) for index in range(len(HERO_CLASSES))]
            for hero_class, rect in zip(HERO_CLASSES, class_rects):
                if rect.collidepoint(pos):
                    self._choose_hero_class(hero_class)
                    return
        elif self.modal == "shop":
            if getattr(self, "shop_is_capital", False) and self._capital_craft_rect().collidepoint(pos):
                self.modal = "crafting"
                return
            if self._shop_topup_rect().collidepoint(pos):
                self.modal = "topup"
                return
            page_count = max(1, (len(self.shop_items) + SHOP_PAGE_SIZE - 1) // SHOP_PAGE_SIZE)
            if pygame.Rect(900, 602, 72, 34).collidepoint(pos):
                self.shop_page = max(0, self.shop_page - 1)
                return
            if pygame.Rect(980, 602, 72, 34).collidepoint(pos):
                self.shop_page = min(page_count - 1, self.shop_page + 1)
                return
            for index in range(SHOP_PAGE_SIZE):
                item_rect = pygame.Rect(140, SHOP_ROW_TOP + index * SHOP_ROW_STEP, 1000, SHOP_ROW_HEIGHT)
                if item_rect.collidepoint(pos):
                    self.buy_shop_index(index)
                    return
        elif self.modal == "crafting":
            for index, recipe_id in enumerate(CRAFTING_RECIPES):
                if self._craft_recipe_rect(index).collidepoint(pos):
                    self.craft_item(recipe_id)
                    return
        elif self.modal == "bishop_rewards":
            if pygame.Rect(452, 574, 380, 46).collidepoint(pos) and not self.quest:
                self._accept_bishop_quest()
        elif self.modal == "menu":
            if pygame.Rect(180, 220, 350, 48).collidepoint(pos):
                self.modal = ""
            elif pygame.Rect(180, 282, 350, 48).collidepoint(pos):
                self.modal = "controls"
            elif pygame.Rect(560, 220, 350, 48).collidepoint(pos):
                self.save_game()
                self.notify("Game saved.", GREEN)
            elif pygame.Rect(560, 282, 350, 48).collidepoint(pos):
                self.save_game()
                self.screen_name, self.modal = "welcome", ""
            elif self._music_volume_down_rect().collidepoint(pos):
                self._set_music_volume(self.music_volume - MUSIC_VOLUME_STEP)
            elif self._music_volume_up_rect().collidepoint(pos):
                self._set_music_volume(self.music_volume + MUSIC_VOLUME_STEP)
            elif self._music_volume_slider_rect().collidepoint(pos):
                slider = self._music_volume_slider_rect()
                self._set_music_volume((x - slider.left) / slider.width)
        elif self.modal == "controls":
            if pygame.Rect(866, 600, 120, 38).collidepoint(pos):
                self.modal = "menu"
        elif self.modal == "attributes":
            for index, attribute in enumerate(("agility", "ability", "hp_attribute", "luck", "mp_attribute")):
                row_y = 232 + index * 66
                if pygame.Rect(887, row_y + 9, 72, 36).collidepoint(pos):
                    self.allocate_attribute(attribute)
                    return
        elif self.modal == "inventory":
            for index, (category, _) in enumerate(INVENTORY_FILTERS):
                if pygame.Rect(158 + index * 116, 184, 110, 30).collidepoint(pos):
                    self.inventory_category = category
                    self.inventory_page = 0
                    return
            items, page_count = self._inventory_page_items()
            if pygame.Rect(900, 602, 72, 34).collidepoint(pos):
                self.inventory_page = max(0, self.inventory_page - 1)
                return
            if pygame.Rect(980, 602, 72, 34).collidepoint(pos):
                self.inventory_page = min(page_count - 1, self.inventory_page + 1)
                return
            for index, (item_id, _) in enumerate(items):
                column, row = index % 2, index // 2
                x, y = 180 + column * 470, 220 + row * 42
                if pygame.Rect(x, y, 440, 36).collidepoint(pos):
                    if ITEMS.get(item_id, {}).get("kind") == "consumable":
                        self.use_item(item_id)
                    return
        elif self.modal == "traveler_merchant":
            sellable, page_count = self._traveler_merchant_page_items()
            if pygame.Rect(760, 536, 72, 26).collidepoint(pos):
                self.merchant_page = max(0, self.merchant_page - 1)
                return
            if pygame.Rect(840, 536, 72, 26).collidepoint(pos):
                self.merchant_page = min(page_count - 1, self.merchant_page + 1)
                return
            for index, (item_id, quantity, _) in enumerate(sellable):
                y = 380 + index * 30
                if pygame.Rect(760, y - 2, 84, 24).collidepoint(pos):
                    try:
                        earned = self.sell_traveler_merchant_item(item_id, 1)
                        self.notify(f"Sold 1 {item_id.replace('_', ' ')} for {earned} Gold.", GREEN)
                    except ValueError as error:
                        self.notify(str(error), RED)
                    return
                if quantity > 1 and pygame.Rect(848, y - 2, 72, 24).collidepoint(pos):
                    try:
                        sold = self.sell_traveler_merchant_item(item_id, quantity)
                        self.notify(f"Sold all {quantity} {item_id.replace('_', ' ')} for {sold} Gold.", GREEN)
                    except ValueError as error:
                        self.notify(str(error), RED)
                    return
            if pygame.Rect(954, 260, 150, 32).collidepoint(pos):
                total, sold = self.sell_all_traveler_merchant_items()
                if sold:
                    self.notify(f"Sold {sold} items for {total} Gold.", GREEN)
                else:
                    self.notify("The merchant has no sellable items right now.", MUTED)
                return
        elif self.modal == "topup":
            if self._topup_back_rect().collidepoint(pos):
                self.modal = "shop"
        elif self.modal in {"inventory", "menu"}:
            self.modal = ""

    def _focus_from_pos(self, pos: tuple[int, int]) -> None:
        for key, rect in self.field_rects():
            if rect.collidepoint(pos):
                self.focused = key
                self._update_text_input_rect()
                return

    def field_rects(self):
        if self.screen_name == "login":
            return [("identifier", pygame.Rect(300, 300, 680, 56)), ("password", pygame.Rect(300, 385, 680, 56))]
        if self.screen_name == "register":
            return [("username", pygame.Rect(285, 290, 300, 46)), ("email", pygame.Rect(610, 290, 300, 46)), ("phone", pygame.Rect(285, 360, 300, 46)), ("password", pygame.Rect(610, 360, 300, 46))]
        if self.screen_name == "recover":
            return [("identifier", pygame.Rect(285, 300, 675, 46)), ("code", pygame.Rect(285, 370, 300, 46)), ("new_password", pygame.Rect(600, 370, 360, 46))]
        return []

    def buy_shop_index(self, index: int) -> None:
        item_index = self.shop_page * SHOP_PAGE_SIZE + index
        if index < 0 or item_index >= len(self.shop_items):
            return
        try:
            self.notify(purchase(self.hero, self.shop_items[item_index]), GREEN)
            self.save_game()
        except ShopError as error:
            self.notify(str(error), RED)

    def _can_craft(self, recipe_id: str) -> bool:
        recipe = CRAFTING_RECIPES[recipe_id]
        if recipe_id == "eternity_potion" and self.hero.eternity_used:
            return False
        return all(
            self.hero.inventory.get(item_id, 0) >= quantity
            for item_id, quantity in recipe["ingredients"].items()
        )

    def craft_item(self, recipe_id: str) -> bool:
        recipe = CRAFTING_RECIPES.get(recipe_id)
        if recipe is None:
            self.notify("That recipe is not available.", RED)
            return False
        if recipe_id == "eternity_potion" and self.hero.eternity_used:
            self.notify("You have already used the Eternity Potion.", RED)
            return False
        missing = [
            f"{quantity:,} {ITEMS[item_id]['name']}"
            for item_id, quantity in recipe["ingredients"].items()
            if self.hero.inventory.get(item_id, 0) < quantity
        ]
        if missing:
            self.notify("Missing crafting materials: " + ", ".join(missing), RED)
            return False
        for item_id, quantity in recipe["ingredients"].items():
            if not self.hero.remove_item(item_id, quantity):
                raise RuntimeError(f"Crafting materials changed while crafting {recipe_id}.")
        result = recipe["result"]
        self.hero.add_item(result)
        self.save_game()
        self.notify(f"Crafted {ITEMS[result]['name']}.", GREEN)
        return True

    def allocate_attribute(self, attribute: str) -> None:
        try:
            self.hero.allocate_attribute(attribute)
            self.notify(f"Improved {attribute.replace('_attribute', '').replace('_', ' ').title()}.", GREEN)
            self.save_game()
        except ValueError as error:
            self.notify(str(error), RED)

    def _traveler_merchant_buy_price(self, item_id: str) -> int:
        if (
            item_id in FARM_SEEDS
            or item_id.endswith("_seed")
            or ITEMS.get(item_id, {}).get("kind") == "seed"
            or self._inventory_category(item_id) in {"weapons", "potions", "ability"}
        ):
            return 0
        listed_price = TRAVELER_MERCHANT_BUY_PRICES.get(item_id)
        if listed_price is not None:
            return int(listed_price)
        item = ITEMS.get(item_id, {})
        token_price = int(item.get("tokens", 0))
        if token_price:
            return token_price * 50
        gold_price = int(item.get("gold", 0))
        if gold_price:
            return max(1, gold_price // 2)
        return 1

    def _traveler_merchant_sellable_items(self) -> list[tuple[str, int, int]]:
        if not getattr(self, "hero", None):
            return []
        sellable: list[tuple[str, int, int]] = []
        for item_id, quantity in self._pack_items().items():
            price = self._traveler_merchant_buy_price(item_id)
            if price > 0 and quantity > 0:
                sellable.append((item_id, quantity, price))
        sellable.sort(key=lambda item: ITEMS.get(item[0], {}).get("name", item[0].replace("_", " ")).casefold())
        return sellable

    def _traveler_merchant_page_items(self) -> tuple[list[tuple[str, int, int]], int]:
        items = self._traveler_merchant_sellable_items()
        page_count = max(1, (len(items) + TRAVELER_MERCHANT_PAGE_SIZE - 1) // TRAVELER_MERCHANT_PAGE_SIZE)
        self.merchant_page = max(0, min(getattr(self, "merchant_page", 0), page_count - 1))
        start = self.merchant_page * TRAVELER_MERCHANT_PAGE_SIZE
        return items[start:start + TRAVELER_MERCHANT_PAGE_SIZE], page_count

    def _remove_traveler_merchant_item(self, item_id: str, quantity: int) -> None:
        inventory_quantity = self.hero.inventory.get(item_id, 0)
        if inventory_quantity:
            self.hero.remove_item(item_id, min(quantity, inventory_quantity))
        if inventory_quantity <= quantity:
            if item_id in self.hero.owned_weapons:
                self.hero.owned_weapons.remove(item_id)
            for slot in ("weapon", "armor", "ring"):
                if self.hero.equipment.get(slot) == item_id:
                    self.hero.equipment[slot] = (
                        next(iter(self.hero.owned_weapons), "") if slot == "weapon" else ""
                    )
            if item_id == "capital_pass":
                self.hero.capital_pass = False

    def sell_traveler_merchant_item(self, item_id: str, quantity: int = 1) -> int:
        if quantity < 1:
            raise ValueError("Sell quantity must be positive.")
        if not getattr(self, "hero", None):
            raise ValueError("No hero is available to sell to the traveler merchant.")
        if self._traveler_merchant_buy_price(item_id) <= 0:
            raise ValueError("The traveler merchant does not buy that item.")
        if self._pack_items().get(item_id, 0) < quantity:
            raise ValueError("You do not have enough of that item to sell.")
        price = self._traveler_merchant_buy_price(item_id) * quantity
        self.hero.gold += price
        self._remove_traveler_merchant_item(item_id, quantity)
        self.save_game()
        return price

    def sell_all_traveler_merchant_items(self) -> tuple[int, int]:
        if not getattr(self, "hero", None):
            return 0, 0
        total = 0
        sold = 0
        for item_id, quantity, price in self._traveler_merchant_sellable_items():
            if quantity <= 0:
                continue
            total += price * quantity
            sold += quantity
            self._remove_traveler_merchant_item(item_id, quantity)
        self.hero.gold += total
        if sold:
            self.save_game()
        return total, sold

    def draw(self) -> None:
        self.screen.fill(INK)
        if self.screen_name == "welcome":
            self._draw_welcome()
        elif self.screen_name == "login":
            self._draw_form("login")
        elif self.screen_name == "register":
            self._draw_form("register")
        elif self.screen_name == "recover":
            self._draw_form("recover")
        else:
            self._draw_game()
        pygame.display.flip()

    def _draw_welcome(self) -> None:
        self._draw_auth_image_background()
        self._draw_auth_panels(105, 120, 615, 230, translucent=True)
        self.screen.blit(self.title_font.render("GREAT OAK", True, GOLD), (132, 155))
        self.screen.blit(self.heading_font.render("MEDIEVAL REALMS", True, PAPER), (139, 210))
        self.screen.blit(self.body_font.render("A road unwinds beneath ancient branches.", True, MUTED), (139, 257))
        pygame.draw.line(self.screen, GOLD, (140, 305), (585, 305), 2)
        self._draw_auth_panels(translucent=True)
        self._button((135, 555, 218, 56), "SIGN IN", selected=True)
        self._button((375, 555, 240, 56), "CREATE HERO")
        self.screen.blit(self.small_font.render("  /  THREE HERO CLASSES  /  A LIVING COUNTY", True, MUTED), (142, 638))

    def _draw_auth_image_background(self) -> None:
        self.screen.blit(_load_auth_background(), (0, 0))

    def _draw_auth_panels(
        self,
        x: int = 118,
        y: int = 344,
        w: int = 535,
        h: int = 352,
        *,
        translucent: bool = False,
    ) -> None:
        panel = pygame.Rect(x, y, w, h)
        inner = pygame.Rect(x + 18, y + 18, w - 36, h - 36)
        if translucent:
            overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
            pygame.draw.rect(overlay, (31, 43, 41, 205), overlay.get_rect(), border_radius=14)
            pygame.draw.rect(overlay, (67, 82, 79, 230), overlay.get_rect(), 1, border_radius=14)
            pygame.draw.rect(
                overlay,
                (21, 31, 31, 165),
                pygame.Rect(18, 18, w - 36, h - 36),
                border_radius=10,
            )
            self.screen.blit(overlay, panel.topleft)
            return
        pygame.draw.rect(self.screen, (31, 43, 41), panel, border_radius=14)
        pygame.draw.rect(self.screen, (67, 82, 79), panel, 1, border_radius=14)
        pygame.draw.rect(self.screen, (21, 31, 31), inner, border_radius=10)

    def _draw_form(self, form: str) -> None:
        self._draw_auth_image_background()
        self._draw_auth_panels(175, 150, 930, 540, translucent=True)

        if form == "login":
            self.screen.blit(self.heading_font.render("SIGN IN TO GREAT OAK", True, GOLD), (255, 190))
            self.screen.blit(self.body_font.render("Continue your journey through the county and frontier.", True, MUTED), (255, 230))
            self._draw_field("identifier", "Email or Username", 300, 300, 680, 56)
            self._draw_field("password", "Password", 300, 385, 680, 56, secret=True)
            self._button((300, 485, 300, 56), "ENTER THE REALM", selected=True)
            self._button((620, 485, 360, 56), "FORGOT PASSWORD")
        elif form == "register":
            self.screen.blit(self.heading_font.render("CREATE YOUR HERO", True, GOLD), (255, 190))
            self.screen.blit(self.body_font.render("Choose a name and begin your tale.", True, MUTED), (255, 230))
            self._draw_field("username", "Username", 285, 290, 300, 46)
            self._draw_field("email", "Email", 610, 290, 300, 46)
            self._draw_field("phone", "Phone", 285, 360, 300, 46)
            self._draw_field("password", "Password", 610, 360, 300, 46, secret=True)
            self.screen.blit(self.small_font.render("CHOOSE YOUR PATH  ·  1 / 2 / 3", True, MUTED), (300, 430))
            for i, (name, desc) in enumerate((("Warrior", "Steel"), ("Mage", "Aether"), ("Marksman", "Range"))):
                rect = pygame.Rect(285 + i * 200, 455, 175, 74)
                pygame.draw.rect(self.screen, (58, 77, 64) if name == self.selected_class else PANEL_LIGHT, rect, border_radius=5)
                pygame.draw.rect(self.screen, GOLD if name == self.selected_class else (83, 97, 85), rect, 2, border_radius=5)
                self.screen.blit(self.body_font.render(name, True, PAPER), (rect.x + 12, rect.y + 12))
                self.screen.blit(self.small_font.render(desc, True, MUTED), (rect.x + 12, rect.y + 42))
            self._button((415, 560, 450, 58), "BEGIN ADVENTURE", selected=True)
        else:
            self.screen.blit(self.heading_font.render("RECOVER ACCOUNT", True, GOLD), (255, 190))
            self.screen.blit(self.body_font.render("Reset access with your familiar details.", True, MUTED), (255, 230))
            self._draw_field("identifier", "Username, Email, or Phone", 285, 300, 675, 46)
            self._draw_field("code", "6-digit code", 285, 370, 300, 46)
            self._draw_field("new_password", "New password", 600, 370, 360, 46, secret=True)
            self._button((285, 450, 300, 48), "SEND CODE")
            self._button((610, 450, 350, 48), "RESET PASSWORD", selected=True)
            self.screen.blit(self.small_font.render("Codes expire after 10 minutes. Delivery needs SMTP or Twilio setup.", True, MUTED), (285, 520))

        if self.auth_message:
            self._fit_text(self.auth_message, self.body_font, self.auth_message_color, pygame.Rect(255, 650, 770, 30))
        self._fit_text("TAB moves between fields  ·  ENTER submits  ·  ESC returns", self.small_font, MUTED, pygame.Rect(220, 690, 840, 24))

    def _draw_field(self, key, label, x, y, w, h, secret=False) -> None:
        self.screen.blit(self.tiny_font.render(label.upper(), True, GOLD), (x,y-18))
        rect = pygame.Rect(x,y,w,h)
        pygame.draw.rect(self.screen, (36,48,47), rect, border_radius=4)
        pygame.draw.rect(self.screen, GOLD if self.focused == key else (75,91,81), rect, 2, border_radius=4)
        value = self.form_fields[key]
        text = "•"*len(value) if secret else value
        self._fit_text(text or "Type here...", self.body_font, PAPER if value else MUTED, pygame.Rect(rect.x + 12, rect.y + 8, rect.width - 24, rect.height - 16))

    def _fit_text(self, text, font, color, rect):
        image = font.render(str(text), True, color)
        if not isinstance(image, pygame.Surface):
            self.screen.blit(image, rect.topleft)
            return
        if image.get_width() > rect.width or image.get_height() > rect.height:
            scale = min(rect.width / max(1, image.get_width()), rect.height / max(1, image.get_height()))
            size = (max(1, int(image.get_width() * scale)), max(1, int(image.get_height() * scale)))
            image = pygame.transform.smoothscale(image, size)
        self.screen.blit(image, image.get_rect(midleft=rect.midleft))

    def _modal_panel_rect(self) -> pygame.Rect:
        if self.modal == "attributes":
            return pygame.Rect(280,142,720,520)
        if self.modal == "controls":
            return pygame.Rect(260,134,760,532)
        return pygame.Rect(118,126,1045,570)

    def _modal_exit_rect(self) -> pygame.Rect:
        panel = self._modal_panel_rect()
        return pygame.Rect(panel.right - 54, panel.top + 14, 38, 38)

    def _music_volume_down_rect(self) -> pygame.Rect:
        return pygame.Rect(400, 344, 44, 38)

    def _music_volume_slider_rect(self) -> pygame.Rect:
        return pygame.Rect(460, 360, 240, 12)

    def _music_volume_up_rect(self) -> pygame.Rect:
        return pygame.Rect(716, 344, 44, 38)

    def _capital_craft_rect(self) -> pygame.Rect:
        topup_button = self._shop_topup_rect()
        return pygame.Rect(topup_button.left - 126, topup_button.y, 114, topup_button.height)

    def _shop_topup_rect(self) -> pygame.Rect:
        exit_button = self._modal_exit_rect()
        return pygame.Rect(exit_button.left - 172, self._modal_panel_rect().top + 18, 160, 34)

    def _craft_recipe_rect(self, index: int) -> pygame.Rect:
        return pygame.Rect(1000, 249 + index * 118, 120, 38)

    def _topup_back_rect(self) -> pygame.Rect:
        panel = self._modal_panel_rect()
        return pygame.Rect(panel.right - 204, panel.bottom - 56, 150, 34)

    def _close_modal(self) -> None:
        if self.modal == "controls":
            self.modal = "menu"
        elif self.modal in {"topup", "crafting"}:
            self.modal = "shop"
        else:
            self.modal = ""
            self.save_game()

    def _button(self, rect, label, selected=False):
        box = pygame.Rect(rect)
        shadow = box.move(4, 5)
        pygame.draw.rect(self.screen, (12, 18, 18), shadow, border_radius=8)
        fill = (140, 111, 79) if selected else (61, 74, 70)
        pygame.draw.rect(self.screen, fill, box, border_radius=8)
        pygame.draw.rect(self.screen, (203, 180, 118) if selected else (101, 117, 104), box, 1, border_radius=8)
        inner = box.inflate(-6, -6)
        pygame.draw.rect(self.screen, (88, 100, 84) if not selected else (164, 136, 89), inner, border_radius=6)
        self._fit_text(label, self.small_font, PAPER, box.inflate(-14, -8))

    def _draw_game(self) -> None:
        zone = ZONES[self.zone_key]
        draw_landscape(self.screen, zone.biome, VIEW_W, TOP, VIEW_H, self.tick)
        self._draw_gates(zone)
        self._draw_objects()
        self._draw_mobs()
        draw_arrow_projectiles(self.screen, getattr(self, "projectiles", []))
        keys = pygame.key.get_pressed()
        moving_up = keys[pygame.K_w] or keys[pygame.K_UP]
        moving_down = keys[pygame.K_s] or keys[pygame.K_DOWN]
        moving_left = keys[pygame.K_a] or keys[pygame.K_LEFT]
        moving_right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
        is_moving = not self.modal and (moving_up or moving_down or moving_left or moving_right)
        draw_hero(
            self.screen,
            self.hero,
            self.player_x,
            self.player_y,
            self.tick,
            is_moving,
            self.facing,
            self.attack_cooldown > 0,
            self.player_direction,
            self.mage_basic_attacking,
            self.mage_skill_attacking,
        )
        self._draw_player_hit_effect()
        self._draw_topbar(zone)
        self._draw_sidebar(zone)
        self._draw_footer()
        if self.modal:
            self._draw_modal()
        if self.toast and self.tick < self.toast_until:
            rect = pygame.Rect(190, 107, 560, 42)
            pygame.draw.rect(self.screen, (30,41,39), rect, border_radius=5)
            self._fit_text(self.toast, self.small_font, getattr(self,"toast_color",GOLD), pygame.Rect(rect.x + 14, rect.y + 8, rect.width - 28, rect.height - 16))

    def _draw_gates(self, zone) -> None:
        for gate in zone.exits:
            if gate.portal:
                continue
            if gate.side == "north":
                rect = pygame.Rect(VIEW_W//2-58, TOP+5, 116, 32)
            elif gate.side == "south":
                rect = pygame.Rect(VIEW_W//2-58, BOTTOM-35, 116, 30)
            elif gate.side == "east":
                rect = pygame.Rect(VIEW_W-118, TOP+VIEW_H//2-18, 112, 36)
            elif gate.side == "west":
                rect = pygame.Rect(5, TOP+VIEW_H//2-18, 112, 36)
            else:
                rect = pygame.Rect(30, BOTTOM-58, 145, 27)
            pygame.draw.rect(self.screen, (34,43,38), rect, border_radius=4)
            self._fit_text(gate.label.upper(), self.tiny_font, GOLD, rect.inflate(-8, -6))

    def _draw_objects(self) -> None:
        objects = self._objects_in_zone()
        for kind, label, x, y in objects:
            if kind.startswith("portal"):
                if self.zone_key not in {"capital", "church"}:
                    pulse = 5 + int((math.sin(self.tick*3)+1)*5)
                    pygame.draw.ellipse(self.screen, (48,67,63), (x-31-pulse,y-39-pulse,62+pulse*2,82+pulse*2), 2)
                    pygame.draw.ellipse(self.screen, (94,173,160), (x-28,y-37,56,76), 3)
                    if self.zone_key != "village":
                        draw_npc(self.screen,x,y,self.tick,(102,124,136))
            elif kind == "farm":
                index = self._farm_plot_index(x)
                planted = self.farm_plots.get(index)
                if planted is not None:
                    planted_at, seed_id = self._farm_plot_details(planted)
                    grown = time.time()-planted_at >= CROP_GROWTH_SECONDS
                    crop = FARM_SEEDS.get(seed_id, FARM_SEEDS["seed"])["crop"]
                    image = _load_farm_crop_image(crop, grown)
                    if image:
                        self.screen.blit(image, image.get_rect(midbottom=(x, y + FARM_CROP_BASE_OFFSET)))
                    else:
                        color=(116,184,98) if grown else (99,143,82)
                        pygame.draw.line(self.screen,color,(x,y-8),(x,y-35 if grown else y-24),4)
                        pygame.draw.circle(self.screen,color,(x-9,y-27),7)
                        pygame.draw.circle(self.screen,color,(x+9,y-30),7)
            elif kind == "fish":
                pygame.draw.circle(self.screen,(80,154,173),(x,y),13,2)
                pygame.draw.line(self.screen,(222,211,171),(x,y-17),(x+13,y-36),2)
            elif kind == "livestock":
                if self.zone_key == "village":
                    draw_npc(self.screen, x, y, self.tick, (176, 143, 96))
                if self.zone_key == "farm":
                    tag = self.small_font.render(label, True, PAPER)
                    box = pygame.Rect(x-tag.get_width()//2-5, y+18, tag.get_width()+10, 19)
                    pygame.draw.rect(self.screen, (30,39,36), box, border_radius=3)
                    self.screen.blit(tag, (box.x+5, box.y+1))
                    continue
            else:
                color = (154,174,147) if kind in {"quest","assistant"} else (182,147,105)
                if "Guard" in label:
                    color=(108,139,153)
                if "King" in label:
                    color=(172,139,71)
                draw_named_npc(self.screen, x, y, self.tick, label, self.zone_key, color)
            if self.zone_key == "farm" and kind == "farm":
                continue
            if self.zone_key == "village":
                text = label.upper()
                tag = self.small_font.render(text, True, PAPER)
                text_x = x-tag.get_width()//2
                text_y = y+10
                shadow = self.small_font.render(text, True, (28,35,31))
                self.screen.blit(shadow,(text_x+1,text_y+1))
                self.screen.blit(tag,(text_x,text_y))
            else:
                tag = self.small_font.render(label, True, PAPER)
                box = pygame.Rect(x-tag.get_width()//2-5,y+18,tag.get_width()+10,19)
                pygame.draw.rect(self.screen,(30,39,36),box,border_radius=3)
                self.screen.blit(tag,(box.x+5,box.y+1))

    def _draw_mobs(self) -> None:
        for mob in self.mobs:
            draw_mob(self.screen,mob,self.tick)
            label=self.tiny_font.render(f"Lv {mob.level} {mob.name}",True,PAPER)
            label_offset = 110 if mob.name == "Dragon" else 48
            self.screen.blit(label,label.get_rect(center=(mob.x,mob.y-label_offset)))

    def _draw_player_hit_effect(self) -> None:
        if self.player_hit_timer <= 0:
            return
        return

    def _draw_topbar(self, zone) -> None:
        pygame.draw.rect(self.screen,(24,32,32),(0,0,WIDTH,TOP))
        pygame.draw.line(self.screen,(108,112,82),(0,TOP-2),(WIDTH,TOP-2),2)
        self.screen.blit(self.heading_font.render("GREAT OAK",True,GOLD),(26,19))
        self._fit_text(zone.name.upper(),self.small_font,PAPER,pygame.Rect(245,18,300,28))
        self._fit_text(zone.subtitle,self.tiny_font,MUTED,pygame.Rect(245,48,490,24))
        self._fit_text(f"{self.hero.hero_class.upper()}   ·   LEVEL {self.hero.level}",self.small_font,PAPER,pygame.Rect(765,18,255,28))
        self._fit_text(f"{self.hero.gold:,} G     {self.hero.tokens} T",self.small_font,GOLD,pygame.Rect(1045,18,215,28))

    def _bar(self, x, y, w, label, value, maximum, color):
        self.screen.blit(self.tiny_font.render(label,True,MUTED),(x,y))
        pygame.draw.rect(self.screen,(52,57,52),(x,y+17,w,9),border_radius=4)
        fill=int(w*max(0,value)/max(1,maximum))
        if fill:
            pygame.draw.rect(self.screen,color,(x,y+17,fill,9),border_radius=4)
        self.screen.blit(self.tiny_font.render(f"{value}/{maximum}",True,PAPER),(x+w+8,y+1))

    def _draw_sidebar(self, zone) -> None:
        pygame.draw.rect(self.screen,(27,36,36),(VIEW_W,TOP,WIDTH-VIEW_W,BOTTOM-TOP))
        pygame.draw.line(self.screen,(74,87,75),(VIEW_W,TOP),(VIEW_W,BOTTOM),2)
        x=955
        self.screen.blit(self.heading_font.render("HERO",True,GOLD),(x,112))
        self.screen.blit(self.small_font.render(f"{self.hero.username}  ·  {self.hero.hero_class}",True,PAPER),(x,146))
        self._bar(x,177,205,"1 HEALTH",self.hero.hp,self.hero.max_hp,(194,88,74))
        self._bar(x,217,205,"2 MANA",self.hero.mp,self.hero.max_mp,(83,143,184))
        if self.hero.max_stamina:
            self._bar(x,257,205,"3 STAMINA",self.hero.stamina,self.hero.max_stamina,(198,169,84))
        xp_width=205
        self.screen.blit(self.tiny_font.render(f"EXPERIENCE   {self.hero.experience}/{self.hero.xp_to_next}",True,MUTED),(x,298))
        pygame.draw.rect(self.screen,(52,57,52),(x,319,xp_width,7),border_radius=4)
        pygame.draw.rect(self.screen,GOLD,(x,319,int(xp_width*self.hero.experience/self.hero.xp_to_next),7),border_radius=4)
        self.screen.blit(self.small_font.render(f"ATK {self.hero.attack}     DEF {self.hero.defense}",True,PAPER),(x,342))
        self._fit_text(f"ATTRIBUTE POINTS  {self.hero.attribute_points}",self.small_font,GOLD,pygame.Rect(x,366,205,20))
        self.screen.blit(self.heading_font.render("ACTIVE QUEST",True,GOLD),(x,388))
        if self.quest:
            self._fit_text(self.quest.title,self.small_font,PAPER,pygame.Rect(x,420,285,24))
            self._wrap(self.quest.description, self.small_font, PAPER, pygame.Rect(x,451,286,62))
            self.screen.blit(self.small_font.render(f"{self.quest.progress} / {self.quest.required}",True,GREEN if self.quest.complete else GOLD),(x,516))
            reward = f"Reward  {self.quest.gold_reward} Gold  ·  {self.quest.xp_reward} XP"
            if self.quest.item_reward and self.quest.item_reward_count:
                reward += f"  ·  +{self.quest.item_reward_count} {self.quest.item_reward.replace('_', ' ')}"
            self._fit_text(reward,self.tiny_font,MUTED,pygame.Rect(x,537,285,20))
        else:
            self._wrap("Speak with the Farmer, Guild Master, or County Reeve to accept a mission.",self.small_font,MUTED,pygame.Rect(x,428,270,83))
        self.screen.blit(self.heading_font.render("PACK",True,GOLD),(x,570))
        pack=[]
        for item, qty in list(self.hero.inventory.items())[:5]:
            pack.append(f"{item.replace('_',' ').title()}  ×{qty}")
        if not pack:
            pack=["Nothing carried"]
        for i,line in enumerate(pack):
            self._fit_text(line,self.tiny_font,PAPER if i<3 else MUTED,pygame.Rect(x,601+i*17,285,18))
        equipped = f"Equipped  {self.hero.equipment.get('weapon','').replace('_',' ').title() or 'None'}"
        self._fit_text(equipped,self.tiny_font,GOLD,pygame.Rect(x,688,285,18))
        self._button((955,714,205,32),"ATTRIBUTES  P",selected=self.hero.attribute_points > 0)

    def _draw_footer(self) -> None:
        pygame.draw.rect(self.screen,(24,32,32),(0,BOTTOM,WIDTH,HEIGHT-BOTTOM))
        pygame.draw.line(self.screen,(74,87,75),(0,BOTTOM),(WIDTH,BOTTOM),1)
        nearest=self.nearest_object()
        respawn_remaining = max(0, math.ceil(getattr(self, "dragon_respawn_at", 0.0) - time.time()))
        dragon_waiting = self.zone_key == "nether" and respawn_remaining > 0 and not any(mob.alive for mob in self.mobs)
        timer_text = ""
        if dragon_waiting:
            minutes, seconds = divmod(respawn_remaining, 60)
            timer_text = f"DRAGON RETURNS IN {minutes}:{seconds:02d}"
        if nearest and not self.modal:
            if nearest[1] == "farm":
                index = self._farm_plot_index(nearest[3])
                planted = self.farm_plots.get(index)
                if planted is None:
                    available = self._available_farm_seeds()
                    prompt = "CHOOSE A SEED TO PLANT" if available else "NEED SEEDS  ·  VISIT SHOPKEEPER"
                    for seed_index, seed_id in enumerate(available):
                        button = self._farm_seed_button(seed_index, len(available))
                        pygame.draw.rect(self.screen, (68, 111, 76), button, border_radius=4)
                        pygame.draw.rect(self.screen, (130, 151, 116), button, 1, border_radius=4)
                        seed_label = FARM_SEEDS[seed_id]["label"]
                        button_label = f"{seed_label}  x{self.hero.inventory[seed_id]}"
                        self._fit_text(button_label, self.small_font, PAPER, button.inflate(-8, -6))
                elif time.time() - self._farm_plot_details(planted)[0] >= CROP_GROWTH_SECONDS:
                    prompt = f"E  HARVEST  ·  {nearest[2]}"
                else:
                    planted_at, seed_id = self._farm_plot_details(planted)
                    remaining = max(1, int(CROP_GROWTH_SECONDS - (time.time() - planted_at)))
                    minutes, seconds = divmod(remaining, 60)
                    wait = f"{minutes}m {seconds}s" if minutes else f"{seconds}s"
                    prompt = f"{nearest[2]}  GROWING  ·  {wait} LEFT"
            else:
                prompt=f"E  {nearest[2]}"
                if timer_text:
                    prompt += f"  ·  {timer_text}"
        elif timer_text:
            prompt = timer_text
        elif self.zone_key in BESTIARY:
            if self.hero.hero_class == "Mage":
                prompt = "SPACE  Basic attack     J / K / L  Spells" if _has_advanced_class_weapon(self.hero) else "SPACE  Basic attack"
            elif self.hero.hero_class == "Marksman":
                prompt = "SPACE  Bow attack     J / K / L  Bow skills" if _has_advanced_class_weapon(self.hero) else "SPACE  Basic bow attack"
            else:
                prompt="SPACE  Strike     J / K / L  Skills"
        else:
            prompt="WASD  Walk     SPACE  Attack     E  Interact"
        self._fit_text(prompt,self.body_font,GOLD,pygame.Rect(25,BOTTOM+14,1080,30))
        skill_hints = []
        if self.hero.hero_class in STARTER_CLASS_WEAPONS and not _has_advanced_class_weapon(self.hero):
            weapon_type = "staff" if self.hero.hero_class == "Mage" else "bow"
            skill_hints.append(f"UPGRADE YOUR {weapon_type.upper()} TO UNLOCK J / K / L")
        else:
            for key, skill in HERO_SKILLS[self.hero.hero_class].items():
                resource = "MP" if skill["resource"] == "mp" else "STA"
                skill_hints.append(f"{key.upper()} {skill['name']} {skill['cost']} {resource}")
        self._fit_text("  ·  ".join(skill_hints),self.tiny_font,MUTED,pygame.Rect(25,BOTTOM+45,1040,20))
        controls_text = "1 health  ·  2 mana  ·  3 stamina  ·  SHIFT sprint  ·  I pack  ·  P attributes  ·  T tokens  ·  ESC menu  ·  F11 window"
        self._fit_text(controls_text,self.tiny_font,MUTED,pygame.Rect(25,BOTTOM+67,1065,20))
        self.screen.blit(self.small_font.render("AUTO-SAVED",True,(119,157,123)),(1110,BOTTOM+30))

    def _draw_modal(self) -> None:
        shade=pygame.Surface((WIDTH,HEIGHT),pygame.SRCALPHA)
        shade.fill((12,18,18,184))
        self.screen.blit(shade,(0,0))
        panel = self._modal_panel_rect()
        pygame.draw.rect(self.screen,(22,30,30),panel,border_radius=12)
        pygame.draw.rect(self.screen,(107,92,65),panel,1,border_radius=12)
        inner=pygame.Rect(panel.x+18,panel.y+18,panel.width-36,panel.height-36)
        pygame.draw.rect(self.screen,(33,43,41),inner,border_radius=8)
        self._button(self._modal_exit_rect(),"X")

        if self.modal=="hero_select":
            self.screen.blit(self.heading_font.render("CHOOSE YOUR HERO",True,GOLD),(158,148))
            self.screen.blit(self.small_font.render("Each class keeps its own level and progress. ESC / ENTER continues your last hero.",True,MUTED),(158,184))
            class_details = {
                "Warrior": "Close combat and resilience",
                "Mage": "Mana-powered ranged spells",
                "Marksman": "Precise ranged strikes",
            }
            for index, hero_class in enumerate(HERO_CLASSES):
                rect = pygame.Rect(174 + index * 310, 294, 270, 220)
                selected = hero_class == self.hero.hero_class
                card = pygame.Rect(rect.x, rect.y, rect.width, rect.height)
                pygame.draw.rect(self.screen,(42,55,51),card,border_radius=8)
                pygame.draw.rect(self.screen,GOLD if selected else (83,97,85),card,2,border_radius=8)
                self.screen.blit(self.heading_font.render(hero_class,True,PAPER),(rect.x+20,rect.y+24))
                self._fit_text(class_details[hero_class],self.small_font,MUTED,pygame.Rect(rect.x+20,rect.y+68,rect.width-40,24))
                profile = getattr(self, "character_saves", {}).get(hero_class)
                profile_hero = Hero.from_dict(profile["hero"]) if profile else Hero(self.hero.username, hero_class)
                self._fit_text(
                    f"LEVEL {profile_hero.level}  ·  {profile_hero.experience}/{profile_hero.xp_to_next} XP",
                    self.small_font,
                    GOLD,
                    pygame.Rect(rect.x+20,rect.y+100,rect.width-40,24),
                )
                self._button((rect.x+20,rect.y+145,rect.width-40,44),"CURRENT CLASS" if selected else "CHOOSE CLASS",selected=selected)
            self.screen.blit(self.small_font.render("Press 1, 2, or 3 to choose a class.",True,MUTED),(158,560))
        elif self.modal=="attributes":
            self.screen.blit(self.heading_font.render("ATTRIBUTE TRAINING",True,GOLD),(316,164))
            self.screen.blit(self.small_font.render(f"Available points: {self.hero.attribute_points}  ·  Earn one every 5 levels",True,PAPER),(316,198))
            attributes = (
                ("agility", "Agility", "Movement speed +3% per point"),
                ("ability", "Ability Skills", "Skill and spell damage +5% per point"),
                ("hp_attribute", "HP", "+20 maximum health per point"),
                ("luck", "Luck", "+5% monster item-drop chance per point"),
                ("mp_attribute", "MP", "+15 maximum mana per point"),
            )
            for index, (attribute, label, detail) in enumerate(attributes):
                y = 232 + index * 66
                card = pygame.Rect(310,y,660,54)
                pygame.draw.rect(self.screen,(38,49,47),card,border_radius=6)
                pygame.draw.rect(self.screen,(83,97,85),card,1,border_radius=6)
                level = getattr(self.hero, attribute)
                self.screen.blit(self.small_font.render(f"{label}  ·  {level}",True,PAPER),(326,y+5))
                self.screen.blit(self.tiny_font.render(detail,True,MUTED),(326,y+29))
                self._button((887,y+9,72,36),f"{index+1}  +",selected=self.hero.attribute_points > 0)
            self._fit_text("Choose an attribute with 1–5 or click +.  ESC closes.",self.small_font,MUTED,pygame.Rect(316,576,650,24))
        elif self.modal=="controls":
            self.screen.blit(self.heading_font.render("CONTROLS MANUAL",True,GOLD),(296,156))
            self.screen.blit(self.small_font.render("Quick guide to movement, combat, and the on-screen buttons.",True,MUTED),(296,190))
            left_panel = pygame.Rect(284,220,340,330)
            right_panel = pygame.Rect(640,220,356,330)
            for control_panel in (left_panel,right_panel):
                pygame.draw.rect(self.screen,(38,49,47),control_panel,border_radius=8)
                pygame.draw.rect(self.screen,(83,97,85),control_panel,1,border_radius=8)
            self.screen.blit(self.small_font.render("MOVEMENT & WORLD",True,GOLD),(302,236))
            movement_controls = (
                ("WASD / ARROWS", "Move around the world"),
                ("SHIFT", "Sprint"),
                ("E", "Interact with a nearby person or object"),
                ("LEFT CLICK", "Use buttons and select shop or pack items"),
                ("RIGHT CLICK", "Plant the first seed in a nearby plot"),
            )
            for index,(key,description) in enumerate(movement_controls):
                y = 270 + index * 48
                self.screen.blit(self.tiny_font.render(key,True,PAPER),(302,y))
                self._fit_text(description,self.tiny_font,MUTED,pygame.Rect(302,y+16,304,22))
            self.screen.blit(self.small_font.render("COMBAT & MENUS",True,GOLD),(658,236))
            game_controls = (
                ("SPACE", "Basic attack with your equipped weapon"),
                ("J / K / L", "Mage and Marksman skills need an upgraded class weapon"),
                ("1 / 2 / 3", "Use Health / Mana / Stamina potions"),
                ("I / P", "Open pack / attribute training"),
                ("T", "Show Token top-up information"),
                ("ESC", "Pause or return to the previous menu"),
                ("F11", "Toggle windowed / fullscreen"),
            )
            for index,(key,description) in enumerate(game_controls):
                y = 270 + index * 39
                self.screen.blit(self.tiny_font.render(key,True,PAPER),(658,y))
                self._fit_text(description,self.tiny_font,MUTED,pygame.Rect(755,y,226,28))
            self._fit_text("In shops and menus, click the labeled buttons; use their displayed number keys when available.",self.tiny_font,MUTED,pygame.Rect(296,566,560,28))
            self._button((866,600,120,38),"BACK")
        elif self.modal=="shop":
            self.screen.blit(self.heading_font.render("MERCHANT'S COUNTER",True,GOLD),(154,148))
            self.screen.blit(self.small_font.render(f"Purse  {self.hero.gold:,} Gold   ·   {self.hero.tokens} Tokens",True,PAPER),(154,184))
            capital_shop = getattr(self, "shop_is_capital", False)
            item_name_x = 208 if capital_shop else 160
            if capital_shop:
                self._button(self._capital_craft_rect(),"CRAFT  C")
            self._button(self._shop_topup_rect(),"TOKEN TOP-UP  T")
            for label, x in (("ITEM",item_name_x),("TYPE & STATS",390),("PRICE",900),("BUY",1050)):
                self.screen.blit(self.tiny_font.render(label,True,MUTED),(x,204))
            page_count = max(1, (len(self.shop_items) + SHOP_PAGE_SIZE - 1) // SHOP_PAGE_SIZE)
            page_start = self.shop_page * SHOP_PAGE_SIZE
            for index,item_id in enumerate(self.shop_items[page_start:page_start + SHOP_PAGE_SIZE]):
                item=ITEMS[item_id]
                y=SHOP_ROW_TOP+index*SHOP_ROW_STEP
                box=pygame.Rect(140,y,1000,SHOP_ROW_HEIGHT)
                pygame.draw.rect(self.screen,(38,49,47),box,border_radius=6)
                pygame.draw.rect(self.screen,(72,87,83),box,1,border_radius=6)
                detail=f"{item['kind'].title()}"
                if item.get("attack"): detail+=f"   +{item['attack']} ATK"
                if item.get("defense"): detail+=f"   +{item['defense']} DEF"
                if item.get("heal"): detail+=f"   +{item['heal']} HP"
                if item.get("restore_mp"): detail+=f"   +{item['restore_mp']} MP"
                if item.get("luck_bonus"): detail+=f"   +{item['luck_bonus']}% DROP LUCK"
                if capital_shop:
                    icon = _load_capital_shop_icon(item_id)
                    if icon is not None:
                        self.screen.blit(icon,(154,y+4))
                item_name_width = 175 if capital_shop else 215
                self._fit_text(item["name"],self.body_font,PAPER,pygame.Rect(item_name_x,y+7,item_name_width,34))
                self._fit_text(detail,self.tiny_font,MUTED,pygame.Rect(390,y+11,460,26))
                price=f"{item.get('tokens',0)} Tokens" if item.get("tokens") else f"{item.get('gold',0)} Gold"
                self._fit_text(price,self.small_font,GOLD,pygame.Rect(875,y+11,155,28))
                button_label = "OWNED" if item["kind"] == "weapon" and owns_weapon(self.hero, item_id) else str(index+1)
                self._button((1050,y+7,74,36),button_label)
            self._fit_text("Select an item or press 1–6 to buy. T opens Token top-up. ESC closes.",self.small_font,MUTED,pygame.Rect(154,608,660,28))
            self.screen.blit(self.small_font.render(f"Page {self.shop_page + 1}/{page_count}",True,MUTED),(832,612))
            self._button((900,602,72,34),"PREV",selected=self.shop_page > 0)
            self._button((980,602,72,34),"NEXT",selected=self.shop_page + 1 < page_count)
        elif self.modal=="crafting":
            self.screen.blit(self.heading_font.render("CAPITAL CRAFTING",True,GOLD),(154,148))
            self._fit_text("Trade collected materials for powerful potions. Crafting consumes the materials shown.",self.small_font,MUTED,pygame.Rect(154,182,900,24))
            for index, (recipe_id, recipe) in enumerate(CRAFTING_RECIPES.items()):
                y = 216 + index * 118
                card = pygame.Rect(145,y,1000,106)
                pygame.draw.rect(self.screen,(38,49,47),card,border_radius=7)
                pygame.draw.rect(self.screen,(83,97,85),card,1,border_radius=7)
                result = ITEMS[recipe["result"]]
                self._fit_text(result["name"],self.body_font,PAPER,pygame.Rect(168,y+10,420,28))
                self._fit_text(result["description"],self.tiny_font,GOLD,pygame.Rect(590,y+14,370,22))
                ingredients = list(recipe["ingredients"].items())
                for line_index, start in enumerate(range(0,len(ingredients),2)):
                    line = "  ·  ".join(
                        f"{self.hero.inventory.get(item_id,0):,}/{quantity:,} {ITEMS[item_id]['name']}"
                        for item_id, quantity in ingredients[start:start+2]
                    )
                    self._fit_text(line,self.tiny_font,MUTED,pygame.Rect(168,y+48+line_index*20,790,18))
                label = "USED" if recipe_id == "eternity_potion" and self.hero.eternity_used else f"{index+1}  CRAFT"
                self._button(self._craft_recipe_rect(index),label,selected=self._can_craft(recipe_id))
            self._fit_text("Click CRAFT or press 1–3. X / ESC returns to the Capital Shop.",self.small_font,MUTED,pygame.Rect(154,608,850,28))
        elif self.modal=="topup":
            self.screen.blit(self.heading_font.render("TOKEN TOP-UP",True,GOLD),(158,158))
            self._fit_text("Tokens are premium currency for enchanted weapons and full-restoration elixirs.",self.body_font,PAPER,pygame.Rect(158,218,970,30))
            info_panel = pygame.Rect(175, 282, 790, 185)
            pygame.draw.rect(self.screen,(38,49,47),info_panel,border_radius=8)
            pygame.draw.rect(self.screen,(107,92,65),info_panel,1,border_radius=8)
            self.screen.blit(self.body_font.render("GCash  ·  09633749636",True,(128,191,164)),(210,310))
            self.screen.blit(self.body_font.render("Maya    ·  09975346699",True,(114,168,205)),(210,355))
            self._wrap("Payment is not processed or verified by this offline game. Do not send money from this screen; tokens are not automatically issued.",self.body_font,(230,177,135),pygame.Rect(210,410,720,62))
            self.screen.blit(self.small_font.render("ESC / T or X returns to the shop",True,MUTED),(180,646))
            self._button(self._topup_back_rect(),"BACK TO SHOP")
        elif self.modal=="traveler_merchant":
            self.screen.blit(self.heading_font.render("TRAVELER MERCHANT",True,GOLD),(158,148))
            self.screen.blit(self.small_font.render("Rural trade and collection of farm goods",True,MUTED),(158,182))
            self.screen.blit(self.small_font.render(f"PURSE  {self.hero.gold:,} GOLD",True,PAPER),(760,152))

            summary = pygame.Rect(160, 210, 300, 110)
            pygame.draw.rect(self.screen,(38,49,47),summary,border_radius=8)
            self.screen.blit(self.tiny_font.render("BUYING",True,GOLD),(180,226))
            self._fit_text("Crops and trade goods only",self.body_font,PAPER,pygame.Rect(180,242,260,26))
            self._fit_text("Weapons, potions, and ability items stay safe",self.tiny_font,MUTED,pygame.Rect(180,270,260,20))
            self.screen.blit(self.small_font.render("SALE PRICE",True,GOLD),(180,298))

            list_panel = pygame.Rect(160, 340, 760, 180)
            pygame.draw.rect(self.screen,(38,49,47),list_panel,border_radius=8)
            self.screen.blit(self.tiny_font.render("ITEM",True,MUTED),(185,356))
            self.screen.blit(self.tiny_font.render("QTY",True,MUTED),(490,356))
            self.screen.blit(self.tiny_font.render("RATE",True,MUTED),(620,356))
            self.screen.blit(self.tiny_font.render("ACTION",True,MUTED),(760,356))

            sellable, page_count = self._traveler_merchant_page_items()
            if not sellable:
                self._fit_text("No sellable items. Seeds stay in your backpack.",self.body_font,MUTED,pygame.Rect(185,388,710,28))
            else:
                for index, (item_id, quantity, price) in enumerate(sellable):
                    y = 380 + index * 30
                    item_name = ITEMS.get(item_id, {}).get("name", item_id.replace("_", " ").title())
                    self._fit_text(item_name,self.small_font,PAPER,pygame.Rect(185,y,285,24))
                    self.screen.blit(self.small_font.render(f"{quantity}",True,GOLD),(490,y))
                    self.screen.blit(self.small_font.render(f"{price}G",True,MUTED),(620,y))
                    self._button((760,y-2,84,24),"SELL 1")
                    if quantity > 1:
                        self._button((848,y-2,72,24),f"ALL {quantity}")
            self._button((760,536,72,26),"PREV",selected=self.merchant_page > 0)
            self._button((840,536,72,26),"NEXT",selected=self.merchant_page + 1 < page_count)
            self.screen.blit(self.tiny_font.render(f"Page {self.merchant_page + 1}/{page_count}",True,MUTED),(620,542))

            action_panel = pygame.Rect(940, 210, 180, 222)
            pygame.draw.rect(self.screen,(38,49,47),action_panel,border_radius=8)
            self.screen.blit(self.tiny_font.render("TRADER ACTIONS",True,GOLD),(962,226))
            self._button((954,260,150,32),"SELL ALL",selected=True)
            self._fit_text("Sells crops and",self.small_font,MUTED,pygame.Rect(968,296,150,20))
            self._fit_text("trade goods only.",self.small_font,MUTED,pygame.Rect(968,312,150,20))
            self._fit_text("Press S to sell all",self.small_font,GOLD,pygame.Rect(955,386,150,20))
            self._fit_text("or click the button.",self.small_font,GOLD,pygame.Rect(955,402,150,20))

            self._fit_text("Weapons, potions, ability items, and seeds cannot be sold. Use PREV / NEXT or arrow keys to browse.",self.small_font,MUTED,pygame.Rect(158,608,760,28))
        elif self.modal=="bishop_rewards":
            self.screen.blit(self.heading_font.render("BISHOP'S DRAGON BOUNTY",True,GOLD),(158,148))
            self.screen.blit(self.body_font.render("Defeat the Netherworld Dragon to roll for these rewards.",True,PAPER),(180,194))
            if self.quest:
                self.screen.blit(self.small_font.render(f"Quest active  ·  Dragon defeated {self.quest.progress}/{self.quest.required}",True,GOLD),(180,224))
            else:
                self.screen.blit(self.small_font.render("Choose Accept Quest when you're ready.",True,MUTED),(180,224))
            rewards = list(BISHOP_ITEM_REWARDS)
            rewards.append((BISHOP_WEAPON_REWARDS[self.hero.hero_class], 1, 0.01))
            for index, (item_id, count, chance) in enumerate(rewards):
                column, row = index % 2, index // 2
                x, y = 180 + column * 470, 260 + row * 82
                card = pygame.Rect(x, y, 440, 68)
                pygame.draw.rect(self.screen,(38,49,47),card,border_radius=6)
                pygame.draw.rect(self.screen,(80,94,90),card,1,border_radius=6)
                quantity = f"{count}x " if count > 1 else ""
                name = ITEMS[item_id]["name"]
                title_font = getattr(self, "reward_title_font", self.body_font)
                chance_font = getattr(self, "reward_chance_font", self.small_font)
                self._fit_text(f"{quantity}{name}",title_font,PAPER,pygame.Rect(x+14,y+5,card.width-28,30))
                self._fit_text(f"{chance:.0%} chance",chance_font,GOLD,pygame.Rect(x+14,y+37,card.width-28,24))
            self.screen.blit(self.small_font.render("Each reward rolls independently; multiple rewards can drop.",True,MUTED),(180,510))
            if not self.quest:
                self._button((452,574,380,46),"ACCEPT QUEST  ·  ENTER",selected=True)
        elif self.modal=="inventory":
            self.screen.blit(self.heading_font.render("TRAVEL PACK",True,GOLD),(158,148))
            all_items = self._inventory_items()
            total_items = sum(quantity for _, quantity in all_items)
            self._fit_text(f"{len(all_items)} types  ·  {total_items} items",self.tiny_font,MUTED,pygame.Rect(870,188,270,20))
            for index, (category, label) in enumerate(INVENTORY_FILTERS):
                self._button((158 + index * 116,184,110,30),label,selected=getattr(self,"inventory_category","items") == category)
            items, page_count = self._inventory_page_items()
            if not items:
                self.screen.blit(self.body_font.render("Nothing in this category.",True,MUTED),(180,230))
            for index, (item_id, quantity) in enumerate(items):
                column, row = index % 2, index // 2
                x, y = 180 + column * 470, 220 + row * 42
                item = ITEMS.get(item_id, {})
                item_name = item.get("name", item_id.replace("_", " ").title())
                category = self._inventory_category(item_id)
                if category == "crops":
                    item_kind = "SEED · NOT FOR SALE" if item_id in FARM_SEEDS or item.get("kind") == "seed" else "CROP"
                elif category == "goods":
                    item_kind = "LIVESTOCK / TRADE"
                else:
                    item_kind = item.get("kind", "Ability Item").replace("_", " ").title()
                pygame.draw.rect(self.screen,(38,49,47),(x,y,440,36),border_radius=6)
                self._fit_text(f"{item_name}  x{quantity}",self.small_font,PAPER,pygame.Rect(x+12,y+2,330,19))
                detail = "EQUIPPED" if item_id in self.hero.equipment.values() else item.get("description", item_kind)
                self._fit_text(detail,self.tiny_font,GOLD if detail == "EQUIPPED" else MUTED,pygame.Rect(x+12,y+21,328,14))
                if item.get("kind") == "consumable":
                    self._button((x+354,y+5,72,26),"USE")
            self.screen.blit(self.small_font.render("Items include weapons, potions, and ability items. Seeds cannot be sold.",True,MUTED),(158,594))
            self.screen.blit(self.small_font.render(f"Page {self.inventory_page + 1}/{page_count}",True,MUTED),(832,612))
            self._button((900,602,72,34),"PREV",selected=self.inventory_page > 0)
            self._button((980,602,72,34),"NEXT",selected=self.inventory_page + 1 < page_count)
        elif self.modal=="menu":
            self.screen.blit(self.heading_font.render("PAUSED",True,GOLD),(158,158))
            self._button((180,220,350,48),"ESC / ENTER  RESUME",selected=True)
            self._button((180,282,350,48),"C  CONTROLS MANUAL")
            self._button((560,220,350,48),"S  SAVE GAME")
            self._button((560,282,350,48),"Q  SAVE AND RETURN TO TITLE")
            self._fit_text("MUSIC VOLUME",self.small_font,GOLD,pygame.Rect(180,350,190,24))
            self._button(self._music_volume_down_rect(),"-")
            slider = self._music_volume_slider_rect()
            pygame.draw.rect(self.screen,(12,18,18),slider,border_radius=6)
            fill = slider.copy()
            fill.width = round(slider.width * self.music_volume)
            if fill.width:
                pygame.draw.rect(self.screen,GOLD,fill,border_radius=6)
            pygame.draw.circle(
                self.screen,
                PAPER,
                (slider.left + round(slider.width * self.music_volume), slider.centery),
                9,
            )
            self._button(self._music_volume_up_rect(),"+")
            self._fit_text(f"{round(self.music_volume * 100)}%",self.small_font,PAPER,pygame.Rect(780,350,80,24))
            self._fit_text("Click the bar or use LEFT / RIGHT to adjust.",self.small_font,MUTED,pygame.Rect(180,398,480,24))
        if self.modal != "controls":
            self._fit_text("ESC  CLOSE",self.small_font,MUTED,pygame.Rect(158,646,150,24))

    def _wrap(self, text, font, color, rect):
        words = str(text).split()
        if not words or rect.width <= 0 or rect.height <= 0:
            return
        lines = []
        current = ""
        for word in words:
            if font.size(word)[0] > rect.width:
                if current:
                    lines.append(current)
                    current = ""
                pieces = []
                piece = ""
                for character in word:
                    if piece and font.size(piece + character)[0] > rect.width:
                        pieces.append(piece)
                        piece = character
                    else:
                        piece += character
                if piece:
                    pieces.append(piece)
                lines.extend(pieces[:-1])
                current = pieces[-1] if pieces else ""
                continue
            candidate = (current + " " + word).strip()
            if current and font.size(candidate)[0] > rect.width:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)

        line_height = font.get_linesize() + 2
        scale = min(1.0, rect.height / max(1, len(lines) * line_height))
        for index, line in enumerate(lines):
            image = font.render(line, True, color)
            if scale < 1:
                image = pygame.transform.smoothscale(image, (max(1, int(image.get_width() * scale)), max(1, int(image.get_height() * scale))))
            self.screen.blit(image, (rect.x, rect.y + int(index * line_height * scale)))

    def run(self) -> None:
        while self.running:
            dt=min(self.clock.tick(FPS)/1000, .05)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
        self.save_game()
        pygame.quit()


def main() -> None:
    smoke = "--smoke" in sys.argv
    game = GreatOakGame(headless=smoke)
    if smoke:
        game.hero = Hero("SmokeRunner", "Marksman")
        game.screen_name = "game"
        game.zone_key = "village"
        game.spawn_zone_mobs()
        game.update(1/60)
        game.draw()
        pygame.quit()
        print("Pygame gameplay scene smoke check passed")
    else:
        game.run()


if __name__ == "__main__":
    main()
