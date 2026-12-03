"""Hero classes, stats, progression, inventory, and currency."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field


CLASS_STATS = {
    "Warrior": {"hp": 150, "mp": 35, "stamina": 110, "attack": 16, "defense": 12},
    "Mage": {"hp": 95, "mp": 145, "stamina": 0, "attack": 21, "defense": 5},
    "Marksman": {"hp": 115, "mp": 55, "stamina": 95, "attack": 17, "defense": 8},
}
ITEM_STACK_LIMITS = {"health_potion": 30, "mana_potion": 20}


class HeroError(ValueError):
    pass


@dataclass
class Hero:
    username: str
    hero_class: str = "Warrior"
    level: int = 1
    experience: int = 0
    hp: int | None = None
    mp: int | None = None
    stamina: int | None = None
    gold: int = 80
    tokens: int = 0
    inventory: dict[str, int] = field(default_factory=lambda: {
        "health_potion": 3, "mana_potion": 1, "seed": 3, "wooden_sword": 1,
    })
    equipment: dict[str, str] = field(default_factory=lambda: {"weapon": "wooden_sword", "armor": "", "ring": ""})
    capital_pass: bool = False
    kills: int = 0
    owned_weapons: list[str] = field(default_factory=list)
    agility: int = 0
    ability: int = 0
    hp_attribute: int = 0
    luck: int = 0
    mp_attribute: int = 0
    active_luck_bonus: int = 0
    luck_expires_at: float = 0.0
    active_mp_multiplier: float = 1.0
    mp_expires_at: float = 0.0
    eternity_used: bool = False

    def __post_init__(self) -> None:
        if self.hero_class == "Wizard":
            self.hero_class = "Mage"
        if self.hero_class not in CLASS_STATS:
            raise HeroError("Choose Warrior, Mage, or Marksman.")
        if self.level < 1 or self.experience < 0:
            raise HeroError("Level and experience are invalid.")
        base = CLASS_STATS[self.hero_class]
        starter_weapon = {
            "Warrior": "wooden_sword",
            "Mage": "wooden_staff",
            "Marksman": "wooden_bow",
        }[self.hero_class]
        starter_weapons = {"wooden_sword", "wooden_staff", "wooden_bow"}
        if not self.equipment.get("weapon") or (
            self.equipment["weapon"] in starter_weapons
            and self.equipment["weapon"] != starter_weapon
        ):
            self.equipment["weapon"] = starter_weapon
        self.eternity_used = bool(self.eternity_used)
        self.active_mp_multiplier = max(1.0, min(2.0, float(self.active_mp_multiplier)))
        self.mp_expires_at = max(0.0, float(self.mp_expires_at))
        if self.hp is None:
            self.hp = self.max_hp
        if self.mp is None:
            self.mp = self.max_mp
        if self.stamina is None:
            self.stamina = self.max_stamina
        self.hp = max(0, min(int(self.hp), self.max_hp))
        self.mp = max(0, min(int(self.mp), self.max_mp))
        self.stamina = max(0, min(int(self.stamina), self.max_stamina))
        self.gold = max(0, int(self.gold))
        self.tokens = max(0, int(self.tokens))
        for attribute in ("agility", "ability", "hp_attribute", "luck", "mp_attribute"):
            value = int(getattr(self, attribute))
            if value < 0:
                raise HeroError("Attribute levels cannot be negative.")
            setattr(self, attribute, value)
        if sum((self.agility, self.ability, self.hp_attribute, self.luck, self.mp_attribute)) > self.level // 5:
            raise HeroError("Spent attribute points exceed the points earned.")
        self.active_luck_bonus = max(0, min(75, int(self.active_luck_bonus)))
        self.luck_expires_at = max(0.0, float(self.luck_expires_at))
        self.inventory = {str(key): max(0, int(value)) for key, value in self.inventory.items() if int(value) > 0}
        for item_id, limit in ITEM_STACK_LIMITS.items():
            if self.inventory.get(item_id, 0) > limit:
                self.inventory[item_id] = limit
        self.equipment.setdefault("weapon", "")
        self.equipment.setdefault("armor", "")
        self.equipment.setdefault("ring", "")
        self.owned_weapons = list(dict.fromkeys(str(item_id) for item_id in self.owned_weapons if item_id))
        equipped_weapon = self.equipment["weapon"]
        if equipped_weapon and equipped_weapon not in self.owned_weapons:
            self.owned_weapons.append(equipped_weapon)
        if base["stamina"] == 0:
            self.stamina = 0

    @property
    def max_hp(self) -> int:
        base = CLASS_STATS[self.hero_class]["hp"] + (self.level - 1) * self.hp_growth + self.hp_attribute * 20
        return base * (5 if self.eternity_used else 1)

    @property
    def max_mp(self) -> int:
        base = CLASS_STATS[self.hero_class]["mp"] + (self.level - 1) * self.mp_growth + self.mp_attribute * 15
        potion_multiplier = self.active_mp_multiplier if time.time() < self.mp_expires_at else 1.0
        return int(base * self._ring_effect("max_mp_multiplier") * potion_multiplier)

    @property
    def max_stamina(self) -> int:
        base = CLASS_STATS[self.hero_class]["stamina"]
        return base + (self.level - 1) * 7 if base else 0

    @property
    def hp_growth(self) -> int:
        return {"Warrior": 24, "Mage": 14, "Marksman": 18}[self.hero_class]

    @property
    def mp_growth(self) -> int:
        return {"Warrior": 5, "Mage": 23, "Marksman": 9}[self.hero_class]

    @property
    def attack(self) -> int:
        base = CLASS_STATS[self.hero_class]["attack"] + (self.level - 1) * 3
        return int((base + self._equipment_bonus("attack")) * self._ring_effect("attack_multiplier"))

    @property
    def defense(self) -> int:
        base = CLASS_STATS[self.hero_class]["defense"] + (self.level - 1) * 2
        return base + self._equipment_bonus("defense")

    @property
    def xp_to_next(self) -> int:
        return 100 + (self.level - 1) * 85

    @property
    def attribute_points(self) -> int:
        spent = self.agility + self.ability + self.hp_attribute + self.luck + self.mp_attribute
        return max(0, self.level // 5 - spent)

    def allocate_attribute(self, attribute: str) -> None:
        if attribute not in {"agility", "ability", "hp_attribute", "luck", "mp_attribute"}:
            raise HeroError("Choose a valid attribute.")
        if self.attribute_points == 0:
            raise HeroError("No attribute points are available.")
        old_max_hp, old_max_mp = self.max_hp, self.max_mp
        setattr(self, attribute, getattr(self, attribute) + 1)
        self.hp = min(self.max_hp, self.hp + self.max_hp - old_max_hp)
        self.mp = min(self.max_mp, self.mp + self.max_mp - old_max_mp)

    def _equipment_bonus(self, attribute: str) -> int:
        from shops import ITEMS

        total = 0
        for item_id in self.equipment.values():
            item = ITEMS.get(item_id, {})
            total += int(item.get(attribute, 0))
        return total

    def _ring_effect(self, effect: str, default: float = 1.0) -> float:
        from shops import ITEMS

        ring = ITEMS.get(self.equipment.get("ring", ""), {})
        return float(ring.get(effect, default))

    def luck_percent(self, now: float | None = None) -> float:
        current_time = time.time() if now is None else now
        bonus = self.luck * 5
        if current_time < self.luck_expires_at:
            bonus += self.active_luck_bonus
        return bonus * self._ring_effect("luck_multiplier")

    def update_effects(self, now: float) -> None:
        if self.mp_expires_at and now >= self.mp_expires_at:
            self.mp_expires_at = 0.0
            self.active_mp_multiplier = 1.0
        self.mp = min(self.mp, self.max_mp)

    def gain_experience(self, amount: int) -> int:
        if amount < 0:
            raise HeroError("Experience cannot be negative.")
        self.experience += amount
        levels = 0
        while self.experience >= self.xp_to_next:
            self.experience -= self.xp_to_next
            self.level += 1
            levels += 1
            self.hp = self.max_hp
            self.mp = self.max_mp
            self.stamina = self.max_stamina
        return levels

    def earn_gold(self, amount: int) -> None:
        if amount < 0:
            raise HeroError("Gold reward cannot be negative.")
        self.gold += amount

    def spend_gold(self, amount: int) -> bool:
        if amount < 0:
            raise HeroError("Gold price cannot be negative.")
        if self.gold < amount:
            return False
        self.gold -= amount
        return True

    def spend_tokens(self, amount: int) -> bool:
        if amount < 0:
            raise HeroError("Token price cannot be negative.")
        if self.tokens < amount:
            return False
        self.tokens -= amount
        return True

    def add_item(self, item_id: str, quantity: int = 1) -> int:
        if quantity < 1:
            raise HeroError("Item quantity must be positive.")
        current = self.inventory.get(item_id, 0)
        limit = ITEM_STACK_LIMITS.get(item_id)
        added = min(quantity, max(0, limit - current)) if limit is not None else quantity
        if added:
            self.inventory[item_id] = current + added
        return added

    def remove_item(self, item_id: str, quantity: int = 1) -> bool:
        if quantity < 1 or self.inventory.get(item_id, 0) < quantity:
            return False
        left = self.inventory[item_id] - quantity
        if left:
            self.inventory[item_id] = left
        else:
            self.inventory.pop(item_id)
        return True

    def take_damage(self, amount: int, source_name: str | None = None) -> int:
        if source_name and source_name.endswith("Slime"):
            reduction = self._ring_effect("slime_damage_reduction", 0.0)
            amount = max(1, round(amount * (1 - reduction)))
        damage = max(1, amount - self.defense // 3)
        self.hp = max(0, self.hp - damage)
        return damage

    def restore(self, hp: int = 0, mp: int = 0, stamina: int = 0) -> None:
        self.hp = min(self.max_hp, self.hp + hp)
        self.mp = min(self.max_mp, self.mp + mp)
        self.stamina = min(self.max_stamina, self.stamina + stamina)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Hero":
        allowed = {"username", "hero_class", "level", "experience", "hp", "mp", "stamina", "gold", "tokens", "inventory", "equipment", "owned_weapons", "capital_pass", "kills", "agility", "ability", "hp_attribute", "luck", "mp_attribute", "active_luck_bonus", "luck_expires_at", "active_mp_multiplier", "mp_expires_at", "eternity_used"}
        return cls(**{key: value for key, value in data.items() if key in allowed})
