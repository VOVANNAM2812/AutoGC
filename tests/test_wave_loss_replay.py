"""Wave loss counting and optional Replay switching; no emulator access."""

from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from autoplay import Player, Screen, TEMPLATES, Vision


class WaveLossReplayTests(unittest.TestCase):
    def lose(self, player, time):
        player.feed(time, Screen("battle"))
        player.feed(time + 0.5, Screen("battle"))
        player.feed(time + 1, Screen("defeat"))
        player.feed(time + 1.1, Screen("defeat"))
        player.feed(time + 1.2, Screen("unknown"))
        player.feed(time + 1.3, Screen("defeat"))

    def test_switches_only_after_four_distinct_losses_and_opens_replay(self):
        player = Player("wave", lambda *_: None, watch_ads=False, auto_replay_on_loss=True)
        for count in range(1, 5):
            self.lose(player, count * 5)
            self.assertEqual(player.consecutive_losses, count)
            self.assertEqual(player.mode, "wave" if count <= 3 else "replay")
        player.feed(25, Screen("home"))
        self.assertEqual(player.feed(26, Screen("home")).name, "open Replay menu")
        player.feed(27, Screen("replay_menu", (857, 623)))
        self.assertEqual(player.feed(27.3, Screen("replay_menu", (857, 623))).name, "start Replay 100%")

    def test_victory_resets_consecutive_losses(self):
        player = Player("wave", lambda *_: None, watch_ads=False, auto_replay_on_loss=True)
        self.lose(player, 0)
        self.lose(player, 5)
        player.feed(8, Screen("victory"))
        self.assertEqual(player.consecutive_losses, 0)
        self.lose(player, 10)
        self.assertEqual(player.consecutive_losses, 1)
        self.assertEqual(player.mode, "wave")

    def test_unchecked_never_switches_and_skip_modes_support_option(self):
        for mode in ("wave", "skip10", "skip20", "skip30"):
            for enabled in (False, True):
                with self.subTest(mode=mode, enabled=enabled):
                    player = Player(mode, lambda *_: None, watch_ads=False, auto_replay_on_loss=enabled)
                    for attempt in range(5):
                        self.lose(player, attempt * 5)
                    self.assertEqual(player.mode, "replay" if enabled else "wave")

    def test_defeat_banner_from_user_video_is_detected_without_zero_hp(self):
        vision = Vision()
        with Image.open(Path(__file__).parent / "fixtures" / "battle_defeat.png") as image:
            rgb = np.asarray(image, dtype=np.int16)
            self.assertEqual(vision.classify(image).name, "defeat")
        for dy in (-3, 0, 3):
            self.assertEqual(vision._classify_game_screen(np.roll(rgb, dy, axis=0)).name, "defeat")
        x0, y0, x1, y1 = TEMPLATES["victory"][0]
        rgb[y0:y1, x0:x1] = vision.templates["victory"]
        self.assertEqual(vision._classify_game_screen(rgb).name, "victory")


if __name__ == "__main__":
    unittest.main()
