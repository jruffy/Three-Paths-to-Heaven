"""Village and Capital inventories with Gold and Token prices."""

from hero import ITEM_STACK_LIMITS

ITEMS = {
    "wooden_sword": {"name": "Wooden Sword", "kind": "weapon", "gold": 0, "attack": 3, "class": "Warrior"},
    "iron_sword": {"name": "Iron Sword", "kind": "weapon", "gold": 120, "attack": 12, "class": "Warrior"},
    "wooden_staff": {"name": "Wooden Staff", "kind": "weapon", "gold": 72, "attack": 5, "class": "Mage"},
    "angelic_staff": {"name": "Angelic Staff", "kind": "weapon", "gold": 5000, "attack": 34, "class": "Mage"},
    "holy_sword": {"name": "Holy Sword", "kind": "weapon", "gold": 5000, "attack": 35, "class": "Warrior"},
    "ancient_bow": {"name": "Ancient Bow", "kind": "weapon", "gold": 5000, "attack": 33, "class": "Marksman"},
    "wooden_bow": {"name": "Wooden Bow", "kind": "weapon", "gold": 70, "attack": 4, "class": "Marksman"},
    "magic_sword": {"name": "Runic Magic Sword", "kind": "weapon", "gold": 0, "tokens": 24, "attack": 58, "class": "Warrior"},
    "magic_bow": {"name": "Runic Magic Bow", "kind": "weapon", "gold": 0, "tokens": 24, "attack": 56, "class": "Marksman"},
    "magic_staff": {"name": "Runic Magic Staff", "kind": "weapon", "gold": 0, "tokens": 24, "attack": 60, "class": "Mage"},
    "leather_armor": {"name": "Leather Armor", "kind": "armor", "gold": 115, "defense": 4},
    "iron_armor": {"name": "Iron Armor", "kind": "armor", "gold": 260, "defense": 8},
    "mythril_armor": {"name": "Mythril Armor", "kind": "armor", "gold": 520, "defense": 13},
    "robe": {"name": "Wanderer's Robe", "kind": "armor", "gold": 115, "defense": 3},
    "defense_robe": {"name": "Defence Robe", "kind": "armor", "gold": 290, "defense": 9},
    "holy_robe": {"name": "Holy Robe", "kind": "armor", "gold": 0, "tokens": 16, "defense": 15},
    "ruby_ring": {"name": "Ruby Ring", "kind": "ring", "gold": 220, "attack": 5},
    "ward_ring": {"name": "Ward Ring", "kind": "ring", "gold": 220, "defense": 4},
    "health_potion": {"name": "Health Potion", "kind": "consumable", "gold": 28, "heal_percent": 0.30},
    "mana_potion": {"name": "Mana Potion", "kind": "consumable", "gold": 34, "restore_mp_percent": 0.50},
    "stamina_potion": {"name": "Stamina Potion", "kind": "consumable", "gold": 30, "restore_stamina": 75, "class": "Warrior,Marksman"},
    "wheat_seed": {"name": "Wheat Seeds", "kind": "seed", "gold": 8},
    "cabbage_seed": {"name": "Cabbage Seeds", "kind": "seed", "gold": 10},
    "corn_seed": {"name": "Corn Seeds", "kind": "seed", "gold": 12},
    "carrot_seed": {"name": "Carrot Seeds", "kind": "seed", "gold": 10},
    "barley_seed": {"name": "Barley Seeds", "kind": "seed", "gold": 10},
    "rye_seed": {"name": "Rye Seeds", "kind": "seed", "gold": 12},
    "full_health": {"name": "Full Health Elixir", "kind": "consumable", "gold": 0, "tokens": 2, "full_hp": True},
    "full_mana": {"name": "Full Mana Elixir", "kind": "consumable", "gold": 0, "tokens": 2, "full_mp": True},
    "capital_pass": {"name": "Capital Pass", "kind": "key", "gold": 350},
    "luck_potion_1": {"name": "Luck Potion I", "kind": "consumable", "gold": 1000, "luck_bonus": 10, "luck_duration": 600, "description": "+10% Luck for 10 minutes."},
    "luck_potion_2": {"name": "Luck Potion II", "kind": "consumable", "gold": 2500, "luck_bonus": 25, "luck_duration": 600, "description": "+25% Luck for 10 minutes."},
    "luck_potion_3": {"name": "Luck Potion III", "kind": "consumable", "gold": 10000, "luck_bonus": 50, "luck_duration": 600, "description": "+50% Luck for 10 minutes."},
    "luck_potion_4": {
        "name": "Luck Potion IV", "kind": "consumable", "luck_bonus": 75,
        "luck_duration": 3600, "description": "+75% Luck for 1 hour.", "not_for_sale": True,
    },
    "mana_potion_2": {
        "name": "Mana Potion II", "kind": "consumable", "mp_multiplier": 2,
        "mp_duration": 3600, "description": "Doubles maximum Mana for 1 hour.", "not_for_sale": True,
    },
    "eternity_potion": {
        "name": "Eternity Potion", "kind": "consumable", "eternity": True,
        "description": "Permanently multiplies maximum HP by 5; usable once.", "not_for_sale": True,
    },
    "green_slime_ball": {"name": "Green Slime Balls", "kind": "goods", "not_for_sale": True},
    "blue_slime_ball": {"name": "Blue Slime Balls", "kind": "goods", "not_for_sale": True},
    "red_slime_ball": {"name": "Red Slime Balls", "kind": "goods", "not_for_sale": True},
    "green_slime_string": {"name": "Green Slime String", "kind": "goods", "not_for_sale": True},
    "blue_slime_string": {"name": "Blue Slime String", "kind": "goods", "not_for_sale": True},
    "red_slime_string": {"name": "Red Slime String", "kind": "goods", "not_for_sale": True},
    "green_slime_core": {"name": "Green Slime Core", "kind": "goods", "not_for_sale": True},
    "blue_slime_core": {"name": "Blue Slime Core", "kind": "goods", "not_for_sale": True},
    "red_slime_core": {"name": "Red Slime Core", "kind": "goods", "not_for_sale": True},
    "herb": {"name": "Herb", "kind": "goods", "not_for_sale": True},
    "ore": {"name": "Ore", "kind": "goods", "not_for_sale": True},
    "glow_mushroom": {"name": "Glow Mushroom", "kind": "goods", "not_for_sale": True},
    "mushroom": {"name": "Mushroom", "kind": "goods", "not_for_sale": True},
    "wild_berry": {"name": "Wild Berry", "kind": "goods", "not_for_sale": True},
    "green_slime_ring": {
        "name": "Green Slime Ring", "kind": "ring", "attack_multiplier": 1.25,
        "description": "1.25x Attack.", "not_for_sale": True,
    },
    "blue_slime_ring": {
        "name": "Blue Slime Ring", "kind": "ring", "attack_multiplier": 1.5, "max_mp_multiplier": 1.5,
        "description": "1.5x Attack and +50% maximum Mana.", "not_for_sale": True,
    },
    "red_slime_ring": {
        "name": "Red Slime Ring", "kind": "ring", "attack_multiplier": 2,
        "luck_multiplier": 2, "max_mp_multiplier": 2,
        "description": "2x Luck, 2x Attack, and 2x maximum Mana.", "not_for_sale": True,
    },
}

VILLAGE_STOCK = ("wooden_sword", "wooden_staff", "wooden_bow", "health_potion", "capital_pass", "wheat_seed", "cabbage_seed", "corn_seed", "carrot_seed")
CAPITAL_STOCK = tuple(item_id for item_id, item in ITEMS.items() if not item.get("not_for_sale"))
CRAFTING_RECIPES = {
    "luck_potion_4": {
        "ingredients": {"green_slime_ball": 500, "glow_mushroom": 1},
        "result": "luck_potion_4",
    },
    "mana_potion_2": {
        "ingredients": {"blue_slime_ball": 500, "glow_mushroom": 1},
        "result": "mana_potion_2",
    },
    "eternity_potion": {
        "ingredients": {
            "red_slime_core": 5,
            "red_slime_ball": 750,
            "mushroom": 10,
            "health_potion": 30,
        },
        "result": "eternity_potion",
    },
}


class ShopError(ValueError):
    pass


def owns_weapon(hero, item_id: str) -> bool:
    return (
        item_id in hero.owned_weapons
        or hero.equipment.get("weapon") == item_id
        or hero.inventory.get(item_id, 0) > 0
    )


def purchase(hero, item_id: str) -> str:
    item = ITEMS.get(item_id)
    if not item:
        raise ShopError("That item is not sold here.")
    if item.get("not_for_sale"):
        raise ShopError("That item must be found or crafted.")
    restriction = item.get("class")
    if restriction and hero.hero_class not in restriction.split(","):
        raise ShopError(f"{item['name']} is not for your class.")
    if item["kind"] == "weapon" and owns_weapon(hero, item_id):
        raise ShopError("You already own this weapon.")
    if item_id == "capital_pass" and hero.capital_pass:
        raise ShopError("You already own a Capital Pass.")
    capacity = ITEM_STACK_LIMITS.get(item_id)
    if capacity is not None and hero.inventory.get(item_id, 0) >= capacity:
        raise ShopError(f"You can carry a maximum of {capacity} {item['name']}s.")
    tokens, gold = int(item.get("tokens", 0)), int(item.get("gold", 0))
    if tokens:
        if not hero.spend_tokens(tokens):
            raise ShopError("Not enough Tokens.")
    elif not hero.spend_gold(gold):
        raise ShopError("Not enough Gold.")
    if item["kind"] in {"weapon", "armor", "ring"}:
        if item["kind"] == "weapon":
            hero.owned_weapons.append(item_id)
        hero.equipment[item["kind"]] = item_id
    elif item["kind"] == "key":
        hero.capital_pass = True
    else:
        hero.add_item(item_id)
    return f"Purchased {item['name']}."
