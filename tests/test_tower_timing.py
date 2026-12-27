"""Offline regression tests for tower upgrades around Home and slow ADB taps."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from autoplay import Player, Screen
from tower_upgrade import DETAIL_CLOSE, LV_UP_10, TowerUpgrade


class TowerTimingTests(unittest.TestCase):
    def setUp(self):
        self.report = Mock()
        self.tower = TowerUpgrade(self.report, gem_threshold=30)
        self.home = Screen("home", gems=60, layout="hero")

    def test_victory_wait_samples_home_before_next_battle_or_replay(self):
        for mode in ("wave", "skip30", "replay"):
            with self.subTest(mode=mode):
                tower = TowerUpgrade(self.report, gem_threshold=30)
                player = Player(mode, self.report, tower=tower, watch_ads=True)
                player.feed(0, Screen("battle"))
                player.feed(1, Screen("victory"))
                for t in (2, 2.4, 3.2):
                    self.assertIsNone(player.feed(t, self.home))
                self.assertEqual(player.feed(3.7, self.home).name, "show castle layers")

    def test_balance_changes_at_end_of_wait(self):
        player = Player("wave", self.report, tower=self.tower)
        player.feed(0, Screen("victory"))
        player.feed(1, Screen("home", gems=29, layout="hero"))
        enough = Screen("home", gems=30, layout="hero")
        self.assertIsNone(player.feed(2.7, enough))
        self.assertEqual(player.feed(3, enough).name, "show castle layers")

    def test_get_offer_keeps_priority_then_tower_checks_balance_on_return(self):
        player = Player("wave", self.report, tower=self.tower)
        offer = Screen("gold", (626, 649), gems=60, layout="hero")
        player.feed(0, offer)
        self.assertEqual(player.feed(0.4, offer).name, "open gold ad (GET)")
        player.feed(1, Screen("ad_playing"))
        player.feed(5, offer)
        self.assertIsNone(player.feed(6, offer))
        self.assertEqual(player.feed(6.4, offer).name, "show castle layers")

    def test_unreadable_home_is_bounded_and_next_wave_can_retry(self):
        for screen in (Screen("home", layout="hero"), Screen("home", gems=60)):
            with self.subTest(screen=screen):
                tower = TowerUpgrade(self.report, gem_threshold=30)
                player = Player("wave", self.report, tower=tower)
                player.feed(0, screen)
                self.assertIsNone(player.feed(1, screen))
                self.assertEqual(player.feed(2.6, screen).name, "start next Battle")
                self.assertIsNone(player.feed(2.7, self.home))
                self.assertIsNone(player.feed(3, self.home))
                player.feed(4, Screen("battle"))
                player.feed(5, self.home)
                self.assertEqual(player.feed(5.3, self.home).name, "show castle layers")

    def test_below_threshold_does_not_delay_normal_battle(self):
        player = Player("wave", self.report, tower=self.tower)
        low = Screen("home", gems=29, layout="hero")
        player.feed(0, low)
        self.assertEqual(player.feed(0.9, low).name, "start next Battle")

    def test_drop_below_threshold_in_panel_closes_and_rearms_next_wave(self):
        player = Player("wave", self.report, tower=self.tower)
        home = Screen("home", gems=30, layout="castle")
        player.feed(0, home)
        self.assertEqual(player.feed(0.3, home).name, "open Castle tower")
        panel = Screen("tower", gems=29, level=1290, cost=1)
        player.feed(1, panel)
        self.assertEqual(player.feed(1.3, panel).point, DETAIL_CLOSE)
        player.feed(2, self.home)
        self.assertIsNone(player.feed(2.3, self.home))
        self.assertEqual(player.feed(3, self.home).name, "start next Battle")
        player.feed(4, Screen("battle"))
        player.feed(5, Screen("victory"))
        player.feed(6, self.home)
        self.assertEqual(player.feed(8, self.home).name, "show castle layers")


class TowerConfirmationTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "tower.json"
        self.tower = TowerUpgrade(Mock(), self.path, gem_threshold=30)
        self.before = Screen("tower", level=1290, gems=50, cost=1, bulk_cost=10)
        self.after = Screen("tower", level=1300, gems=40, cost=1, bulk_cost=10)
        self.tower.feed(18, self.before)
        self.tap = self.tower.feed(18.25, self.before)[1]
        self.assertEqual(self.tap.point, LV_UP_10)
        self.tower.record_tap(self.tap)

    def test_slow_first_capture_does_not_repeat_bulk_tap(self):
        self.assertIsNone(self.tower.feed(19.3, self.before)[1])
        self.tower.feed(19.6, self.after)
        self.assertEqual(self.tower.feed(20, self.after)[1].charge, (40, 1300, 10, 10))
        self.assertEqual(self.tower.batch.confirmed, 10)

    def test_late_success_during_retry_recheck_keeps_pending_tap_in_memory(self):
        self.tower.feed(19.3, self.before)
        retry = self.tower.feed(20.3, self.before)[1]
        self.assertEqual(retry.charge, self.tap.charge)
        self.tower.suspend()  # pre-tap screenshot differs, retry was never sent
        self.assertEqual(self.tower.batch.pending_cost, 10)
        self.assertFalse(self.path.exists())
        self.tower.feed(20.6, self.after)
        self.assertEqual(self.tower.feed(21, self.after)[1].charge, (40, 1300, 10, 10))
        self.assertEqual(self.tower.batch.confirmed, 10)
        self.assertEqual(self.tower.missed_taps, 0)

    def test_new_run_ignores_old_tower_state_and_never_archives_it(self):
        self.assertEqual(list(self.path.parent.iterdir()), [])
        old = b'{"level":1290,"gems":50,"restore_hero":true,"pending_cost":10,"pending_levels":10}'
        self.path.write_bytes(old)
        restarted = TowerUpgrade(Mock(), self.path, gem_threshold=30)
        self.assertIsNone(restarted.batch)
        self.assertFalse(restarted.active)
        restarted.feed(0, self.after)
        action = restarted.feed(0.3, self.after)[1]
        self.assertEqual(action.charge, (40, 1300, 10, 10))
        restarted.record_tap(action)
        restarted.feed(1, Screen("unknown"))
        self.assertEqual(restarted.feed(6, self.after)[1].point, DETAIL_CLOSE)
        self.assertEqual(self.path.read_bytes(), old)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_ignored_taps_retry_only_same_charge_and_stop_after_three(self):
        for t in (19, 21, 23):
            self.assertIsNone(self.tower.feed(t, self.before)[1])
            retry = self.tower.feed(t + 1, self.before)[1]
            self.assertEqual(retry.charge, self.tap.charge)
            self.tower.record_tap(retry)
        self.tower.feed(25, self.before)
        self.assertEqual(self.tower.feed(26, self.before)[1].point, DETAIL_CLOSE)
        self.assertEqual(self.tower.batch.confirmed, 0)
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_changed_price_cannot_turn_pending_bulk_into_single(self):
        changed = Screen("tower", level=1290, gems=50, cost=1, bulk_cost=None)
        for t in (19, 19.4, 20.5):
            self.assertIsNone(self.tower.feed(t, changed)[1])
        self.assertEqual(self.tower.feed(24, changed)[1].point, DETAIL_CLOSE)
        self.assertEqual(self.tower.batch.confirmed, 0)
