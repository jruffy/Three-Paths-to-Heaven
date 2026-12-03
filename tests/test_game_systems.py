import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pygame

from auth import AuthDatabase, DeliveryError, LoginError, ValidationError
from hero import Hero
from main import FARM_CROP_BASE_OFFSET, FARM_CROP_IMAGE_SIZE, FARM_LIVESTOCK_ANCHOR, FARM_PLOT_ANCHORS, HERO_SKILLS, MAGE_LIGHTNING_RANGE, MAP_BARRIERS, MOB_RESPAWN_INTERVAL, SAFE_ZONE_SPAWNS, GreatOakGame, TOP, VIEW_H, VIEW_W, VILLAGE_NPC_ANCHORS, _background_music_key, _load_auth_background, _load_farm_crop_image, _map_walkable, _port_walkable
from mobs import Mob, SLIME_SPAWN_WEIGHTS, SLIME_VARIANTS
from quests import generate_quest, roll_bishop_rewards
from rendering import CAPITAL_SHOP_ICON_ITEMS, HERO_RENDERED_SPRITE_SIZE, NPC_SPRITE_MAP, NPC_SPRITE_SIZE, NPC_SPRITE_SIZE_OVERRIDES, _dragon_frame, _load_ball_lightning_sprite, _load_capital_shop_icon, _load_mage_skill_projectile, _load_marksman_skill_projectile, _load_mob_sprite_frames, _load_npc_sprite, _load_capital_map, _load_cave_map, _load_church_map, _load_county_map, _load_dragon_frames, _load_farm_map, _load_hero_animation_frames, _load_hub_map, _load_mage_basic_attack_frames, _load_mage_lightning_attack_frames, _load_marksman_arrow, _load_marksman_attack_frames, _load_mountains_map, _load_netherworld_map, _load_plains_map, _load_port_map, _load_slime_frames, _load_warrior_animation_frames, _load_woods_map, _strip_background, _strip_edge_connected_background, draw_arrow_projectiles, draw_hero, draw_landscape, draw_mob
from shops import CAPITAL_STOCK, CRAFTING_RECIPES, ITEMS, VILLAGE_STOCK, ShopError, owns_weapon, purchase
from world import Exit, ZONES, travel_requirement


class GameSystemsTests(unittest.TestCase):
    def test_capital_shop_icons_are_transparent_and_uniformly_sized(self):
        for item_id in CAPITAL_SHOP_ICON_ITEMS:
            with self.subTest(item_id=item_id):
                icon = _load_capital_shop_icon(item_id)

                self.assertIsNotNone(icon)
                self.assertEqual(icon.get_size(), (42, 42))
                self.assertEqual(icon.get_at((0, 0)).a, 0)

        self.assertIsNone(_load_capital_shop_icon("leather_armor"))

    def test_named_npc_sprites_are_transparent_and_mapped_by_zone(self):
        self.assertEqual(NPC_SPRITE_SIZE, (HERO_RENDERED_SPRITE_SIZE, HERO_RENDERED_SPRITE_SIZE))
        self.assertEqual(NPC_SPRITE_MAP[("county", "County Reeve")], "guild_master")
        for (zone_key, label), sprite_name in NPC_SPRITE_MAP.items():
            with self.subTest(zone=zone_key, label=label):
                sprite = _load_npc_sprite(label, zone_key)

                self.assertIsNotNone(sprite)
                self.assertEqual(sprite.get_size(), NPC_SPRITE_SIZE_OVERRIDES.get(sprite_name, NPC_SPRITE_SIZE))
                self.assertEqual(sprite.get_at((0, 0)).a, 0)

        self.assertGreater(NPC_SPRITE_SIZE_OVERRIDES["bishop"][0], HERO_RENDERED_SPRITE_SIZE)
        self.assertGreater(NPC_SPRITE_SIZE_OVERRIDES["traveler_merchant"][0], HERO_RENDERED_SPRITE_SIZE)
        self.assertIsNone(_load_npc_sprite("Villager", "church"))

    def test_game_starts_in_windowed_display(self):
        display_flags = []

        def set_mode(size, flags=0):
            display_flags.append(flags)
            return pygame.Surface(size)

        with patch("main.AuthDatabase", return_value=unittest.mock.Mock()), patch(
            "main.pygame.display.set_mode", side_effect=set_mode
        ):
            game = GreatOakGame()

        self.assertFalse(game.fullscreen)
        self.assertEqual(display_flags, [0])
        self.assertEqual(game.screen.get_size(), (1280, 800))

    def test_background_music_groups_zones_and_continues_across_hub_areas(self):
        self.assertEqual(
            [_background_music_key(zone) for zone in ("village", "capital", "church", "county")],
            ["soundtrack"] * 4,
        )
        self.assertEqual(
            [_background_music_key(zone) for zone in ("caves", "mountains", "plains", "forest")],
            ["mob_sound"] * 4,
        )
        self.assertEqual(_background_music_key("nether"), "dragonplace")
        self.assertEqual(
            [_background_music_key(zone) for zone in ("farm", "port")],
            ["soundtrack", "soundtrack"],
        )
        self.assertIsNone(_background_music_key("unknown"))

        game = object.__new__(GreatOakGame)
        game.current_music_key = None
        game.music_volume = 0.4
        game.music_tracks = {
            "soundtrack": Path("soundtrack.mp3"),
            "mob_sound": Path("mob.mp3"),
            "dragonplace": Path("dragon.mp3"),
        }
        with patch("main.pygame.mixer.music.load") as load, patch(
            "main.pygame.mixer.music.play"
        ) as play, patch("main.pygame.mixer.music.stop") as stop, patch(
            "main.pygame.mixer.music.get_busy", return_value=True
        ), patch("main.pygame.mixer.music.set_volume") as set_volume:
            for zone in ("village", "county", "capital", "church", "forest", "caves", "nether", "farm", "port", "unknown"):
                game.zone_key = zone
                game._update_background_music()

        self.assertEqual(
            [call.args[0] for call in load.call_args_list],
            ["soundtrack.mp3", "mob.mp3", "dragon.mp3", "soundtrack.mp3"],
        )
        self.assertEqual([call.args for call in play.call_args_list], [(-1,)] * 4)
        self.assertEqual([call.args for call in set_volume.call_args_list], [(0.4,)] * 4)
        stop.assert_called_once_with()

    def test_login_image_is_the_background_for_all_auth_forms(self):
        pygame.font.init()
        background = _load_auth_background()
        self.assertEqual(background.get_size(), (1280, 800))

        game = object.__new__(GreatOakGame)
        game.screen = pygame.Surface((1280, 800))
        game._draw_auth_image_background()
        self.assertEqual(game.screen.get_at((0, 0)), background.get_at((0, 0)))

        game._draw_auth_image_background = unittest.mock.Mock()
        game._draw_auth_panels = unittest.mock.Mock()
        game._draw_field = unittest.mock.Mock()
        game._button = unittest.mock.Mock()
        game._fit_text = unittest.mock.Mock()
        game.title_font = pygame.font.Font(None, 32)
        game.heading_font = pygame.font.Font(None, 24)
        game.body_font = pygame.font.Font(None, 18)
        game.small_font = pygame.font.Font(None, 14)
        game.auth_message = ""
        game.selected_class = "Warrior"
        game._draw_welcome()
        for form in ("login", "register", "recover"):
            game._draw_form(form)

        self.assertEqual(game._draw_auth_image_background.call_count, 4)
        self.assertEqual(game._draw_auth_panels.call_count, 5)
        self.assertTrue(all(call.kwargs["translucent"] for call in game._draw_auth_panels.call_args_list))

    def test_dragon_frames_are_transparent_and_loaded_for_each_animation(self):
        for direction in ("up", "down", "left", "right"):
            with self.subTest(direction=direction):
                frames = _load_dragon_frames(direction)
                self.assertEqual(len(frames), 3)
                self.assertTrue(all(frame.get_size() == (192, 128) for frame in frames))
                self.assertTrue(any(frame.get_at((0, 0)).a == 0 for frame in frames))

        attack_frames = _load_dragon_frames("right", attacking=True)
        self.assertEqual(len(attack_frames), 7)
        self.assertEqual(attack_frames[0].get_at((0, 0)).a, 0)

    def test_dragon_draw_uses_directional_sprite_animation(self):
        mob = Mob("Dragon", 100, 100, 30, (207, 72, 46), 100, 10, 100, boss=True)
        surface = pygame.Surface((300, 240))
        with patch("rendering._dragon_frame", return_value=pygame.Surface((192, 128), pygame.SRCALPHA)) as dragon_frame, patch(
            "rendering.pygame.transform.smoothscale", wraps=pygame.transform.smoothscale
        ) as smoothscale:
            draw_mob(surface, mob, 0)

        dragon_frame.assert_called_once_with("right", 0, 0.0, attacking=False, attack_timer=0.0)
        self.assertEqual(smoothscale.call_args.args[1], (260, 173))

    def test_dragon_sprite_scaling_is_cached_between_frames(self):
        mob = Mob("Dragon", 100, 100, 30, (207, 72, 46), 100, 10, 100, boss=True)
        surface = pygame.Surface((300, 240))
        frame = pygame.Surface((192, 128), pygame.SRCALPHA)
        with patch("rendering._dragon_frame", return_value=frame), patch(
            "rendering.pygame.transform.smoothscale", wraps=pygame.transform.smoothscale
        ) as smoothscale:
            draw_mob(surface, mob, 0)
            draw_mob(surface, mob, 0.1)

        smoothscale.assert_called_once_with(frame, (260, 173))

    def test_dragon_spawns_five_levels_above_the_hero(self):
        dragon = Mob.for_zone("nether", 30, 0, 0)

        self.assertEqual(dragon.level, 35)
        self.assertEqual(dragon.max_hp, 4380)
        self.assertEqual(dragon.attack, 120)

    def test_dragon_flight_animation_advances_at_a_relaxed_pace(self):
        frames = _load_dragon_frames("down")
        self.assertIs(_dragon_frame("down", 0, 0), frames[0])
        self.assertIs(_dragon_frame("down", 0.6, 0), frames[0])
        self.assertIs(_dragon_frame("down", 1.0, 0), frames[1])

    def test_dragon_chases_heroes_across_the_netherworld(self):
        dragon = Mob("Dragon", 0, 0, 30, (207, 72, 46), 100, 10, 100, boss=True)
        regular_mob = Mob("Goblin", 0, 0, 1, (88, 148, 75), 100, 10, 100)

        dragon.update(1, 600, 0, 0)
        regular_mob.update(1, 120, 0, 0)

        self.assertEqual(dragon.x, 120)
        self.assertEqual(regular_mob.x, 45)

    def test_dragon_attacks_after_chasing_a_distant_hero(self):
        dragon = Mob("Dragon", 600, 0, 35, (207, 72, 46), 100, 10, 100, boss=True)

        damage = 0
        for _ in range(6):
            damage = dragon.update(1, 0, 0, 0)
            if damage:
                break

        self.assertEqual(damage, dragon.attack)
        self.assertLessEqual(dragon.x, 110)

    def test_regular_mobs_track_walking_and_attack_states(self):
        mob = Mob("Goblin", 0, 0, 1, (88, 148, 75), 100, 10, 100)

        self.assertEqual(mob.update(0.2, 100, 0, 0), 0)
        self.assertTrue(mob.walking)
        self.assertEqual(mob.attack_timer, 0)
        self.assertEqual(mob.update(0.1, mob.x + 20, mob.y, 0), mob.attack)
        self.assertFalse(mob.walking)
        self.assertGreater(mob.attack_timer, 0)

    def test_goblin_and_orc_walk_and_attack_sprites_load_transparently(self):
        for mob_name in ("Goblin", "Orc"):
            for action, direction in (("idle", "right"), ("walk", "down"), ("attack", "left")):
                with self.subTest(mob=mob_name, action=action, direction=direction):
                    frames = _load_mob_sprite_frames(mob_name, action, direction)
                    self.assertTrue(frames)
                    for frame in frames:
                        self.assertLessEqual(frame.get_width(), 48)
                        self.assertLessEqual(frame.get_height(), 48)
                        alpha_values = [
                            frame.get_at((x, y)).a
                            for x in range(frame.get_width())
                            for y in range(frame.get_height())
                        ]
                        self.assertIn(0, alpha_values)
                        self.assertTrue(any(alpha > 0 for alpha in alpha_values))

    def test_orc_attack_background_is_transparent_at_every_edge(self):
        attack_paths = sorted((PROJECT_ROOT / "mobs" / "Orc").glob("goblin attack *.png"))
        self.assertEqual(len(attack_paths), 4)
        for path in attack_paths:
            with self.subTest(frame=path.name):
                image = _strip_edge_connected_background(pygame.image.load(str(path)))
                width, height = image.get_size()
                edge_pixels = (
                    [(x, 0) for x in range(width)]
                    + [(x, height - 1) for x in range(width)]
                    + [(0, y) for y in range(height)]
                    + [(width - 1, y) for y in range(height)]
                )
                self.assertTrue(all(image.get_at(position).a == 0 for position in edge_pixels))

    def test_mobs_chase_and_attack_after_being_hit_outside_sight_range(self):
        mob = Mob("Goblin", 280, 0, 1, (88, 148, 75), 100, 10, 100)
        self.assertEqual(mob.update(0.1, 0, 0, 0), 0)
        self.assertFalse(mob.walking)
        self.assertEqual(mob.x, 280)

        mob.receive_hit(1)
        self.assertEqual(mob.update(0.1, 0, 0, 0), 0)
        self.assertTrue(mob.walking)
        self.assertLess(mob.x, 280)

        damage = 0
        for _ in range(10):
            damage = mob.update(1, 0, 0, 0)
            if damage:
                break
        self.assertEqual(damage, mob.attack)
        self.assertGreater(mob.attack_timer, 0)

    def test_regular_mobs_respawn_after_the_last_mob_is_defeated(self):
        game = object.__new__(GreatOakGame)
        game._update_background_music = unittest.mock.Mock()
        game.hero = Hero("MiraVale", "Warrior")
        mob = Mob("Goblin", 400, 300, 1, (88, 148, 75), 1, 1, 1)
        game.mobs = [mob]
        game.zone_key = "forest"
        game.spawn_clock = 0
        game.dragon_respawn_at = 0
        game.quest = None
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()
        game._roll_mob_drops = unittest.mock.Mock(return_value=(0, []))

        game._apply_attack_hit(mob, 1)

        self.assertEqual(game.spawn_clock, MOB_RESPAWN_INTERVAL)
        game.tick = 0
        game.screen_name = "game"
        game.modal = "menu"
        game.attack_cooldown = 0
        game.invulnerability = 0
        game.fishing_until = 0
        game.projectiles = []
        game.player_x = VIEW_W / 2
        game.player_y = TOP + VIEW_H / 2
        game.player_hit_timer = 0
        game.last_autosave = 0
        with patch("main.pygame.key.get_pressed", return_value=unittest.mock.Mock()):
            game.update(1 / 60)

        self.assertEqual(len(game.mobs), 1)

    def test_draw_mob_uses_walk_and_attack_sprites(self):
        surface = pygame.Surface((200, 160), pygame.SRCALPHA)
        mob = Mob("Goblin", 80, 80, 1, (88, 148, 75), 100, 10, 100)
        mob.walking = True
        with patch("rendering._load_mob_sprite_frames", return_value=[pygame.Surface((24, 24), pygame.SRCALPHA)]) as load_frames:
            draw_mob(surface, mob, 0)
        self.assertEqual(load_frames.call_args.args[:2], ("Goblin", "walk"))

        mob.walking = False
        mob.attack_timer = 0.2
        with patch("rendering._load_mob_sprite_frames", return_value=[pygame.Surface((24, 24), pygame.SRCALPHA)]) as load_frames:
            draw_mob(surface, mob, 0)
        self.assertEqual(load_frames.call_args.args[:2], ("Goblin", "attack"))

    def test_dragon_attack_plays_toward_the_hero(self):
        mob = Mob("Dragon", 100, 100, 30, (207, 72, 46), 100, 10, 100, boss=True)
        self.assertEqual(mob.update(0.1, 80, 100, 0), mob.attack)
        self.assertEqual(mob.attack_direction, "left")
        self.assertEqual(mob.attack_timer, 0.7)
        mob.update(0.2, 80, 100, 0.1)

        surface = pygame.Surface((300, 240))
        with patch("rendering._dragon_frame", return_value=pygame.Surface((192, 128), pygame.SRCALPHA)) as dragon_frame:
            draw_mob(surface, mob, 1.0)

        self.assertEqual(dragon_frame.call_args.args[:2], ("left", 1.0))
        self.assertEqual(dragon_frame.call_args.args[2], mob.phase)
        self.assertTrue(dragon_frame.call_args.kwargs["attacking"])
        self.assertAlmostEqual(dragon_frame.call_args.kwargs["attack_timer"], 0.5)

    def test_hub_map_asset_loads_from_places_folder(self):
        hub_map = _load_hub_map()
        self.assertIsNotNone(hub_map)
        self.assertEqual(hub_map.get_size(), (1294, 816))

    def test_village_displays_supplied_map(self):
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "village", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(_load_hub_map(), (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_farm_map_asset_loads_from_places_folder(self):
        farm_map = _load_farm_map()
        self.assertIsNotNone(farm_map)
        self.assertEqual(farm_map.get_size(), (1312, 816))

    def test_farm_plot_anchors_match_map_beds(self):
        self.assertEqual(FARM_PLOT_ANCHORS, ((256, 427), (343, 427), (430, 427), (523, 427)))

    def test_planted_and_grown_crops_draw_at_each_bed_bottom(self):
        crop_image = pygame.Surface((26, 26), pygame.SRCALPHA)
        for grown, planted_at, now in ((False, 100, 101), (True, 100, 220)):
            for index, (x, y) in enumerate(FARM_PLOT_ANCHORS):
                with self.subTest(grown=grown, plot=index):
                    game = object.__new__(GreatOakGame)
                    game.zone_key = "farm"
                    game.tick = 0
                    game.screen = unittest.mock.Mock()
                    game.small_font = unittest.mock.Mock()
                    game.small_font.render.return_value = pygame.Surface((32, 12))
                    game.farm_plots = {index: {"planted_at": planted_at, "seed": "wheat_seed"}}
                    game._objects_in_zone = lambda index=index, x=x, y=y: [("farm", f"Crop Plot {index + 1}", x, y)]

                    with patch("main.time.time", return_value=now), patch("main._load_farm_crop_image", return_value=crop_image) as load_image, patch("main.pygame.draw.rect"):
                        game._draw_objects()

                    load_image.assert_called_once_with("wheat", grown)
                    crop_rect = game.screen.blit.call_args_list[0].args[1]
                    self.assertEqual(crop_rect.midbottom, (x, y + FARM_CROP_BASE_OFFSET))

    def test_farm_displays_supplied_map(self):
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "farm", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(_load_farm_map(), (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_cave_map_asset_loads_from_caves_folder(self):
        cave_map = _load_cave_map()
        self.assertIsNotNone(cave_map)
        self.assertEqual(cave_map.get_size(), (1424, 750))

    def test_netherworld_map_asset_loads_from_places_folder(self):
        nether_map = _load_netherworld_map()
        self.assertIsNotNone(nether_map)
        self.assertGreater(nether_map.get_width(), 0)
        self.assertGreater(nether_map.get_height(), 0)

    def test_netherworld_displays_supplied_map(self):
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "nether", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(_load_netherworld_map(), (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_capital_map_asset_loads_from_places_folder(self):
        capital_map = _load_capital_map()
        self.assertIsNotNone(capital_map)
        self.assertGreater(capital_map.get_width(), 0)
        self.assertGreater(capital_map.get_height(), 0)

    def test_capital_displays_supplied_map(self):
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "capital", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(_load_capital_map(), (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_church_map_asset_loads_from_places_folder(self):
        church_map = _load_church_map()
        self.assertIsNotNone(church_map)
        self.assertGreater(church_map.get_width(), 0)
        self.assertGreater(church_map.get_height(), 0)

    def test_church_displays_supplied_map(self):
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "church", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(_load_church_map(), (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_county_map_asset_loads_from_places_folder(self):
        county_map = _load_county_map()
        self.assertIsNotNone(county_map)
        self.assertGreater(county_map.get_width(), 0)
        self.assertGreater(county_map.get_height(), 0)

    def test_county_has_traveler_merchant_and_sellable_farm_port_goods(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.hero.inventory = {"fish": 2, "milk": 1, "iron_sword": 1, "health_potion": 1}
        self.assertIn(("traveler_merchant", "Traveler Merchant", 680, TOP + 420), game._objects_in_zone())
        self.assertGreater(game._traveler_merchant_buy_price("fish"), 0)
        self.assertGreater(game._traveler_merchant_buy_price("milk"), 0)
        self.assertEqual(game._traveler_merchant_buy_price("iron_sword"), 0)
        self.assertEqual(game._traveler_merchant_buy_price("health_potion"), 0)
        self.assertEqual(game._traveler_merchant_buy_price("wheat_seed"), 0)

    def test_traveler_merchant_sells_farm_and_port_goods_and_sell_all(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.hero.gold = 50
        game.hero.inventory = {"fish": 2, "milk": 1, "egg": 3, "iron_sword": 1, "wheat": 2}

        earned = game.sell_traveler_merchant_item("fish", 2)
        self.assertGreater(earned, 0)
        self.assertEqual(game.hero.inventory.get("fish", 0), 0)
        self.assertEqual(game.hero.gold, 50 + earned)

        sold_total, sold_count = game.sell_all_traveler_merchant_items()
        self.assertGreater(sold_total, 0)
        self.assertGreater(sold_count, 0)
        self.assertEqual(game.hero.inventory.get("milk", 0), 0)
        self.assertEqual(game.hero.inventory.get("egg", 0), 0)
        self.assertEqual(game.hero.inventory.get("wheat", 0), 0)
        self.assertEqual(game.hero.inventory.get("iron_sword", 0), 1)

    def test_traveler_merchant_buys_only_crops_and_trade_goods(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero(
            "MiraVale",
            "Warrior",
            inventory={
                "iron_sword": 1, "health_potion": 2, "ruby_ring": 1,
                "glow_mushroom": 1, "milk": 1, "wheat": 3, "wheat_seed": 2,
            },
        )
        game.hero.owned_weapons.clear()
        game.hero.equipment["weapon"] = "iron_sword"
        game.hero.owned_weapons.append("iron_sword")
        game.save_game = unittest.mock.Mock()

        sellable = {item_id for item_id, _, _ in game._traveler_merchant_sellable_items()}
        self.assertEqual(sellable, {"milk", "wheat"})
        self.assertNotIn("wheat_seed", sellable)
        total, count = game.sell_all_traveler_merchant_items()

        self.assertEqual((total, count), (60, 4))
        self.assertEqual(
            game.hero.inventory,
            {
                "iron_sword": 1, "health_potion": 2, "ruby_ring": 1,
                "glow_mushroom": 1, "wheat_seed": 2,
            },
        )
        self.assertEqual(game.hero.equipment["weapon"], "iron_sword")
        self.assertEqual(game.hero.owned_weapons, ["iron_sword"])
        game.save_game.assert_called_once()

    def test_traveler_merchant_rejects_direct_sale_of_protected_items(self):
        protected_items = ("iron_sword", "health_potion", "ruby_ring", "glow_mushroom")
        game = object.__new__(GreatOakGame)
        game.hero = Hero(
            "MiraVale",
            "Warrior",
            inventory={item_id: 1 for item_id in protected_items},
        )
        game.save_game = unittest.mock.Mock()
        original_gold = game.hero.gold

        for item_id in protected_items:
            with self.subTest(item_id=item_id):
                with self.assertRaises(ValueError):
                    game.sell_traveler_merchant_item(item_id)
                self.assertEqual(game._traveler_merchant_buy_price(item_id), 0)

        self.assertEqual(game.hero.inventory, {item_id: 1 for item_id in protected_items})
        self.assertEqual(game.hero.gold, original_gold)
        game.save_game.assert_not_called()

    def test_traveler_merchant_pages_through_all_sellable_items(self):
        pygame.font.init()
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "traveler_merchant"
        game.merchant_page = 0
        sellable_goods = ("milk", "egg", "wool", "fish", "seaweed", "crop", "wheat")
        game.hero = Hero("MiraVale", "Warrior", inventory={item_id: 1 for item_id in sellable_goods})
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = pygame.font.Font(None, 24)
        game.body_font = pygame.font.Font(None, 18)
        game.small_font = pygame.font.Font(None, 16)
        game.tiny_font = pygame.font.Font(None, 12)

        first_page, page_count = game._traveler_merchant_page_items()
        self.assertEqual(page_count, 2)
        self.assertEqual(len(first_page), 5)
        game._draw_modal()

        game._mouse_click((850, 548))

        second_page, page_count = game._traveler_merchant_page_items()
        self.assertEqual(game.merchant_page, 1)
        self.assertEqual(page_count, 2)
        self.assertEqual(len(second_page), 2)

    def test_traveler_merchant_cannot_sell_stacked_equipment(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior", inventory={"iron_sword": 2})
        game.hero.owned_weapons.clear()
        game.hero.equipment["weapon"] = "iron_sword"
        game.hero.owned_weapons.append("iron_sword")
        game.save_game = unittest.mock.Mock()

        with self.assertRaises(ValueError):
            game.sell_traveler_merchant_item("iron_sword")

        self.assertEqual(game.hero.inventory["iron_sword"], 2)
        self.assertEqual(game.hero.equipment["weapon"], "iron_sword")
        self.assertEqual(game._pack_items()["iron_sword"], 2)
        self.assertEqual(game.hero.owned_weapons, ["iron_sword"])
        game.save_game.assert_not_called()

    def test_inventory_filters_organize_items_and_keep_seeds_visible(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "inventory"
        game.inventory_page = 0
        game.inventory_category = "items"
        game.hero = Hero(
            "MiraVale",
            "Warrior",
            inventory={"iron_sword": 1, "health_potion": 1, "herb": 1, "milk": 1, "wheat": 2, "wheat_seed": 3},
        )

        item_ids = {item_id for item_id, _ in game._inventory_items()}
        self.assertTrue({"iron_sword", "health_potion", "herb"} <= item_ids)
        self.assertFalse({"milk", "wheat", "wheat_seed"} & item_ids)

        game._mouse_click((158 + 5 * 116 + 10, 194))
        crop_items = dict(game._inventory_items())
        self.assertEqual(crop_items, {"wheat": 2, "wheat_seed": 3})

        game._mouse_click((158 + 4 * 116 + 10, 194))
        goods_items = dict(game._inventory_items())
        self.assertEqual(goods_items, {"milk": 1})

    def test_county_displays_supplied_map(self):
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "county", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(_load_county_map(), (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_port_map_asset_loads_and_displays(self):
        port_map = _load_port_map()
        self.assertIsNotNone(port_map)
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "port", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(port_map, (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_port_arrival_uses_walkway_and_sea_blocks_movement(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "county"
        game.hero = Hero("MiraVale", "Warrior")
        game.player_x = game.player_y = 0
        game.walk_phase = 0.0
        game.facing = 1
        game.spawn_zone_mobs = unittest.mock.Mock()
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        game.change_zone(Exit("east", "port", "Sea Port"))

        self.assertEqual((game.player_x, game.player_y), (68, TOP + 210))
        self.assertTrue(_port_walkable(game.player_x, game.player_y))

        game.hero.stamina = 0
        keys = {key: False for key in (pygame.K_d, pygame.K_RIGHT, pygame.K_a, pygame.K_LEFT, pygame.K_s, pygame.K_DOWN, pygame.K_w, pygame.K_UP, pygame.K_LSHIFT, pygame.K_RSHIFT)}
        keys[pygame.K_d] = True
        game._handle_movement(keys, 0.5)
        self.assertGreater(game.player_x, 68)
        self.assertEqual(game.player_direction, "right")

        no_movement = dict.fromkeys(keys, False)
        game._handle_movement(no_movement, 0.5)
        self.assertEqual(game.player_direction, "right")

        game.player_x, game.player_y = 150, TOP + 210
        keys[pygame.K_d] = False
        keys[pygame.K_s] = True
        game._handle_movement(keys, 1.0)
        self.assertEqual((game.player_x, game.player_y), (150, TOP + 210))

    def test_port_fisher_is_lower_on_the_dock(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "port"

        fisher = next(item for item in game._objects_in_zone() if item[1] == "Fisher")

        self.assertEqual(fisher[2:], (795, TOP + 410))
        self.assertTrue(_port_walkable(fisher[2], fisher[3]))

    def test_map_structures_block_heroes_but_main_paths_remain_open(self):
        samples = (
            ("village", (350, TOP + 170), (465, TOP + 280)),
            ("farm", (160, TOP + 100), (460, TOP + 320)),
            ("capital", (460, TOP + 180), (465, TOP + VIEW_H - 60)),
            ("church", (400, TOP + 200), (330, TOP + 500)),
            ("county", (150, TOP + 200), (460, TOP + 300)),
            ("plains", (40, TOP + 440), (460, TOP + 220)),
            ("forest", (70, TOP + 170), (465, TOP + 300)),
            ("mountain", (150, TOP + 200), (465, TOP + VIEW_H - 60)),
        )
        for zone, blocked_point, path_point in samples:
            with self.subTest(zone=zone):
                self.assertIn(zone, MAP_BARRIERS)
                self.assertFalse(_map_walkable(zone, *blocked_point))
                self.assertTrue(_map_walkable(zone, *path_point))
        self.assertTrue(_map_walkable("village", 800, TOP + 450))

    def test_nether_ground_is_walkable_but_mountains_remain_blocked(self):
        self.assertEqual(len(MAP_BARRIERS["nether"]), 1)
        self.assertFalse(_map_walkable("nether", 450, TOP + 100))
        for ground_point in (
            (100, TOP + 300),
            (250, TOP + 350),
            (450, TOP + 280),
            (750, TOP + 300),
            (500, TOP + 430),
        ):
            with self.subTest(ground_point=ground_point):
                self.assertTrue(_map_walkable("nether", *ground_point))

    def test_every_zone_entry_spawns_on_walkable_ground(self):
        for source, zone in ZONES.items():
            for gate in zone.exits:
                if gate.destination == "port":
                    position = (68, TOP + 210)
                elif source == "nether" and gate.destination == "church":
                    position = (820, TOP + 373)
                elif gate.side == "north":
                    position = (VIEW_W / 2, TOP + VIEW_H - 48)
                elif gate.side == "south":
                    position = (VIEW_W / 2, TOP + 55)
                elif gate.side == "west":
                    position = (VIEW_W - 65, TOP + VIEW_H / 2)
                elif gate.side == "east":
                    position = (68, TOP + VIEW_H / 2)
                else:
                    position = (VIEW_W / 2, TOP + VIEW_H - 70)
                with self.subTest(source=source, destination=gate.destination, side=gate.side):
                    self.assertTrue(_map_walkable(gate.destination, *position))

    def test_plains_map_asset_loads_and_displays(self):
        plains_map = _load_plains_map()
        self.assertIsNotNone(plains_map)
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "plains", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(plains_map, (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_woods_map_asset_loads_and_displays_in_forest(self):
        woods_map = _load_woods_map()
        self.assertIsNotNone(woods_map)
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "forest", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(woods_map, (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_mountains_map_asset_loads_and_displays_in_mountain_zone(self):
        mountains_map = _load_mountains_map()
        self.assertIsNotNone(mountains_map)
        surface = pygame.Surface((930, 686))
        draw_landscape(surface, "mountain", 930, 92, 594, 0)
        expected = pygame.transform.smoothscale(mountains_map, (930, 594))
        self.assertEqual(surface.get_at((465, 389)), expected.get_at((465, 297)))

    def test_capital_map_portal_is_lower_clickable_and_not_animated(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "capital"
        game.tick = 0
        game.screen = pygame.Surface((930, 686))
        game.small_font = unittest.mock.Mock()
        game.small_font.render.return_value = pygame.Surface((64, 12))
        portal = next(item for item in game._objects_in_zone() if item[0] == "portal_church")
        self.assertEqual(portal[2:], (570, TOP + 550))

        with patch("main.pygame.draw.ellipse") as draw_ellipse, patch("main.draw_named_npc") as draw_named_npc:
            game._draw_objects()

        draw_ellipse.assert_not_called()
        self.assertFalse(any(call.args[1:3] == (portal[2], portal[3]) for call in draw_named_npc.call_args_list))
        game.small_font.render.assert_any_call("Monument Portal", True, unittest.mock.ANY)

        game.player_x, game.player_y = portal[2:]
        game.hero = Hero("MiraVale", "Warrior")
        game.change_zone = unittest.mock.Mock()
        game.interact()
        game.change_zone.assert_called_once()
        self.assertEqual(game.change_zone.call_args.args[0].destination, "church")

    def test_church_portals_use_map_art_and_bishop_is_lowered(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "church"
        game.tick = 0
        game.screen = pygame.Surface((930, 686))
        game.small_font = unittest.mock.Mock()
        game.small_font.render.return_value = pygame.Surface((64, 12))
        objects = game._objects_in_zone()
        portals = [item for item in objects if item[0].startswith("portal")]
        bishop = next(item for item in objects if item[1] == "Bishop")
        self.assertEqual([item[2:] for item in portals], [(700, TOP + 373), (820, TOP + 373)])
        self.assertEqual(bishop[2:], (330, TOP + 500))

        with patch("main.pygame.draw.ellipse") as draw_ellipse, patch("main.draw_named_npc") as draw_named_npc:
            game._draw_objects()

        draw_ellipse.assert_not_called()
        self.assertFalse(any(call.args[1:3] == portals[0][2:] for call in draw_named_npc.call_args_list))
        self.assertFalse(any(call.args[1:3] == portals[1][2:] for call in draw_named_npc.call_args_list))
        self.assertIn(unittest.mock.call("Portal to Capital", True, unittest.mock.ANY), game.small_font.render.call_args_list)
        self.assertIn(unittest.mock.call("Netherworld Portal", True, unittest.mock.ANY), game.small_font.render.call_args_list)
        self.assertIn(unittest.mock.call("Bishop", True, unittest.mock.ANY), game.small_font.render.call_args_list)

        game.hero = Hero("MiraVale", "Warrior", level=30)
        game.player_x, game.player_y = portals[1][2:]
        game.change_zone = unittest.mock.Mock()
        game.interact()
        game.change_zone.assert_called_once()
        self.assertEqual(game.change_zone.call_args.args[0].destination, "nether")

    def test_slime_frames_strip_white_background(self):
        sprite = pygame.Surface((12, 12), pygame.SRCALPHA)
        sprite.fill((255, 255, 255, 255))
        pygame.draw.ellipse(sprite, (0, 255, 0, 255), (2, 3, 8, 6))

        cleaned = _strip_background(sprite)

        self.assertEqual(cleaned.get_at((0, 0))[3], 0)
        self.assertEqual(cleaned.get_at((6, 5))[3], 255)
        self.assertTrue(_load_slime_frames())

    def test_background_stripping_preserves_pixel_tolerance_and_existing_alpha(self):
        sprite = pygame.Surface((4, 1), pygame.SRCALPHA)
        sprite.set_at((0, 0), (255, 255, 255, 255))
        sprite.set_at((1, 0), (243, 243, 243, 255))
        sprite.set_at((2, 0), (242, 255, 255, 255))
        sprite.set_at((3, 0), (0, 200, 20, 0))

        cleaned = _strip_background(sprite, tolerance=12)

        self.assertEqual(cleaned.get_at((0, 0))[3], 0)
        self.assertEqual(cleaned.get_at((1, 0))[3], 0)
        self.assertEqual(cleaned.get_at((2, 0))[3], 255)
        self.assertEqual(cleaned.get_at((3, 0))[3], 0)

    def test_slime_animation_frames_have_transparent_backgrounds(self):
        frames = _load_slime_frames()

        self.assertEqual(len(frames), 8)
        for frame in frames:
            width, height = frame.get_size()
            for position in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
                self.assertEqual(frame.get_at(position)[3], 0)
            self.assertGreater(pygame.mask.from_surface(frame).count(), 0)

    def test_blue_and_red_slime_assets_load_as_cropped_animations(self):
        for variant in ("Blue Slime", "Red Slime"):
            with self.subTest(variant=variant):
                frames = _load_slime_frames(variant)
                self.assertEqual(len(frames), 8)
                self.assertTrue(all(frame.get_size() == (42, 28) for frame in frames))
                for frame in frames:
                    self.assertGreater(pygame.mask.from_surface(frame).count(), 0)
                    for position in ((0, 0), (41, 0), (0, 27), (41, 27)):
                        self.assertEqual(frame.get_at(position).a, 0)

    def test_farm_livestock_is_on_the_farm(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "farm"
        objects = game._objects_in_zone()
        plots = [(x, y) for kind, _, x, y in objects if kind == "farm"]
        livestock = next((x, y) for kind, label, x, y in objects if label == "Livestock")

        self.assertEqual(plots, list(FARM_PLOT_ANCHORS))
        self.assertEqual(livestock, FARM_LIVESTOCK_ANCHOR)

    def test_village_npcs_have_character_shapes_and_labels(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "village"
        game.tick = 0
        game.screen = pygame.Surface((930, 686))
        game.small_font = unittest.mock.Mock()
        game.small_font.render.return_value = pygame.Surface((64, 12))
        game._objects_in_zone = lambda: [("quest", "Guild Master", 250, 392)]
        with patch("main.draw_named_npc") as draw_named_npc:
            game._draw_objects()
        draw_named_npc.assert_called_once_with(game.screen, 250, 392, game.tick, "Guild Master", "village", unittest.mock.ANY)
        game.small_font.render.assert_any_call("GUILD MASTER", True, unittest.mock.ANY)

    def test_every_village_npc_uses_a_hub_map_anchor(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "village"
        objects = game._objects_in_zone()
        npcs = {label: (x, y) for _, label, x, y in objects}
        self.assertEqual(set(npcs), set(VILLAGE_NPC_ANCHORS))
        for name, (x_ratio, y_ratio) in VILLAGE_NPC_ANCHORS.items():
            self.assertEqual(npcs[name], (round(VIEW_W*x_ratio), TOP+round(VIEW_H*y_ratio)))

    def test_registration_form_accepts_email_text(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "welcome"
        game.focused = ""
        game.form_fields = {"email": ""}
        with patch("main.pygame.key.start_text_input"), patch("main.pygame.key.stop_text_input"), patch("main.pygame.key.set_text_input_rect"):
            game._set_screen("register", "email")
            game.handle_event(pygame.event.Event(pygame.TEXTINPUT, text="hero@example.com"))
        self.assertEqual(game.form_fields["email"], "hero@example.com")

    def test_registration_ignores_key_events_without_unicode(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "register"
        game.selected_class = "Warrior"
        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT, unicode="", mod=0))
        self.assertEqual(game.selected_class, "Warrior")

    def test_number_keys_use_health_mana_and_stamina_potions(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.hero = Hero(
            "MiraVale",
            "Warrior",
            hp=40,
            mp=5,
            stamina=10,
            inventory={"health_potion": 1, "mana_potion": 1, "stamina_potion": 1},
        )
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        for key in (pygame.K_1, pygame.K_2, pygame.K_3):
            game._key_down(pygame.event.Event(pygame.KEYDOWN, key=key, unicode="", mod=0))

        self.assertEqual((game.hero.hp, game.hero.mp, game.hero.stamina), (85, 23, 85))
        self.assertFalse(game.hero.inventory)
        self.assertEqual(game.save_game.call_count, 3)

    def test_health_and_mana_potion_carry_limits_apply_to_adds_and_loaded_saves(self):
        hero = Hero(
            "MiraVale",
            "Warrior",
            inventory={"health_potion": 29, "mana_potion": 19},
        )

        self.assertEqual(hero.add_item("health_potion", 5), 1)
        self.assertEqual(hero.add_item("mana_potion", 5), 1)
        self.assertEqual(hero.inventory["health_potion"], 30)
        self.assertEqual(hero.inventory["mana_potion"], 20)

        loaded = Hero.from_dict({
            "username": "MiraVale",
            "hero_class": "Warrior",
            "inventory": {"health_potion": 100, "mana_potion": 100},
        })
        self.assertEqual(loaded.inventory["health_potion"], 30)
        self.assertEqual(loaded.inventory["mana_potion"], 20)

    def test_potion_purchase_is_rejected_at_carry_limit_without_spending_gold(self):
        for item_id, capacity in (("health_potion", 30), ("mana_potion", 20)):
            with self.subTest(item_id=item_id):
                hero = Hero("MiraVale", "Warrior", gold=1000, inventory={item_id: capacity})

                with self.assertRaisesRegex(ShopError, f"maximum of {capacity}"):
                    purchase(hero, item_id)

                self.assertEqual(hero.gold, 1000)
                self.assertEqual(hero.inventory[item_id], capacity)

    def test_mage_cannot_consume_stamina_potion(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Mage", inventory={"stamina_potion": 1})
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        game.use_item("stamina_potion")

        self.assertEqual(game.hero.inventory.get("stamina_potion"), 1)
        game.save_game.assert_not_called()

    def test_login_opens_hero_choice_with_independent_class_progress(self):
        game = object.__new__(GreatOakGame)
        user = unittest.mock.Mock(id=1, username="MiraVale")
        game.database = unittest.mock.Mock()
        game.database.authenticate.return_value = user
        game.database.load_game.return_value = json.dumps({
            "hero": Hero("MiraVale", "Warrior", level=4, experience=25, gold=230).to_dict(),
            "zone": "capital",
            "player_x": 340,
            "player_y": TOP + 420,
            "farm_plots": {"0": 1700000000.0},
            "dragon_respawn_at": 1700000300.0,
        })
        game.form_fields = {"identifier": "MiraVale", "password": "secret"}
        game.screen_name = "game"
        game._set_screen = unittest.mock.Mock()
        game.spawn_zone_mobs = unittest.mock.Mock()
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        game.submit_login()
        self.assertEqual(game.modal, "hero_select")
        game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2, unicode="2", mod=0))

        self.assertEqual(game.hero.hero_class, "Mage")
        self.assertEqual(game.hero.level, 1)
        self.assertEqual(game.hero.experience, 0)
        self.assertEqual(game.hero.gold, 80)
        self.assertEqual(game.modal, "")
        self.assertEqual(game.save_game.call_count, 2)

    def test_character_progress_and_world_state_are_saved_separately(self):
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db")
            user = database.register("MiraVale", "mira@example.com", "long-pass-123", "", "Warrior")
            game = object.__new__(GreatOakGame)
            game.database = database
            game.user = user
            game.hero = Hero(user.username, "Warrior", level=4, experience=25, gold=230)
            game.character_saves = {}
            game.zone_key = "capital"
            game.player_x, game.player_y = 340, TOP + 420
            game.dragon_respawn_at = 1_700_000_300.0
            game.quest = None
            game.farm_plots = {0: 1_700_000_000.0}
            game.modal = "hero_select"
            game.spawn_zone_mobs = unittest.mock.Mock()
            game.notify = unittest.mock.Mock()

            game.save_game()
            game._choose_hero_class("Mage")
            self.assertEqual((game.hero.level, game.hero.experience), (1, 0))
            game.hero.gain_experience(250)
            game.hero.gold = 500
            game.zone_key = "farm"
            game.player_x, game.player_y = 500, 420
            game.farm_plots = {2: 1_700_000_100.0}
            game.save_game()

            game._choose_hero_class("Warrior")
            self.assertEqual((game.hero.level, game.hero.experience, game.hero.gold), (4, 25, 230))
            self.assertEqual((game.zone_key, game.player_x, game.player_y), ("capital", 340, TOP + 420))
            self.assertEqual(game.farm_plots, {0: 1_700_000_000.0})

            game._choose_hero_class("Mage")
            self.assertEqual((game.hero.level, game.hero.experience, game.hero.gold), (2, 150, 500))
            self.assertEqual((game.zone_key, game.player_x, game.player_y), ("farm", 500, 420))
            self.assertEqual(game.farm_plots, {2: 1_700_000_100.0})

            saved = json.loads(database.load_game(user.id))
            self.assertEqual(set(saved["characters"]), {"Warrior", "Mage"})
            self.assertEqual(saved["active_character"], "Mage")

    def test_continue_relocates_saved_hero_out_of_barrier(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "capital"

        game._restore_player_position({"player_x": 465, "player_y": TOP + 180})

        self.assertEqual((game.player_x, game.player_y), SAFE_ZONE_SPAWNS["capital"])
        self.assertTrue(_map_walkable("capital", game.player_x, game.player_y))

    def test_continue_uses_safe_zone_spawn_for_old_saves_without_position(self):
        game = object.__new__(GreatOakGame)
        for zone, spawn in SAFE_ZONE_SPAWNS.items():
            with self.subTest(zone=zone):
                game.zone_key = zone
                game._restore_player_position({})
                self.assertEqual((game.player_x, game.player_y), spawn)
                self.assertTrue(_map_walkable(zone, game.player_x, game.player_y))

    def test_escape_closes_hero_choice_and_keeps_current_class(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "hero_select"
        game.hero = Hero("MiraVale", "Warrior")
        game.save_game = unittest.mock.Mock()

        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0))

        self.assertEqual(game.modal, "")
        self.assertEqual(game.hero.hero_class, "Warrior")
        game.save_game.assert_called_once()

    def test_hero_choice_modal_renders_class_cards(self):
        pygame.font.init()
        game = object.__new__(GreatOakGame)
        game.modal = "hero_select"
        game.hero = Hero("MiraVale", "Warrior")
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = pygame.font.Font(None, 24)
        game.small_font = pygame.font.Font(None, 16)

        game._draw_modal()

        self.assertEqual(game.screen.get_at((180, 300)), pygame.Color(42, 55, 51, 255))

    def test_legacy_wizard_class_name_loads_as_mage(self):
        hero = Hero.from_dict({"username": "MiraVale", "hero_class": "Wizard"})
        self.assertEqual(hero.hero_class, "Mage")

    def test_mage_hero_renders(self):
        draw_hero(pygame.Surface((100, 100)), Hero("MiraVale", "Mage"), 50, 50, 0, False, 1)

    def test_mage_basic_attack_uses_basic_attack_frames(self):
        frames = _load_mage_basic_attack_frames()
        self.assertEqual(len(frames), 2)
        for frame in frames:
            with self.subTest(frame=frame):
                self.assertLessEqual(max(frame.get_size()), HERO_RENDERED_SPRITE_SIZE)
                self.assertEqual(frame.get_at((0, 0)).a, 0)

        attack_frame = pygame.Surface((4, 4), pygame.SRCALPHA)
        attack_frame.fill((255, 0, 255, 255))
        screen = pygame.Surface((100, 100))
        with patch("rendering._load_mage_basic_attack_frames", return_value=[attack_frame]):
            draw_hero(
                screen,
                Hero("MiraVale", "Mage"),
                50,
                50,
                0,
                False,
                1,
                attacking=True,
                basic_attacking=True,
            )
        self.assertEqual(screen.get_at((50, 50)), (255, 0, 255, 255))

        screen.fill((0, 0, 0))
        with patch("rendering._load_mage_basic_attack_frames", return_value=[attack_frame]):
            draw_hero(
                screen,
                Hero("MiraVale", "Mage"),
                50,
                50,
                0,
                False,
                1,
                attacking=True,
                basic_attacking=False,
            )
        self.assertNotEqual(screen.get_at((50, 50)), (255, 0, 255, 255))

    def test_mage_skill_attack_uses_lightning_frames(self):
        frames = _load_mage_lightning_attack_frames()
        self.assertEqual(len(frames), 3)
        for frame in frames:
            with self.subTest(frame=frame):
                self.assertLessEqual(max(frame.get_size()), HERO_RENDERED_SPRITE_SIZE)
                self.assertEqual(frame.get_at((0, 0)).a, 0)

        attack_frame = pygame.Surface((4, 4), pygame.SRCALPHA)
        attack_frame.fill((255, 0, 255, 255))
        screen = pygame.Surface((100, 100))
        with patch("rendering._load_mage_lightning_attack_frames", return_value=[attack_frame]):
            draw_hero(
                screen,
                Hero("MiraVale", "Mage"),
                50,
                50,
                0,
                False,
                1,
                attacking=True,
                skill_attacking=True,
            )
        self.assertEqual(screen.get_at((50, 50)), (255, 0, 255, 255))

    def test_warrior_animation_assets_load_for_walking_and_swinging(self):
        walking = _load_warrior_animation_frames("walking", "right")
        swinging = _load_warrior_animation_frames("Swinging", "left")

        self.assertTrue(walking)
        self.assertTrue(swinging)
        self.assertTrue(all(frame.get_size() for frame in walking))
        self.assertTrue(all(frame.get_size() for frame in swinging))

    def test_directional_hero_walk_and_idle_assets_load_for_each_class(self):
        for hero_class in ("Warrior", "Mage", "Marksman"):
            for direction in ("up", "down", "left", "right"):
                with self.subTest(hero_class=hero_class, direction=direction):
                    walking_frames, idle_frame = _load_hero_animation_frames(hero_class, direction)
                    self.assertTrue(walking_frames)
                    self.assertIsNotNone(idle_frame)

    def test_mage_and_marksman_walk_and_idle_sprites_have_transparent_backgrounds(self):
        for hero_class in ("Mage", "Marksman"):
            walking_frames, idle_frame = _load_hero_animation_frames(hero_class, "down")
            for frame in walking_frames + [idle_frame]:
                with self.subTest(hero_class=hero_class):
                    alpha_values = [
                        frame.get_at((x, y)).a
                        for x in range(frame.get_width())
                        for y in range(frame.get_height())
                    ]
                    self.assertIn(0, alpha_values)
                    self.assertTrue(any(alpha > 0 for alpha in alpha_values))

    def test_warrior_idle_uses_down_walk_frame(self):
        frames = _load_warrior_animation_frames("walking", "down")
        self.assertTrue(frames)
        self.assertEqual(frames[0].get_size(), (58, 58))

    def test_warrior_swing_frames_keep_their_current_size(self):
        frames = _load_warrior_animation_frames("Swinging", "left")
        self.assertTrue(frames)
        self.assertTrue(all(frame.get_size() == (64, 64) for frame in frames))

    def test_marksman_and_mage_can_attack_from_long_range(self):
        for hero_class, distance in (("Marksman", 250), ("Mage", 300)):
            with self.subTest(hero_class=hero_class):
                game = object.__new__(GreatOakGame)
                game.hero = Hero("MiraVale", hero_class)
                if hero_class == "Mage":
                    game.hero.equipment["weapon"] = "angelic_staff"
                game.hero.mp = game.hero.max_mp
                game.attack_cooldown = 0
                game.player_x = game.player_y = 0
                mob = Mob("Target", distance, 0, 1, (0, 0, 0), 1000, 0, 0)
                game.mobs = [mob]
                game.notify = unittest.mock.Mock()
                game.facing = 1
                game.player_direction = "right"

                if hero_class == "Mage":
                    game._attack(skill_key="j")
                else:
                    game._attack()
                self.assertFalse(game.mage_basic_attacking)
                if hero_class in ("Mage", "Marksman"):
                    self.assertEqual(mob.hp, mob.max_hp)
                    game._update_projectiles(1.0)

                self.assertLess(mob.hp, mob.max_hp)

    def test_mage_lightning_range_and_marksman_close_range(self):
        attack_cases = (
            ("Mage", MAGE_LIGHTNING_RANGE, True),
            ("Mage", MAGE_LIGHTNING_RANGE + 1, False),
            ("Marksman", 10, True),
        )
        for hero_class, distance, should_hit in attack_cases:
            with self.subTest(hero_class=hero_class, distance=distance):
                game = object.__new__(GreatOakGame)
                game.hero = Hero("MiraVale", hero_class)
                if hero_class == "Mage":
                    game.hero.equipment["weapon"] = "angelic_staff"
                game.attack_cooldown = 0
                game.player_x = game.player_y = 0
                mob = Mob("Target", distance, 0, 1, (0, 0, 0), 1000, 0, 0)
                game.mobs = [mob]
                game.notify = unittest.mock.Mock()
                game.facing = 1
                game.player_direction = "right"

                if hero_class == "Mage":
                    game._attack(skill_key="j")
                else:
                    game._attack()
                if hero_class in ("Mage", "Marksman"):
                    game._update_projectiles(1.0)

                self.assertEqual(mob.hp < mob.max_hp, should_hit)

    def test_jkl_skills_deal_extra_damage_and_consume_class_resource(self):
        for hero_class, skills in HERO_SKILLS.items():
            for key, skill in skills.items():
                with self.subTest(hero_class=hero_class, key=key):
                    hero = Hero("MiraVale", hero_class)
                    if hero_class == "Mage":
                        hero.equipment["weapon"] = "angelic_staff"
                    elif hero_class == "Marksman":
                        hero.equipment["weapon"] = "ancient_bow"
                    resource = skill["resource"]
                    setattr(hero, resource, getattr(hero, f"max_{resource}"))
                    resource_before = getattr(hero, resource)
                    game = object.__new__(GreatOakGame)
                    game.screen_name = "game"
                    game.modal = ""
                    game.hero = hero
                    game.attack_cooldown = 0
                    game.player_x = game.player_y = 0
                    game.zone_key = "forest"
                    game.quest = None
                    game.facing = 1
                    game.player_direction = "right"
                    game.mobs = [Mob("Target", 10, 0, 1, (0, 0, 0), 10000, 0, 0)]
                    game.notify = unittest.mock.Mock()

                    game._key_down(pygame.event.Event(pygame.KEYDOWN, key=getattr(pygame, f"K_{key}"), unicode=key, mod=0))
                    self.assertEqual(game.mage_skill_attacking, hero_class == "Mage")
                    if hero_class in ("Mage", "Marksman"):
                        expected_kind = f"{hero_class.lower()}_{key}"
                        self.assertEqual(game.projectiles[0]["kind"], expected_kind)
                        game._update_projectiles(1.0)

                    expected_damage = int(hero.attack * skill["multiplier"])
                    self.assertEqual(game.mobs[0].max_hp - game.mobs[0].hp, expected_damage)
                    self.assertLess(game.mobs[0].hp, 10000 - hero.attack)
                    self.assertEqual(getattr(hero, resource), resource_before - skill["cost"])
                    self.assertEqual(game.modal, "")

    def test_wooden_staff_and_bow_only_allow_basic_attacks(self):
        for hero_class in ("Mage", "Marksman"):
            with self.subTest(hero_class=hero_class):
                hero = Hero("MiraVale", hero_class)
                expected_starter = "wooden_staff" if hero_class == "Mage" else "wooden_bow"
                self.assertEqual(hero.equipment["weapon"], expected_starter)
                game = object.__new__(GreatOakGame)
                game.screen_name = "game"
                game.modal = ""
                game.hero = hero
                game.attack_cooldown = 0
                game.player_x = game.player_y = 0
                game.facing = 1
                game.player_direction = "right"
                game.mobs = [Mob("Target", 10, 0, 1, (0, 0, 0), 10000, 0, 0)]
                game.notify = unittest.mock.Mock()

                game._attack(skill_key="j")
                self.assertEqual(game.mobs[0].hp, game.mobs[0].max_hp)

                game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, unicode=" ", mod=0))
                self.assertEqual(game.mage_basic_attacking, hero_class == "Mage")
                if hero_class == "Marksman":
                    game._update_projectiles(1.0)
                self.assertEqual(game.mobs[0].max_hp - game.mobs[0].hp, hero.attack)

    def test_q_does_not_attack_with_an_upgraded_mage(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.hero = Hero("MiraVale", "Mage")
        game.hero.equipment["weapon"] = "angelic_staff"
        game.attack_cooldown = 0
        game.player_x = game.player_y = 0
        target = Mob("Target", 20, 0, 1, (0, 0, 0), 1000, 0, 0)
        game.mobs = [target]
        game.projectiles = []
        game.notify = unittest.mock.Mock()
        mana_before = game.hero.mp

        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_q, unicode="q", mod=0))

        self.assertEqual(target.hp, target.max_hp)
        self.assertEqual(game.hero.mp, mana_before)
        self.assertFalse(game.projectiles)

    def test_marksman_arrow_flight_is_small_transparent_and_hits_on_impact(self):
        arrow = _load_marksman_arrow()
        self.assertLessEqual(arrow.get_width(), 30)
        self.assertLessEqual(arrow.get_height(), 10)
        transparent_pixels = sum(
            arrow.get_at((x, y)).a == 0
            for x in range(arrow.get_width())
            for y in range(arrow.get_height())
        )
        self.assertGreater(transparent_pixels, 0)
        attack_frames = _load_marksman_attack_frames()
        self.assertEqual(len(attack_frames), 4)
        self.assertEqual(attack_frames[0].get_at((0, 0)).a, 0)

        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Marksman")
        game.attack_cooldown = 0
        game.player_x = game.player_y = 0
        target = Mob("Target", 250, 0, 1, (0, 0, 0), 1000, 0, 0)
        game.mobs = [target]
        game.notify = unittest.mock.Mock()
        game._attack()

        self.assertEqual(target.hp, target.max_hp)
        projectile = game.projectiles[0]
        game._update_projectiles(projectile["duration"] / 2)
        screen = pygame.Surface((200, 100), pygame.SRCALPHA)
        draw_arrow_projectiles(screen, game.projectiles)
        self.assertTrue(screen.get_bounding_rect().width)
        self.assertEqual(target.hp, target.max_hp)

        game._update_projectiles(projectile["duration"])
        self.assertEqual(target.max_hp - target.hp, game.hero.attack)
        self.assertFalse(game.projectiles)
        self.assertTrue(target.aggroed)
        target.update(0.1, game.player_x, game.player_y, 0)
        self.assertTrue(target.walking)

    def test_mage_and_marksman_jkl_projectile_sprites_are_transparent(self):
        screen = pygame.Surface((120, 100), pygame.SRCALPHA)
        target = Mob("Target", 80, 50, 1, (0, 0, 0), 1000, 0, 0)
        for hero_class, loader in (
            ("Mage", _load_mage_skill_projectile),
            ("Marksman", _load_marksman_skill_projectile),
        ):
            for key in ("j", "k", "l"):
                with self.subTest(hero_class=hero_class, key=key):
                    sprite = loader(key)
                    alpha = pygame.surfarray.array_alpha(sprite)
                    self.assertLessEqual(max(sprite.get_size()), 48)
                    self.assertTrue((alpha == 0).any())
                    self.assertTrue((alpha > 0).any())

                    screen.fill((0, 0, 0, 0))
                    draw_arrow_projectiles(
                        screen,
                        [{
                            "mob": target,
                            "start": (20, 50),
                            "elapsed": 0.5,
                            "duration": 1.0,
                            "kind": f"{hero_class.lower()}_{key}",
                        }],
                    )
                    self.assertGreater(screen.get_bounding_rect().width, 0)

    def test_mage_ball_lightning_is_transparent_and_hits_on_impact(self):
        ball = _load_ball_lightning_sprite()
        alpha_values = [
            ball.get_at((x, y)).a
            for x in range(ball.get_width())
            for y in range(ball.get_height())
        ]
        self.assertIn(0, alpha_values)
        self.assertTrue(any(alpha > 0 for alpha in alpha_values))

        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Mage")
        game.hero.equipment["weapon"] = "angelic_staff"
        game.attack_cooldown = 0
        game.player_x = game.player_y = 0
        game.facing = 1
        game.player_direction = "right"
        target = Mob("Target", 250, 0, 1, (0, 0, 0), 1000, 0, 0)
        game.mobs = [target]
        game.notify = unittest.mock.Mock()
        game._attack(skill_key="j")

        self.assertEqual(target.hp, target.max_hp)
        projectile = game.projectiles[0]
        self.assertEqual(projectile["kind"], "mage_j")
        game._update_projectiles(projectile["duration"] / 2)
        screen = pygame.Surface((200, 100), pygame.SRCALPHA)
        draw_arrow_projectiles(screen, game.projectiles)
        self.assertTrue(screen.get_bounding_rect().width)
        self.assertEqual(target.hp, target.max_hp)

        game._update_projectiles(projectile["duration"])
        self.assertEqual(target.max_hp - target.hp, int(game.hero.attack * HERO_SKILLS["Mage"]["j"]["multiplier"]))
        self.assertFalse(game.projectiles)
        self.assertTrue(target.aggroed)
        target.update(0.1, game.player_x, game.player_y, 0)
        self.assertTrue(target.walking)

    def test_skill_without_enough_resource_does_not_attack_or_spend(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.hero.stamina = 1
        game.attack_cooldown = 0
        game.player_x = game.player_y = 0
        game.mobs = [Mob("Target", 10, 0, 1, (0, 0, 0), 1000, 0, 0)]
        game.notify = unittest.mock.Mock()

        game._attack(skill_key="j")

        self.assertEqual(game.mobs[0].hp, game.mobs[0].max_hp)
        self.assertEqual(game.hero.stamina, 1)
        game.notify.assert_called_once()

    def test_f11_toggles_fullscreen_and_windowed_modes(self):
        game = object.__new__(GreatOakGame)
        game.fullscreen = False
        with patch("main.pygame.display.set_mode", return_value=object()) as set_mode:
            game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11, unicode="", mod=0))
            self.assertTrue(game.fullscreen)
            self.assertEqual(set_mode.call_args.args, ((1280, 800), pygame.FULLSCREEN | pygame.SCALED))
            game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11, unicode="", mod=0))
            self.assertFalse(game.fullscreen)
            self.assertEqual(set_mode.call_args.args, ((1280, 800), 0))

    def test_account_and_game_save(self):
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db")
            user = database.register("MiraVale", "mira@example.com", "long-pass-123", "", "Mage")
            self.assertEqual(database.authenticate("mira@example.com", "long-pass-123"), user)
            hero = Hero(user.username, "Mage")
            database.save_game(user.id, __import__("json").dumps(hero.to_dict()))
            self.assertIn('"hero_class": "Mage"', database.load_game(user.id))
            with self.assertRaises(LoginError):
                database.authenticate(user.username, "bad-password")

    def test_validation_and_reset_delivery(self):
        codes = []
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db", otp_sender=lambda email, phone, code: codes.append(code))
            with self.assertRaises(ValidationError):
                database.register("short", "mira@example.com", "123", "", "Warrior")
            user = database.register("MiraVale", "mira@example.com", "long-pass-123", "", "Warrior")
            database.request_reset(user.email)
            database.reset_password(user.username, codes[0], "another-pass-123")
            self.assertEqual(database.authenticate(user.username, "another-pass-123"), user)

    def test_gmail_reset_email_uses_app_password_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db")
            database.register("MiraVale", "mira@example.com", "long-pass-123", "+15551234567", "Warrior")
            server = unittest.mock.Mock()
            smtp = unittest.mock.MagicMock()
            smtp.return_value.__enter__.return_value = server
            with patch.dict("os.environ", {
                "RPG_GMAIL_ADDRESS": "game@example.com",
                "RPG_GMAIL_APP_PASSWORD": "abcd efgh ijkl mnop",
            }, clear=True), patch("auth.smtplib.SMTP_SSL", smtp), patch("auth.secrets.randbelow", return_value=123456):
                database.request_reset("MiraVale")

            smtp.assert_called_once_with("smtp.gmail.com", 465, timeout=15)
            server.login.assert_called_once_with("game@example.com", "abcdefghijklmnop")
            message = server.send_message.call_args.args[0]
            self.assertEqual(message["To"], "mira@example.com")
            self.assertIn("123456", message.get_content())
            database.reset_password("MiraVale", "123456", "another-pass-123")

    def test_username_password_reset_uses_email_not_sms(self):
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db")
            database.register("MiraVale", "mira@example.com", "long-pass-123", "+15551234567", "Warrior")
            with patch.object(database, "_send_email") as send_email, patch.object(database, "_send_sms") as send_sms:
                database.request_reset("MiraVale")

            send_email.assert_called_once_with("mira@example.com", unittest.mock.ANY)
            send_sms.assert_not_called()

    def test_reset_email_match_wins_over_email_shaped_username(self):
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db")
            database.register("shared@example.com", "first@example.com", "first-pass-123", "", "Warrior")
            database.register("SecondPlayer", "shared@example.com", "second-pass-123", "", "Mage")
            send_email = unittest.mock.Mock()
            with patch.object(database, "_send_email", send_email), patch("auth.secrets.randbelow", return_value=123456):
                database.request_reset("shared@example.com")
                send_email.assert_called_once_with("shared@example.com", "123456")
                database.reset_password("shared@example.com", "123456", "new-second-pass-123")

            self.assertEqual(database.authenticate("SecondPlayer", "new-second-pass-123").email, "shared@example.com")
            self.assertEqual(database.authenticate("shared@example.com", "first-pass-123").email, "first@example.com")

    def test_gates_scaling_quest_and_token_shop(self):
        gate = next(gate for gate in ZONES["county"].exits if gate.destination == "capital")
        self.assertIsNotNone(travel_requirement(gate, 1, False))
        self.assertIsNone(travel_requirement(gate, 1, True))
        nether_gate = next(gate for gate in ZONES["church"].exits if gate.destination == "nether")
        self.assertIn("level 30", travel_requirement(nether_gate, 29, True))
        self.assertIsNone(travel_requirement(nether_gate, 30, False))
        low, high = Mob.for_zone("forest", 1, 0, 0), Mob.for_zone("forest", 12, 0, 0)
        self.assertGreater(high.max_hp, low.max_hp)
        quest = generate_quest(12)
        self.assertGreater(quest.required, 2)
        hero = Hero("MiraVale", "Warrior", tokens=30)
        purchase(hero, "magic_sword")
        self.assertEqual(hero.tokens, 6)
        with self.assertRaises(ShopError):
            purchase(hero, "magic_staff")

    def test_advanced_class_weapons_cost_gold_and_runic_weapons_are_in_capital_shop(self):
        weapon_classes = (
            ("angelic_staff", "Mage"),
            ("holy_sword", "Warrior"),
            ("ancient_bow", "Marksman"),
        )
        for item_id, hero_class in weapon_classes:
            with self.subTest(item_id=item_id):
                self.assertIn(item_id, CAPITAL_STOCK)
                self.assertEqual(ITEMS[item_id]["gold"], 5000)
                self.assertNotIn("tokens", ITEMS[item_id])

                hero = Hero("MiraVale", hero_class, gold=5000, tokens=30)
                purchase(hero, item_id)
                self.assertEqual(hero.gold, 0)
                self.assertEqual(hero.tokens, 30)

        for item_id in ("magic_staff", "magic_sword", "magic_bow"):
            with self.subTest(item_id=item_id):
                self.assertIn(item_id, CAPITAL_STOCK)

    def test_attribute_points_arrive_every_five_levels_and_persist(self):
        hero = Hero("MiraVale", "Warrior", level=4, experience=354)

        hero.gain_experience(1)

        self.assertEqual(hero.attribute_points, 1)
        old_max_hp = hero.max_hp
        hero.allocate_attribute("hp_attribute")
        self.assertEqual(hero.max_hp, old_max_hp + 20)
        self.assertEqual(hero.hp, hero.max_hp)
        self.assertEqual(hero.attribute_points, 0)
        restored = Hero.from_dict(hero.to_dict())
        self.assertEqual(restored.hp_attribute, 1)
        self.assertEqual(restored.attribute_points, 0)

    def test_mob_gold_rewards_are_halved(self):
        with patch("mobs.random.randint", return_value=0):
            mob = Mob.for_zone("forest", 1, 0, 0)

        self.assertEqual(mob.gold_reward, 16)

    def test_plains_slimes_use_requested_weighted_spawn_odds(self):
        for variant in SLIME_VARIANTS:
            with self.subTest(variant=variant[0]), patch("mobs.random.choices", return_value=[variant]) as choices:
                mob = Mob.for_zone("plains", 1, 0, 0)

            self.assertEqual(mob.name, variant[0])
            self.assertEqual(choices.call_args.kwargs["weights"], SLIME_SPAWN_WEIGHTS)

    def test_green_slime_rewards_roll_independently_and_include_quantities(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.quest = None
        slime = Mob("Green Slime", 0, 0, 1, (116, 185, 115), 1, 1, 9)

        with patch("main.random.random", side_effect=(0.1, 0.9, 0.9, 0.9, 0.9, 0.9, 0.9)):
            bonus_gold, drops = game._roll_mob_drops(slime, 1.0)

        self.assertEqual(bonus_gold, 0)
        self.assertEqual(drops, ["10 Green Slime Balls"])
        self.assertEqual(game.hero.inventory["green_slime_ball"], 10)

    def test_red_slime_drops_guaranteed_materials_and_bonus_gold(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.quest = None
        slime = Mob("Red Slime", 0, 0, 1, (219, 65, 69), 1, 1, 9)

        with patch("main.random.random", side_effect=(0.9, 0.9, 0.1, 0.9, 0.9)), patch(
            "main.random.randint", side_effect=(7, 10, 125)
        ):
            bonus_gold, drops = game._roll_mob_drops(slime, 1.0)

        self.assertEqual(bonus_gold, 125)
        self.assertEqual(game.hero.inventory["red_slime_ball"], 7)
        self.assertEqual(game.hero.inventory["red_slime_string"], 10)
        self.assertIn("10 Red Slime String", drops)

    def test_luck_increases_gold_and_scales_rare_drop_odds(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.hero.active_luck_bonus = 75
        game.hero.luck_expires_at = 200
        game.attack_cooldown = 0
        game.mobs = [Mob("Goblin", 1, 0, 1, (88, 148, 75), 1, 1, 100)]
        game.player_x = game.player_y = 0
        game.zone_key = "forest"
        game.quest = None
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        with patch("main.time.time", return_value=100), patch("main.random.random", return_value=0.99):
            game._attack()

        self.assertEqual(game.hero.gold, 80 + 175)
        game.quest = None
        slime = Mob("Green Slime", 0, 0, 1, (116, 185, 115), 1, 1, 9)
        with patch("main.random.random", side_effect=(0.75, 0.99, 0.99, 0.99, 0.99, 0.99, 0.99)):
            _, drops = game._roll_mob_drops(slime, 1.75)
        self.assertIn("10 Green Slime Balls", drops)

    def test_capital_shop_crafting_consumes_materials_and_creates_potions(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior", inventory={"green_slime_ball": 500, "glow_mushroom": 1})
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        self.assertEqual(CRAFTING_RECIPES["eternity_potion"]["ingredients"], {
            "red_slime_core": 5,
            "red_slime_ball": 750,
            "mushroom": 10,
            "health_potion": 30,
        })
        self.assertTrue(game.craft_item("luck_potion_4"))
        self.assertEqual(game.hero.inventory, {"luck_potion_4": 1})
        self.assertFalse(game.craft_item("luck_potion_4"))
        self.assertEqual(game.hero.inventory["luck_potion_4"], 1)
        game.screen_name = "game"
        game.modal = "crafting"
        game.hero.inventory = {"blue_slime_ball": 500, "glow_mushroom": 1}
        game._mouse_click(game._craft_recipe_rect(1).center)
        self.assertEqual(game.hero.inventory, {"mana_potion_2": 1})

    def test_crafting_modal_renders_all_recipe_cards(self):
        pygame.font.init()
        game = object.__new__(GreatOakGame)
        game.modal = "crafting"
        game.hero = Hero("MiraVale", "Warrior")
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = pygame.font.Font(None, 24)
        game.body_font = pygame.font.Font(None, 18)
        game.small_font = pygame.font.Font(None, 16)
        game.tiny_font = pygame.font.Font(None, 12)

        game._draw_modal()

    def test_capital_craft_screen_is_only_opened_from_capital_shop(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.hero = Hero("MiraVale", "Warrior")
        game.shop_is_capital = False
        game.nearest_object = unittest.mock.Mock(return_value=(0, "shop_capital", "Capital Shopkeeper", 0, 0))
        game.interact()
        self.assertTrue(game.shop_is_capital)
        self.assertEqual(game.shop_items, CAPITAL_STOCK)
        game.shop_page = 0

        game._mouse_click(game._capital_craft_rect().center)
        self.assertEqual(game.modal, "crafting")
        game._mouse_click(game._modal_exit_rect().center)
        self.assertEqual(game.modal, "shop")

    def test_crafting_materials_cannot_be_bought_directly(self):
        with self.assertRaises(ShopError):
            purchase(Hero("MiraVale", "Warrior", gold=100000), "green_slime_ball")

    def test_slime_rings_apply_their_equipped_bonuses(self):
        hero = Hero("MiraVale", "Warrior")
        normal_slime_damage = hero.take_damage(100, "Green Slime")
        base_attack = hero.attack
        hero.hp = hero.max_hp
        hero.equipment["ring"] = "green_slime_ring"
        slime_damage = hero.take_damage(100, "Blue Slime")
        self.assertEqual(slime_damage, normal_slime_damage)
        self.assertEqual(hero.attack, int(base_attack * 1.25))

        hero.equipment["ring"] = "blue_slime_ring"
        self.assertEqual(hero.attack, int(base_attack * 1.5))
        self.assertEqual(hero.max_mp, 52)
        hero.equipment["ring"] = "red_slime_ring"
        self.assertEqual(hero.attack, int(base_attack * 2))
        self.assertEqual(hero.max_mp, 70)

    def test_mana_potion_doubles_and_restores_max_mana_after_one_hour(self):
        hero = Hero("MiraVale", "Warrior", inventory={"mana_potion_2": 1})
        game = object.__new__(GreatOakGame)
        game.hero = hero
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        with patch("main.time.time", return_value=100):
            game.use_item("mana_potion_2")

        with patch("hero.time.time", return_value=100):
            self.assertEqual(hero.max_mp, 70)
            self.assertEqual(hero.mp, 70)
            self.assertEqual(hero.mp_expires_at, 3700)
        game.hero.update_effects(3700)
        self.assertEqual(hero.max_mp, 35)
        self.assertEqual(hero.mp, 35)

    def test_eternity_potion_is_permanent_and_only_usable_once(self):
        hero = Hero("MiraVale", "Warrior", inventory={"eternity_potion": 1})
        game = object.__new__(GreatOakGame)
        game.hero = hero
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        game.use_item("eternity_potion")
        self.assertEqual(hero.max_hp, 750)
        self.assertEqual(hero.hp, 750)
        restored = Hero.from_dict(hero.to_dict())
        self.assertEqual(restored.max_hp, 750)

        hero.add_item("eternity_potion")
        game.use_item("eternity_potion")
        self.assertEqual(hero.inventory["eternity_potion"], 1)
        self.assertEqual(hero.max_hp, 750)

    def test_capital_shop_luck_potions_have_requested_prices_and_effect(self):
        hero = Hero("MiraVale", "Warrior", gold=10000)
        for item_id, price in (("luck_potion_1", 1000), ("luck_potion_2", 2500), ("luck_potion_3", 10000)):
            self.assertIn(item_id, CAPITAL_STOCK)
            self.assertEqual(ITEMS[item_id]["gold"], price)

        purchase(hero, "luck_potion_2")
        game = object.__new__(GreatOakGame)
        game.hero = hero
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()
        with patch("main.time.time", return_value=100):
            game.use_item("luck_potion_2")

        self.assertEqual(hero.active_luck_bonus, 25)
        self.assertEqual(hero.luck_expires_at, 700)
        self.assertEqual(hero.luck, 0)
        self.assertEqual(hero.inventory.get("luck_potion_2", 0), 0)
        self.assertEqual(ITEMS["luck_potion_1"]["luck_duration"], 600)
        self.assertEqual(ITEMS["luck_potion_3"]["luck_duration"], 600)
        self.assertEqual(ITEMS["luck_potion_4"]["luck_duration"], 3600)
        game.attack_cooldown = 0
        game.mobs = [Mob("Goblin", 1, 0, 1, (88, 148, 75), 1, 1, 10)]
        game.player_x = game.player_y = 0
        game.zone_key = "forest"
        game.quest = None
        with patch("main.time.time", return_value=100), patch("main.random.random", return_value=0.44), patch(
            "main.random.choice", return_value="herb"
        ):
            game._attack()

        self.assertEqual(hero.inventory.get("herb"), 1)
        self.assertEqual(game.save_game.call_count, 2)

    def test_attribute_modal_allocates_points_with_number_keys(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "attributes"
        game.hero = Hero("MiraVale", "Warrior", level=5)
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_4, unicode="4", mod=0))

        self.assertEqual(game.hero.luck, 1)
        self.assertEqual(game.hero.attribute_points, 0)
        game.save_game.assert_called_once()

    def test_attribute_modal_uses_compact_panel_that_fits_the_screen(self):
        pygame.font.init()
        game = object.__new__(GreatOakGame)
        game.modal = "attributes"
        game.hero = Hero("MiraVale", "Warrior", level=5)
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = pygame.font.Font(None, 24)
        game.small_font = pygame.font.Font(None, 16)
        game.tiny_font = pygame.font.Font(None, 12)

        with patch("main.pygame.draw.rect", wraps=pygame.draw.rect) as draw_rect:
            game._draw_modal()

        panel = draw_rect.call_args_list[0].args[2]
        self.assertEqual(panel, pygame.Rect(280, 142, 720, 520))

    def test_pause_menu_opens_controls_manual_and_returns_from_it(self):
        pygame.font.init()
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = pygame.font.Font(None, 24)
        game.body_font = pygame.font.Font(None, 18)
        game.small_font = pygame.font.Font(None, 16)
        game.tiny_font = pygame.font.Font(None, 12)
        game.save_game = unittest.mock.Mock()
        game.notify = unittest.mock.Mock()

        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0))
        self.assertEqual(game.modal, "menu")
        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c, unicode="c", mod=0))
        self.assertEqual(game.modal, "controls")
        game._draw_modal()
        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, unicode="", mod=0))
        self.assertEqual(game.modal, "menu")

        game._mouse_click((250, 300))
        self.assertEqual(game.modal, "controls")
        game._mouse_click((900, 620))
        self.assertEqual(game.modal, "menu")

    def test_pause_menu_adjusts_and_clamps_music_volume(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "menu"
        game.music_volume = 0.5
        with patch("main.pygame.mixer.music.set_volume") as set_volume:
            game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, unicode="", mod=0))
            self.assertEqual(game.music_volume, 0.6)
            game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, unicode="", mod=0))
            self.assertEqual(game.music_volume, 0.5)

            game._mouse_click(game._music_volume_up_rect().center)
            self.assertEqual(game.music_volume, 0.6)
            slider = game._music_volume_slider_rect()
            game._mouse_click((slider.left + slider.width // 4, slider.centery))
            self.assertEqual(game.music_volume, 0.25)

            game._set_music_volume(2.0)
            self.assertEqual(game.music_volume, 1.0)
            game._set_music_volume(-1.0)
            self.assertEqual(game.music_volume, 0.0)

        self.assertEqual(set_volume.call_args_list[-2].args, (1.0,))
        self.assertEqual(set_volume.call_args_list[-1].args, (0.0,))

    def test_modal_exit_x_closes_each_modal_and_returns_from_controls(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.save_game = unittest.mock.Mock()

        for modal in ("attributes", "controls", "menu", "shop"):
            with self.subTest(modal=modal):
                game.modal = modal
                exit_button = game._modal_exit_rect()
                game._mouse_click(exit_button.center)
                self.assertEqual(game.modal, "menu" if modal == "controls" else "")

        self.assertEqual(game.save_game.call_count, 3)

    def test_shop_topup_and_exit_controls_are_separate_and_clickable(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "shop"
        game.shop_items = VILLAGE_STOCK
        game.shop_page = 0
        game.save_game = unittest.mock.Mock()
        game.buy_shop_index = unittest.mock.Mock()

        topup_button = game._shop_topup_rect()
        exit_button = game._modal_exit_rect()
        self.assertFalse(topup_button.colliderect(exit_button))

        game._mouse_click(topup_button.center)
        self.assertEqual(game.modal, "topup")

        game._mouse_click(exit_button.center)
        self.assertEqual(game.modal, "shop")

        game.modal = "topup"
        game._mouse_click(game._topup_back_rect().center)
        self.assertEqual(game.modal, "shop")

        game._mouse_click((160, 244))
        game.buy_shop_index.assert_called_once_with(0)

        game._mouse_click(game._modal_exit_rect().center)
        self.assertEqual(game.modal, "")
        game.save_game.assert_called_once()

    def test_bishop_quest_targets_the_nether_dragon(self):
        quest = generate_quest(30, "Bishop")

        self.assertEqual((quest.giver, quest.kind, quest.target, quest.region, quest.required), ("Bishop", "slay", "Dragon", "nether", 1))

    def test_bishop_rewards_roll_independently_and_match_hero_class(self):
        with patch("quests.random.random", side_effect=(0.49, 0.39, 0.39, 0.19, 0.19, 0.009)):
            rewards = roll_bishop_rewards("Warrior")
        self.assertEqual(rewards, {
            "health_potion": 5,
            "mana_potion": 3,
            "stamina_potion": 3,
            "ruby_ring": 1,
            "ward_ring": 1,
            "magic_sword": 1,
        })

        with patch("quests.random.random", side_effect=(1, 1, 1, 1, 1, 0.009)):
            mage_rewards = roll_bishop_rewards("Mage")
        self.assertEqual(mage_rewards, {"magic_staff": 1})
        with patch("quests.random.random", side_effect=(1, 1, 1, 1, 1, 0.009)):
            marksman_rewards = roll_bishop_rewards("Marksman")
        self.assertEqual(marksman_rewards, {"magic_bow": 1})

    def test_bishop_claim_adds_random_reward_items_to_inventory(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Mage")
        game.quest = generate_quest(30, "Bishop")
        game.quest.progress = 1
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        with patch("main.roll_bishop_rewards", return_value={"mana_potion": 3, "magic_staff": 1}):
            game._quest_interaction("Bishop")

        self.assertEqual(game.hero.inventory["mana_potion"], 4)
        self.assertEqual(game.hero.inventory["magic_staff"], 1)
        self.assertIsNone(game.quest)
        game.save_game.assert_called_once()

    def test_bishop_modal_shows_probabilities_and_accepts_quest(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.hero = Hero("MiraVale", "Warrior", level=30)
        game.quest = None
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = unittest.mock.Mock()
        game.heading_font.render.return_value = pygame.Surface((10, 10))
        game.body_font = unittest.mock.Mock()
        game.body_font.render.return_value = pygame.Surface((10, 10))
        game.small_font = unittest.mock.Mock()
        game.small_font.render.return_value = pygame.Surface((10, 10))
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        game._quest_interaction("Bishop")
        self.assertEqual(game.modal, "bishop_rewards")
        game._draw_modal()

        displayed_text = [call.args[0] for call in game.body_font.render.call_args_list]
        displayed_odds = [call.args[0] for call in game.small_font.render.call_args_list]
        self.assertIn("5x Health Potion", displayed_text)
        self.assertIn("Runic Magic Sword", displayed_text)
        self.assertIn("50% chance", displayed_odds)
        self.assertIn("40% chance", displayed_odds)
        self.assertIn("20% chance", displayed_odds)
        self.assertIn("1% chance", displayed_odds)

        game._key_down(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r", mod=0))
        self.assertEqual(game.modal, "")
        self.assertEqual(game.quest.giver, "Bishop")
        game.save_game.assert_called_once()

    def test_inventory_is_sorted_paged_and_uses_clicked_consumables(self):
        pygame.font.init()
        inventory = {f"material_{index:02d}": 1 for index in range(20)}
        inventory["health_potion"] = 1
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "inventory"
        game.inventory_page = 0
        game.hero = Hero("MiraVale", hp=50, inventory=inventory)
        game.hero.equipment["weapon"] = ""
        game.hero.owned_weapons.clear()
        game.screen = pygame.Surface((1280, 800))
        game.heading_font = pygame.font.Font(None, 24)
        game.body_font = pygame.font.Font(None, 18)
        game.small_font = pygame.font.Font(None, 16)
        game.tiny_font = pygame.font.Font(None, 12)
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        first_page, page_count = game._inventory_page_items()
        self.assertEqual(page_count, 2)
        self.assertEqual(first_page[0][0], "health_potion")
        game._draw_modal()
        game._mouse_click((550, 230))

        self.assertEqual(game.hero.inventory.get("health_potion", 0), 0)
        self.assertEqual(game.hero.hp, 95)
        game.save_game.assert_called_once()
        game._mouse_click((1000, 615))
        self.assertEqual(game.inventory_page, 1)
        self.assertEqual(len(game._inventory_page_items()[0]), 2)

    def test_inventory_includes_owned_and_equipped_gear_without_duplicates(self):
        game = object.__new__(GreatOakGame)
        game.inventory_category = "weapons"
        game.inventory_page = 0
        game.hero = Hero("MiraVale", "Warrior")
        game.hero.owned_weapons.extend(("iron_sword", "magic_sword"))
        game.hero.equipment["weapon"] = "iron_sword"
        game.hero.inventory["iron_sword"] = 1

        items, _ = game._inventory_page_items()

        self.assertEqual(dict(items)["wooden_sword"], 1)
        self.assertEqual(dict(items)["iron_sword"], 1)
        self.assertEqual(dict(items)["magic_sword"], 1)

    def test_active_bishop_quest_reopens_reward_modal(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Mage", level=30)
        game.quest = generate_quest(30, "Bishop")
        game.modal = ""

        game._quest_interaction("Bishop")

        self.assertEqual(game.modal, "bishop_rewards")
        self.assertEqual(game.quest.progress, 0)

    def test_nether_dragon_cooldown_and_chapel_portal(self):
        game = object.__new__(GreatOakGame)
        game.zone_key = "nether"
        game.hero = Hero("MiraVale", "Warrior", level=30)
        game.dragon_respawn_at = 0.0
        game.player_x = game.player_y = 0
        game.attack_cooldown = 0
        game.quest = None
        game.mobs = [Mob("Dragon", 0, 0, 30, (0, 0, 0), 1, 1, 100, boss=True)]
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        with patch("main.time.time", return_value=1000.0):
            game._attack()
            self.assertEqual(game.dragon_respawn_at, 1300.0)
            game.spawn_zone_mobs()
            self.assertEqual(game.mobs, [])
            self.assertEqual(game._objects_in_zone()[0][1], "Portal to Chapel")

        game.nearest_object = lambda: (0, "portal_church", "Portal to Chapel", 790, TOP + 345)
        with patch("main.time.time", return_value=1000.0):
            game.interact()
        self.assertEqual(game.zone_key, "church")

        game.zone_key = "nether"
        with patch("main.time.time", return_value=1299.0):
            game.spawn_zone_mobs()
        self.assertEqual(game.mobs, [])
        with patch("main.time.time", return_value=1300.0):
            game.spawn_zone_mobs()
        self.assertEqual(len(game.mobs), 1)
        self.assertEqual(game.mobs[0].name, "Dragon")
        self.assertEqual(game.dragon_respawn_at, 0.0)

    def test_iron_sword_is_a_one_time_gold_purchase(self):
        self.assertIn("iron_sword", CAPITAL_STOCK)
        self.assertEqual(ITEMS["iron_sword"]["gold"], 120)
        hero = Hero("MiraVale", "Warrior", gold=150)

        purchase(hero, "iron_sword")

        self.assertEqual(hero.gold, 30)
        self.assertEqual(hero.equipment["weapon"], "iron_sword")
        self.assertTrue(owns_weapon(hero, "iron_sword"))
        hero = Hero.from_dict(hero.to_dict())
        hero.equipment["weapon"] = "wooden_sword"
        with self.assertRaisesRegex(ShopError, "already own"):
            purchase(hero, "iron_sword")

    def test_farmer_quest_planting_growth_and_rewards(self):
        game = object.__new__(GreatOakGame)
        game.hero = Hero("MiraVale", "Warrior")
        game.quest = None
        game.farm_plots = {}
        game.tick = 0
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()
        game.nearest_object = lambda: (0, "quest", "Farmer", 0, 0)

        game.interact()
        self.assertEqual(game.quest.kind, "plant")
        self.assertEqual(game.quest.giver, "Farmer")
        reward_item = game.quest.item_reward
        reward_count = game.quest.item_reward_count
        reward_gold = game.quest.gold_reward
        reward_xp = game.quest.xp_reward

        for index in range(3):
            x, y = FARM_PLOT_ANCHORS[index]
            game.nearest_object = lambda index=index, x=x, y=y: (0, "farm", f"Crop Plot {index + 1}", x, y)
            with patch("main.time.time", return_value=1100 + index):
                game.interact()

        self.assertTrue(game.quest.complete)
        self.assertEqual(game.hero.inventory.get("seed", 0), 0)

        game.nearest_object = lambda: (0, "farm", "Crop Plot 1", 280, 482)
        with patch("main.time.time", return_value=1219):
            game.interact()
        self.assertEqual(game.hero.inventory.get("crop", 0), 0)
        self.assertIn(0, game.farm_plots)

        with patch("main.time.time", return_value=1220):
            game.interact()
        self.assertEqual(game.hero.inventory.get("crop", 0), 2)
        self.assertNotIn(0, game.farm_plots)

        previous_gold = game.hero.gold
        previous_xp = game.hero.experience
        game.nearest_object = lambda: (0, "quest", "Farmer", 0, 0)
        game.interact()
        self.assertIsNone(game.quest)
        self.assertEqual(game.hero.gold, previous_gold + reward_gold)
        self.assertGreater(game.hero.experience, previous_xp)
        self.assertEqual(game.hero.inventory.get(reward_item, 0), (2 if reward_item == "crop" else 0) + reward_count)

    def test_right_click_plants_nearby_empty_plot(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.hero = Hero("MiraVale", "Warrior")
        game.quest = None
        game.farm_plots = {}
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()
        game.nearest_object = lambda: (5, "farm", "Crop Plot 2", *FARM_PLOT_ANCHORS[1])

        with patch("main.time.time", return_value=2000):
            game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3, pos=(0, 0)))

        self.assertEqual(game.farm_plots, {1: {"planted_at": 2000, "seed": "seed"}})
        self.assertEqual(game.hero.inventory.get("seed", 0), 2)
        game.save_game.assert_called_once()

    def test_empty_farm_plot_shows_seed_choices(self):
        game = object.__new__(GreatOakGame)
        game.screen = unittest.mock.Mock()
        game.hero = Hero("MiraVale", "Warrior")
        game.farm_plots = {}
        game.zone_key = "farm"
        game.modal = ""
        game.body_font = unittest.mock.Mock()
        game.body_font.render.return_value = unittest.mock.Mock()
        game.small_font = unittest.mock.Mock()
        game.small_font.render.return_value = unittest.mock.Mock()
        game.tiny_font = unittest.mock.Mock()
        game.tiny_font.render.return_value = unittest.mock.Mock()
        game.nearest_object = lambda: (5, "farm", "Crop Plot 1", 280, 482)

        with patch("main.pygame.draw.rect"), patch("main.pygame.draw.line"):
            game._draw_footer()

        game.body_font.render.assert_any_call("CHOOSE A SEED TO PLANT", True, unittest.mock.ANY)

    def test_seed_button_plants_and_harvests_selected_variant(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = ""
        game.hero = Hero("MiraVale", "Warrior")
        game.quest = None
        game.farm_plots = {}
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()
        game.nearest_object = lambda: (5, "farm", "Crop Plot 2", *FARM_PLOT_ANCHORS[1])
        purchase(game.hero, "wheat_seed")

        with patch("main.time.time", return_value=2000):
            game.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(586, 706)))

        self.assertEqual(game.farm_plots, {1: {"planted_at": 2000, "seed": "wheat_seed"}})
        self.assertEqual(game.hero.inventory.get("seed", 0), 3)
        self.assertEqual(game.hero.inventory.get("wheat_seed", 0), 0)
        game.save_game.assert_called_once()

        with patch("main.time.time", return_value=2120):
            game.interact()
        self.assertEqual(game.hero.inventory.get("wheat", 0), 3)
        self.assertNotIn(1, game.farm_plots)

    def test_village_shop_sells_new_seed_variants_instead_of_barley_or_rye(self):
        game = object.__new__(GreatOakGame)
        game.screen_name = "game"
        game.modal = "shop"
        game.shop_items = VILLAGE_STOCK
        game.shop_page = 0
        game.hero = Hero("MiraVale", "Warrior")
        game.notify = unittest.mock.Mock()
        game.save_game = unittest.mock.Mock()

        self.assertNotIn("barley_seed", VILLAGE_STOCK)
        self.assertNotIn("rye_seed", VILLAGE_STOCK)
        self.assertIn("cabbage_seed", VILLAGE_STOCK)
        self.assertIn("corn_seed", VILLAGE_STOCK)
        self.assertIn("carrot_seed", VILLAGE_STOCK)
        game._mouse_click((990, 618))
        self.assertEqual(game.shop_page, 1)
        game.buy_shop_index(0)
        self.assertEqual(game.hero.inventory.get("cabbage_seed", 0), 1)

    def test_crop_images_load_for_each_growth_stage(self):
        for crop in ("wheat", "cabbage", "corn", "carrot"):
            for grown in (False, True):
                with self.subTest(crop=crop, grown=grown):
                    image = _load_farm_crop_image(crop, grown)
                    self.assertIsNotNone(image)
                    self.assertEqual(image.get_size(), FARM_CROP_IMAGE_SIZE)

    def test_missing_crop_variants_fall_back_to_generated_placeholder_images(self):
        for crop in ("barley", "rye", "crop"):
            for grown in (False, True):
                with self.subTest(crop=crop, grown=grown):
                    image = _load_farm_crop_image(crop, grown)
                    self.assertIsNotNone(image)
                    self.assertEqual(image.get_size(), FARM_CROP_IMAGE_SIZE)

    def test_planted_crop_requests_matching_image_growth_stage(self):
        for grown, planted_at in ((False, 119), (True, 100)):
            with self.subTest(grown=grown):
                game = object.__new__(GreatOakGame)
                game.zone_key = "farm"
                game.tick = 0
                game.screen = pygame.Surface((930, 686))
                game.small_font = unittest.mock.Mock()
                game.small_font.render.return_value = pygame.Surface((1, 1))
                game.farm_plots = {0: {"planted_at": planted_at, "seed": "cabbage_seed"}}
                game._objects_in_zone = lambda: [("farm", "Crop Plot 1", 280, 482)]

                with patch("main.time.time", return_value=220), patch("main._load_farm_crop_image", return_value=pygame.Surface((26, 26))) as load_image:
                    game._draw_objects()

                load_image.assert_called_once_with("cabbage", grown)

    def test_new_seed_variants_plant_and_harvest_matching_crops(self):
        for seed_id, crop in (("cabbage_seed", "cabbage"), ("corn_seed", "corn"), ("carrot_seed", "carrot")):
            with self.subTest(seed_id=seed_id):
                game = object.__new__(GreatOakGame)
                game.hero = Hero("MiraVale", "Warrior")
                game.quest = None
                game.farm_plots = {}
                game.tick = 0
                game.notify = unittest.mock.Mock()
                game.save_game = unittest.mock.Mock()
                game.nearest_object = lambda: (0, "farm", "Crop Plot 1", 280, 482)
                purchase(game.hero, seed_id)

                with patch("main.time.time", return_value=1000):
                    game._plant_nearby_plot(seed_id)
                self.assertEqual(game.farm_plots[0]["seed"], seed_id)

                with patch("main.time.time", return_value=1120):
                    game.interact()
                self.assertEqual(game.hero.inventory.get(crop), 3)
                self.assertNotIn(0, game.farm_plots)

    def test_farm_plot_timestamps_survive_save_and_load(self):
        with tempfile.TemporaryDirectory() as folder:
            database = AuthDatabase(Path(folder) / "accounts.db")
            user = database.register("MiraVale", "mira@example.com", "long-pass-123", "", "Warrior")
            game = object.__new__(GreatOakGame)
            game.database = database
            game.user = user
            game.hero = Hero(user.username)
            game.zone_key = "farm"
            game.player_x, game.player_y = 500, 420
            game.quest = None
            game.farm_plots = {2: 1_700_000_000.0}
            game.dragon_respawn_at = 1_700_000_300.0

            game.save_game()
            saved = json.loads(database.load_game(user.id))
            warrior_save = saved["characters"]["Warrior"]
            self.assertEqual(warrior_save["farm_plots"], {"2": 1_700_000_000.0})
            self.assertEqual((warrior_save["player_x"], warrior_save["player_y"]), (500, 420))
            self.assertEqual(warrior_save["dragon_respawn_at"], 1_700_000_300.0)

            game.farm_plots = {}
            game.player_x = game.player_y = 0
            game.dragon_respawn_at = 0.0
            game._load_save()
            self.assertEqual(game.farm_plots, {2: 1_700_000_000.0})
            self.assertEqual((game.player_x, game.player_y), (500, 420))
            self.assertEqual(game.dragon_respawn_at, 1_700_000_300.0)

            game.farm_plots = {2: {"planted_at": 1_700_000_100.0, "seed": "wheat_seed"}}
            game.save_game()
            game.farm_plots = {}
            game._load_save()
            self.assertEqual(game.farm_plots, {2: {"planted_at": 1_700_000_100.0, "seed": "wheat_seed"}})


if __name__ == "__main__":
    unittest.main()
