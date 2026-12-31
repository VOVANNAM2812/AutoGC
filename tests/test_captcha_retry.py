"""Exercise repeated CAPTCHA rounds through the real autoplay loop."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import autoplay
from emulator import EmulatorTarget


class CaptchaRetryTests(unittest.TestCase):
    def run_rounds(self, samples, outcome, mode="wave"):
        clock = SimpleNamespace(now=10.0)
        frame = Image.new("RGB", (1280, 720))
        target = EmulatorTarget(
            emulator="ldplayer", adb=Path("adb.exe"), serial="emulator-5554",
            instance="0", display_name="LDPlayer 0", index=0,
        )
        args = SimpleNamespace(
            mode=mode, dragon="legendary", dungeon="beginner", salvage_every=10, salvage_count=10, salvage_purple=False, skip=None, tap=True, video=None, seconds=600,
            serial=target.serial, humanize=False, ads=True, auto_captcha=True,
            upgrade_hero=None, upgrade_tower=None, upgrade_gems=None, upgrade_levels=None,
        )

        def capture(*_args, **_kwargs):
            for elapsed, _screen, _start_visible in samples:
                clock.now = 10.0 + elapsed
                yield elapsed, frame, None

        report = Mock()
        attempt_times = []
        ready = {elapsed: visible for elapsed, _screen, visible in samples}

        def solve(*_args, **_kwargs):
            attempt_times.append(round(clock.now - 10.0, 3))
            return outcome

        with patch.object(autoplay, "monotonic", side_effect=lambda: clock.now), \
                patch.object(autoplay, "ensure_adb_connected", return_value=target.serial), \
                patch.object(autoplay, "adb_frames", side_effect=capture), \
                patch.object(autoplay, "foreground_window", return_value=("com.raongames.growcastle", "game")), \
                patch.object(autoplay, "Vision") as vision, \
                patch.object(autoplay, "watch_target", side_effect=solve) as solver, \
                patch.object(autoplay, "restart_ldplayer") as recovery, \
                patch("builtins.print"):
            vision.return_value.classify.side_effect = [autoplay.Screen(screen) for _, screen, _ in samples]
            vision.return_value.captcha_start_visible.side_effect = lambda _: ready[round(clock.now - 10.0, 3)]
            autoplay.play(args, target, report, None)
        recovery.assert_not_called()
        return solver, report, attempt_times

    def test_solver_keeps_trying_past_third_attempt(self):
        for outcome, delay in ((False, 3), (True, 3), (autoplay.TOP_FALLBACK, 10)):
            with self.subTest(outcome=outcome):
                samples = [(delay * attempt, "captcha", True) for attempt in range(7)]
                solver, report, attempt_times = self.run_rounds(samples, outcome)
                self.assertEqual(solver.call_count, 7)
                self.assertEqual(attempt_times, [delay * attempt for attempt in range(7)])
                self.assertFalse(any("manual solution" in entry.args[1] for entry in report.call_args_list))
                if outcome == autoplay.TOP_FALLBACK:
                    self.assertTrue(any("CAPTCHA attempt 7:" in entry.args[1]
                                        for entry in report.call_args_list))

    def test_dragon_and_dungeon_solve_the_captcha_and_play_on(self):
        for mode in ("dragon", "dungeon"):
            with self.subTest(mode=mode):
                samples = [(0, "battle", False), (1, "captcha", True), (4, "captcha", True)]
                samples += [(5 + step / 4, "home", False) for step in range(4)]
                solver, report, attempt_times = self.run_rounds(samples, True, mode)
                self.assertEqual(attempt_times, [1, 4])
                messages = [entry.args[1] for entry in report.call_args_list]
                self.assertIn("Game screen restored: resumed", messages)
                self.assertIn(f"{mode.capitalize()} round 1 finished", messages)

    def test_retry_waits_for_delay_and_start_button(self):
        samples = [
            (0, "captcha", True),
            (9.9, "captcha", True),  # Within the 10-second fallback wait.
            (10, "captcha", False),  # Wait expired, but START is still absent.
            (11, "captcha", True),
            (20.9, "captcha", True),
            (21, "captcha", True),
        ]
        solver, _, attempt_times = self.run_rounds(samples, autoplay.TOP_FALLBACK)
        self.assertEqual(solver.call_count, 3)
        self.assertEqual(attempt_times, [0, 11, 21])

    def test_counter_resets_after_game_resumes(self):
        samples = [(10 * attempt, "captcha", True) for attempt in range(4)]
        samples.extend([(31, "battle", False), (31.5, "battle", False), (32, "captcha", True)])
        solver, report, _ = self.run_rounds(samples, autoplay.TOP_FALLBACK)
        self.assertEqual(solver.call_count, 5)
        labels = [entry.args[1].split(":", 1)[0] for entry in report.call_args_list
                  if entry.args[1].startswith("CAPTCHA attempt ")]
        self.assertEqual(labels, ["CAPTCHA attempt 1", "CAPTCHA attempt 2", "CAPTCHA attempt 3",
                                  "CAPTCHA attempt 4", "CAPTCHA attempt 1"])


if __name__ == "__main__":
    unittest.main()
