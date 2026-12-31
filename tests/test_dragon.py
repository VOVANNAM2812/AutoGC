"""Dragon mode against frames from the user's demo video; no emulator access."""

from dataclasses import replace
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from autoplay import ALTAR_SKILL_POINT, Player, Screen, Vision
from desktop_backend import DRAGON_NAMES, DUNGEON_NAMES, RunConfig
from tower_upgrade import TowerUpgrade
from dragon import BAG_POINT, DRAGONS, DUNGEONS, STATUE_POINT, TARGETS, DragonInfo, DragonRun, DragonVision

FIXTURES = Path(__file__).parent / "fixtures" / "dragon"
A_SLOT = (933, 138)


def load(name):
    with Image.open(next(FIXTURES.glob(f"{name}.*"))) as image:
        return image.convert("RGB")


class DragonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vision = Vision(True, dragon="legendary")
        cls.screens = {path.stem: vision.classify(load(path.stem)) for path in FIXTURES.iterdir()}

    def player(self, every=1, count=1, kind="dragon", **options):
        self.log = []
        return Player(kind, lambda time, message: self.log.append(message), watch_ads=False,
                      dragon=DragonRun(lambda time, message: self.log.append(message),
                                       kind=kind, salvage_every=every, salvage_count=count), **options)

    def show(self, player, screen, seconds=1.5):
        """Feed one unchanged screen and return the names of all taps it caused."""
        screen = self.screens[screen] if isinstance(screen, str) else screen
        actions = []
        for _ in range(round(seconds / 0.2)):
            self.time = getattr(self, "time", 0) + 0.2
            if action := player.feed(self.time, screen):
                actions.append(action)
        return actions

    def names(self, *args):
        return [action.name for action in self.show(*args)]

    def fight(self, player):
        self.assertEqual(self.show(player, "home")[0].point, STATUE_POINT)
        self.assertEqual([a.point for a in self.show(player, "list")], [(680, 265)])
        self.assertEqual(self.names(player, "detail"), ["start dragon Battle"])
        self.show(player, "battle")
        self.assertEqual(self.names(player, "loot"), ["collect dragon item (GET)"])

    def test_video_screens(self):
        names = {key: screen.name for key, screen in self.screens.items()}
        self.assertEqual(names, {
            "home": "home", "list": "dragon_list", "detail": "dragon_detail", "battle": "battle",
            "battle_won": "battle",
            "loot": "dragon_loot", "bag_all": "bag", "bag_a": "bag", "bag_empty": "bag",
            "bag_dimmed": names["bag_dimmed"], "item": "bag_item", "item_confirm": "bag_item",
            "dungeon_detail": "dragon_detail", "dungeon_wave": "battle", "dungeon_boss": "battle",
            "dungeon_home": "home"})
        # Its A tab lies under the EQUIP button of the opening item panel.
        self.assertNotEqual(names["bag_dimmed"], "bag")
        self.assertTrue(self.screens["battle"].boss_visible)
        self.assertEqual((self.screens["battle_won"].ready, self.screens["battle_won"].boss_visible), ((), False))
        for name in ("battle", "dungeon_wave", "dungeon_boss"):
            self.assertTrue(self.screens[name].ready, name)
        self.assertFalse(self.screens["dungeon_wave"].boss_visible)
        self.assertTrue(self.screens["dungeon_boss"].boss_visible)
        self.assertFalse(self.screens["bag_all"].dragon.tab)
        self.assertEqual(self.screens["bag_a"].dragon.items[0], A_SLOT)
        self.assertEqual(self.screens["bag_empty"].dragon.items, ())
        self.assertEqual((self.screens["item"].dragon.grade, self.screens["item"].dragon.state), ("a", "ready"))
        self.assertEqual(self.screens["item_confirm"].dragon.state, "confirm")

    def test_every_dragon_is_recognized_only_at_its_own_button(self):
        rgb = np.asarray(load("list"), dtype=np.int16)
        self.assertEqual(tuple(DRAGONS), DRAGON_NAMES)
        self.assertEqual(tuple(DUNGEONS), DUNGEON_NAMES)
        for name in TARGETS:
            self.assertIsNotNone(DragonVision(name).panel(rgb)[1].point, name)
        blank = rgb.copy()
        left, top, right, bottom = DRAGONS["bone"]
        blank[top:bottom, left:right] = 40
        self.assertIsNone(DragonVision("bone").panel(blank)[1].point)

    def test_other_grades_are_not_accepted(self):
        rgb = np.asarray(load("item"), dtype=np.int16)
        for channels in ((1, 0, 2), (1, 0, 0), (1, 1, 0)):  # magenta S, red L, yellow E
            changed = rgb.copy()
            changed[198:236, 262:292] = changed[198:236, 262:292][:, :, channels]
            self.assertFalse(DragonVision("green").panel(changed)[1].grade)

    def test_full_cycle_salvages_requested_count_then_fights_again(self):
        player = self.player()
        self.fight(player)
        self.assertEqual(self.show(player, "home")[0].point, BAG_POINT)
        self.assertEqual(self.names(player, "bag_all"), ["show A-grade items"])
        self.assertEqual([a.point for a in self.show(player, "bag_a")], [A_SLOT])
        self.assertEqual(self.names(player, "item"), ["salvage item"])
        self.assertEqual(self.names(player, "item_confirm"), ["confirm salvage"])
        self.assertEqual(self.names(player, "bag_empty"), ["close inventory"])
        self.assertIn("Salvaged item 1/1", self.log)
        self.fight(player)

    @staticmethod
    def letter(tab_top, scale=1.13):
        """A grade letter from an unselected bag tab, enlarged to the item panel's size."""
        crop = load("bag_all").crop((750, tab_top, 776, tab_top + 34))
        return crop.resize((round(26 * scale), round(34 * scale)), Image.Resampling.BICUBIC)

    def test_purple_is_the_s_grade_and_never_u(self):
        vision = DragonVision("green")
        # The enlarged A of the tab matches the real A item panel, so the same scale is used for S.
        for top, grade in ((482, "a"), (407, "s"), (182, "")):
            panel = load("item")
            panel.paste((70, 60, 52), (258, 194, 294, 240))
            panel.paste(self.letter(top), (260, 196))
            self.assertEqual(vision.panel(np.asarray(panel, dtype=np.int16))[1].grade, grade)
        self.assertIsNotNone(vision.find(np.asarray(self.s_bag(), dtype=np.int16), "bag_tab_s", at=(-16, 0)))
        info = vision.panel(np.asarray(self.s_bag(), dtype=np.int16))[1]
        self.assertEqual((info.tab, info.items[0]), ("s", A_SLOT))

    @staticmethod
    def s_bag():
        """The A tab view with the selection moved to S."""
        bag = load("bag_a")
        selected = bag.crop((700, 462, 803, 537))
        selected.paste(load("bag_all").crop((750, 407, 776, 441)), (34, 20))
        bag.paste(load("bag_all").crop((700, 462, 803, 537)), (700, 462))
        bag.paste(selected, (700, 387))
        return bag

    def test_purple_items_follow_the_a_items_only_when_chosen(self):
        a_bag, empty = self.screens["bag_a"].dragon, self.screens["bag_empty"].dragon
        s_bag = Screen("bag", dragon=replace(a_bag, tab="s"))
        for purple in (False, True):
            player = self.player(count=5)
            player.dragon.salvage_grades = ("a", "s") if purple else ("a",)
            player.dragon.end_salvage()
            self.open_item(player)
            self.show(player, "item")
            self.show(player, "item_confirm")
            if not purple:
                self.assertEqual(self.names(player, "bag_empty"), ["close inventory"])
                continue
            self.assertEqual([a.point for a in self.show(player, "bag_empty")], [(763, 425)])
            self.assertEqual(self.names(player, s_bag), ["open S-grade item"])
            for state, tap in (("ready", "salvage item"), ("confirm", "confirm salvage")):
                self.assertEqual(self.names(player, Screen("bag_item", dragon=replace(
                    self.screens["item"].dragon, grade="s", state=state))), [tap])
            done = Screen("bag", dragon=replace(empty, tab="s", gear_count=~a_bag.gear_count))
            self.assertEqual(self.names(player, done), ["close inventory"])
            self.assertIn("Salvaged item 2/5", self.log)
            self.fight(player)

    def test_interval_and_zero_disable(self):
        player = self.player(every=2)
        self.fight(player)
        self.fight(player)
        self.assertEqual(self.show(player, "home")[0].point, BAG_POINT)
        player = self.player(every=0)
        for _ in range(3):
            self.fight(player)

    def open_item(self, player):
        self.fight(player)
        for screen in ("home", "bag_all", "bag_a"):
            self.show(player, screen)

    def test_wrong_grade_or_equipped_item_is_closed_and_skipped(self):
        for info in (DragonInfo((495, 495), (1027, 166), grade="s", state="ready"),
                     DragonInfo((495, 495), (1027, 166), grade="a", state="")):
            player = self.player()
            self.open_item(player)
            self.assertEqual(set(self.names(player, Screen("bag_item", dragon=info), 7)), {"close item"})
            self.assertNotIn(A_SLOT, [a.point for a in self.show(player, "bag_a")])

    def test_rune_loss_turns_salvage_off(self):
        player = self.player(count=5)
        self.open_item(player)
        self.show(player, "item")
        self.show(player, "item_confirm")
        info = self.screens["bag_a"].dragon
        changed = Screen("bag", dragon=DragonInfo(close=info.close, tab="a", items=info.items,
                                                  gear_count=info.gear_count, rune_count=~info.rune_count))
        self.assertEqual(self.names(player, changed), ["close inventory"])
        self.fight(player)
        self.fight(player)

    def test_unconfirmed_salvage_stops_after_three_tries(self):
        player = self.player()
        self.open_item(player)
        for _ in range(3):
            self.assertEqual(self.names(player, "item"), ["salvage item"])
            self.assertEqual(self.names(player, "item_confirm"), ["confirm salvage"])
            last = self.names(player, "bag_a")
        self.assertEqual(last, ["close inventory"])

    def test_altar_once_per_dragon_and_disabled_skills(self):
        disabled = set(range(1, 11))
        player = self.player(every=0, boss_altar_skill=True, disabled_skills=disabled)
        battle = Screen("battle", ready=tuple(range(11)), boss_visible=True)
        for _ in range(2):
            self.show(player, "home")
            actions = self.show(player, battle, 3)
            self.assertEqual([a.point for a in actions].count(ALTAR_SKILL_POINT), 1)
            self.assertEqual({a.slot for a in actions}, {"altar", 0})

    def test_dungeon_continues_without_loot_and_collects_it_when_dropped(self):
        player = self.player(every=0, kind="dungeon", boss_altar_skill=True, disabled_skills={"smith", *range(11)})
        dungeon_list = Screen("dragon_list", dragon=DragonVision("intermediate").panel(
            np.asarray(load("list"), dtype=np.int16))[1])
        for loot in (False, True, False):
            self.assertEqual(self.names(player, "dungeon_home"), ["open Dungeon"])
            self.assertEqual([a.point for a in self.show(player, dungeon_list)], [(680, 613)])
            self.assertEqual(self.names(player, "dungeon_detail"), ["start dungeon Battle"])
            self.assertEqual(self.names(player, "dungeon_wave"), [])
            self.assertEqual(self.names(player, "dungeon_boss"), ["cast altar skill"])
            if loot:
                self.assertEqual(self.names(player, "loot"), ["collect dungeon item (GET)"])
        self.show(player, "dungeon_home")
        self.assertEqual(self.log[-1], "Dungeon round 3 finished")

    def test_upgrades_run_at_home_between_rounds(self):
        steps = {
            "tower": (("home", "hero", "show castle layers"), ("home", "castle", "open Castle tower"),
                      ("tower", None, "upgrade Tower 1/1 (1 gem)"), ("tower", None, "close Tower panel"),
                      ("castles", None, "close Castles menu"), ("home", "castle", "restore hero slots")),
            "hero": (("home", "hero", "open Hero slot 3"), ("tower", None, "upgrade Hero 1/1 (1 gem)"),
                     ("tower", None, "close Hero panel"), ("castles", None, "close Heroes list")),
        }
        for kind in ("dragon", "dungeon"):
            for target, expected in steps.items():
                with self.subTest(kind=kind, target=target):
                    upgrade = TowerUpgrade(lambda *_: None, target=target, gem_threshold=30, upgrade_count=1)
                    player = self.player(every=0, kind=kind, tower=upgrade)
                    gems, level = 60, 5
                    for _ in range(2):  # the second round shows that a battle rearms the upgrade
                        self.show(player, "battle")
                        for name, layout, action in expected:
                            taps = self.show(player, Screen(name, gems=gems, layout=layout, level=level, cost=1), 0.8)
                            self.assertEqual([tap.name for tap in taps][:1], [action])
                            if taps[0].charge:
                                upgrade.record_tap(taps[0])
                                gems, level = gems - 1, level + 1
                        home = Screen("home", gems=gems, layout="hero")
                        self.assertEqual(self.names(player, home), ["open Dungeon"])
                        self.assertEqual(self.names(player, "list"), [f"select {kind}"])
                        self.assertEqual(self.names(player, "detail"), [f"start {kind} Battle"])

    def test_upgrade_does_not_start_after_dungeon_was_requested(self):
        for target in ("tower", "hero"):
            player = self.player(tower=TowerUpgrade(lambda *_: None, target=target, gem_threshold=30))
            player.dragon.home(0)
            self.time = 0
            self.assertEqual(self.names(player, Screen("home", gems=60, layout="hero")), [])

    def test_boss_only_skills_wait_for_the_dungeon_boss(self):
        player = self.player(every=0, kind="dungeon", boss_skills={3, 9}, disabled_skills={"smith"})
        wave, boss = (Screen("battle", ready=(2, 3, 9), boss_visible=visible) for visible in (False, True))
        self.assertEqual({a.slot for a in self.show(player, wave, 3)}, {2})
        self.assertEqual({a.slot for a in self.show(player, boss, 3)}, {3, 9})

    def test_get_is_found_in_other_popup_layouts(self):
        rgb = np.asarray(load("loot"), dtype=np.int16)
        button = rgb[415:516, 758:932].copy()
        for x, y in ((553, 415), (500, 470), (758, 350)):
            moved = rgb.copy()
            moved[415:516, 340:932] = (95, 85, 75)
            moved[y:y + 101, x:x + 174] = button
            name, info = DragonVision("green").panel(moved)
            self.assertEqual(name, "dragon_loot")
            self.assertLessEqual(max(abs(info.point[0] - x - 87), abs(info.point[1] - y - 55)), 6)

    def test_captcha_pauses_and_dragon_screen_resumes(self):
        player = self.player(auto_captcha=True)
        self.show(player, "home")
        self.show(player, "list")
        self.show(player, "detail")
        self.assertEqual(self.names(player, Screen("captcha")), [])
        self.assertTrue(player.paused)
        self.assertEqual(self.names(player, "list"), ["select dragon"])
        self.assertFalse(player.paused)

    def test_desktop_arguments_use_the_dragon_page(self):
        config = RunConfig(mode="dragon", dragon="bone", dragon_disabled_skills="hero-2,smith",
                           dragon_altar_skill=True, boss_skills="hero-9", disabled_skills="hero-1",
                           salvage_every="7", salvage_count="3")
        args = config.arguments()
        text = " ".join(args)
        for expected in ("--mode dragon", "--dragon bone", "--salvage-every 7", "--salvage-count 3",
                         "--disabled-skills hero-2 smith", "--boss-altar-skill"):
            self.assertIn(expected, text)
        self.assertNotIn("--boss-skills", args)
        self.assertNotIn("hero-1", args)
        self.assertEqual(RunConfig.from_dict({"mode": "dragon", "dragon": "x"}).dragon, "legendary")
        self.assertNotIn("--salvage-purple", config.arguments())
        self.assertIn("--salvage-purple", replace(config, salvage_purple=True).arguments())
        dungeon = RunConfig(mode="dungeon", dungeon="expert", boss_skills="hero-9",
                            dragon_boss_skills="hero-4,smith", dragon_disabled_skills="hero-2").arguments()
        self.assertIn("--boss-skills hero-4 smith", " ".join(dungeon))
        self.assertNotIn("hero-9", dungeon)
        self.assertIn("--dungeon expert", " ".join(dungeon))
        self.assertIn("hero-2", dungeon)
        self.assertNotIn("--salvage-every", dungeon)
        config.salvage_count = "0"
        self.assertRaises(ValueError, config.arguments)
        self.assertNotIn("--dragon", RunConfig().arguments())


if __name__ == "__main__":
    unittest.main()
