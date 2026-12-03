"""Unlimited level-scaled slay, gather, and delivery quests."""

from __future__ import annotations

import random
from dataclasses import dataclass


REGIONAL_TARGETS = {
    "forest": ("Goblin", "herb"),
    "mountains": ("Orc", "ore"),
    "caves": ("Monster Bat", "glow_mushroom"),
    "plains": ("Slime", "wild_berry"),
    "nether": ("Dragon", "ember_shard"),
}
BISHOP_WEAPON_REWARDS = {
    "Mage": "magic_staff",
    "Warrior": "magic_sword",
    "Marksman": "magic_bow",
}
BISHOP_ITEM_REWARDS = (
    ("health_potion", 5, 0.50),
    ("mana_potion", 3, 0.40),
    ("stamina_potion", 3, 0.40),
    ("ruby_ring", 1, 0.20),
    ("ward_ring", 1, 0.20),
)


@dataclass
class Quest:
    title: str
    description: str
    kind: str
    target: str
    region: str
    required: int
    gold_reward: int
    xp_reward: int
    progress: int = 0
    giver: str = "Guild Master"
    item_reward: str = ""
    item_reward_count: int = 0

    @property
    def complete(self) -> bool:
        return self.progress >= self.required


def generate_quest(level: int, giver: str = "Guild Master") -> Quest:
    if giver == "Bishop":
        return Quest(
            "The Dragon's Reckoning",
            "Defeat the Dragon in the Netherworld, then return to the Bishop.",
            "slay",
            "Dragon",
            "nether",
            1,
            0,
            0,
            giver=giver,
        )

    if giver == "Farmer":
        required = 3
        reward_item, reward_count = random.choice((("seed", 2), ("seed", 4), ("crop", 2)))
        gold = 45 + level * random.randint(7, 11)
        xp = 55 + level * random.randint(12, 17)
        return Quest(
            "A Farmer's Request",
            f"Plant {required} seeds in the farm plots.",
            "plant",
            "seed",
            "farm",
            required,
            gold,
            xp,
            giver=giver,
            item_reward=reward_item,
            item_reward_count=reward_count,
        )

    region = random.choice(["forest", "mountains", "caves", "plains"])
    mob, item = REGIONAL_TARGETS[region]
    kind = random.choice(("slay", "gather", "slay"))
    required = max(2, min(12, 2 + level // 3 + random.randint(0, 2)))
    gold = 35 + level * random.randint(8, 13)
    xp = 45 + level * random.randint(14, 21)
    if kind == "slay":
        title = f"{giver}'s {mob} problem"
        description = f"Defeat {required} {mob}s in {region.title()}."
        target = mob
    else:
        required += 1
        title = f"A parcel from {giver}"
        description = f"Gather {required} {item.replace('_', ' ')} in {region.title()}."
        target = item
    return Quest(title, description, kind, target, region, required, gold, xp, giver=giver)


def roll_bishop_rewards(hero_class: str) -> dict[str, int]:
    rewards = {
        item: count
        for item, count, chance in BISHOP_ITEM_REWARDS
        if random.random() < chance
    }
    weapon = BISHOP_WEAPON_REWARDS.get(hero_class)
    if weapon and random.random() < 0.01:
        rewards[weapon] = 1
    return rewards
