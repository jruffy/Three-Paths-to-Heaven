"""Level-scaled enemies with lightweight wandering and attack behavior."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


BESTIARY = {
    "forest": ("Goblin", (88, 148, 75), 11, 20, 28),
    "mountains": ("Orc", (146, 82, 54), 16, 30, 42),
    "caves": ("Monster Bat", (119, 97, 159), 9, 23, 34),
    "plains": ("Green Slime", (116, 185, 115), 7, 14, 18),
    "nether": ("Dragon", (207, 72, 46), 50, 180, 300),
}
SLIME_VARIANTS = (
    ("Green Slime", (116, 185, 115), 7, 14, 18),
    ("Blue Slime", (56, 149, 224), 7, 14, 18),
    ("Red Slime", (219, 65, 69), 7, 14, 18),
)
SLIME_SPAWN_WEIGHTS = (70, 30, 10)
SLIME_NAMES = frozenset({"Green Slime", "Blue Slime", "Red Slime"})

DRAGON_ATTACK_DURATION = 0.7
MOB_ATTACK_DURATION = 0.45
DRAGON_DETECTION_RANGE = 1200
DRAGON_FLIGHT_SPEED = 120
DRAGON_ATTACK_RANGE = 110
DRAGON_LEVEL_ADVANTAGE = 5


@dataclass
class Mob:
    name: str
    x: float
    y: float
    level: int
    color: tuple[int, int, int]
    max_hp: int
    attack: int
    gold_reward: int
    boss: bool = False
    hp: int = 0
    cooldown: float = 0.0
    phase: float = 0.0
    attack_timer: float = 0.0
    attack_direction: str = "right"
    alive: bool = True
    direction: str = "right"
    walking: bool = False
    aggroed: bool = False

    def __post_init__(self) -> None:
        self.hp = self.hp or self.max_hp

    @classmethod
    def for_zone(cls, zone: str, hero_level: int, x: float, y: float) -> "Mob":
        if zone == "plains":
            name, color, base_attack, base_hp, gold = random.choices(
                SLIME_VARIANTS,
                weights=SLIME_SPAWN_WEIGHTS,
                k=1,
            )[0]
        else:
            name, color, base_attack, base_hp, gold = BESTIARY.get(zone, BESTIARY["plains"])
        boss = name == "Dragon"
        level = max(1, hero_level + (DRAGON_LEVEL_ADVANTAGE if boss else random.randint(-1, 1)))
        scale = level + (level * level // 5)
        hp = base_hp + scale * (15 if boss else 7)
        gold_reward = max(1, (gold + level * 5) // 2)
        return cls(name, x, y, level, color, hp, base_attack + level * 2, gold_reward, boss=boss)

    def update(self, dt: float, hero_x: float, hero_y: float, now: float) -> int:
        if not self.alive:
            return 0
        self.phase += dt * (3.4 if self.boss else 4.3)
        self.cooldown = max(0, self.cooldown - dt)
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.walking = False
        dx, dy = hero_x - self.x, hero_y - self.y
        distance = math.hypot(dx, dy)
        if abs(dx) >= abs(dy):
            self.direction = "right" if dx >= 0 else "left"
        else:
            self.direction = "down" if dy >= 0 else "up"
        detection_range = DRAGON_DETECTION_RANGE if self.name == "Dragon" else 190 if self.boss else 150
        if self.aggroed:
            detection_range = math.inf
        attack_range = DRAGON_ATTACK_RANGE if self.name == "Dragon" else 76 if self.boss else 38
        if distance < detection_range and distance > attack_range:
            self.walking = True
            speed = DRAGON_FLIGHT_SPEED if self.name == "Dragon" else 45
            travel_distance = min(speed * dt, distance - attack_range)
            self.x += dx / distance * travel_distance
            self.y += dy / distance * travel_distance
        if distance <= attack_range and self.cooldown <= 0:
            self.cooldown = 1.15 if self.boss else 1.45
            self.attack_timer = DRAGON_ATTACK_DURATION if self.name == "Dragon" else MOB_ATTACK_DURATION
            if self.name == "Dragon":
                self.attack_direction = "right" if dx >= 0 else "left"
            return self.attack
        return 0

    def receive_hit(self, damage: int) -> bool:
        self.aggroed = True
        self.hp = max(0, self.hp - max(1, damage))
        if self.hp == 0:
            self.alive = False
            return True
        return False
