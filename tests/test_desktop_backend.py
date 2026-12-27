from contextlib import nullcontext
from pathlib import Path
from queue import Empty, Queue
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from desktop_backend import BOSS_SKILL_SLOTS, ROOT, RunConfig, RunSession, discover_devices, load_profiles, save_profiles


class ConfigTests(unittest.TestCase):
    def test_new_profile_is_preview_and_explicitly_controls_features(self):
        arguments = RunConfig(ads=False, captcha=False).arguments()
        self.assertNotIn("--tap", arguments)
        self.assertIn("--no-ads", arguments)
        self.assertIn("--no-auto-captcha", arguments)
        self.assertIn("--humanize", arguments)

    def test_desktop_options_are_accepted_by_existing_cli_without_running_game(self):
        import autoplay
        target = SimpleNamespace(emulator="bluestacks", instance="Pie64_1", serial="127.0.0.1:5565", conf=None)
        cases = [
            RunConfig(target_kind="instance", target="Pie64_1", mode="skip20", preview=False, boss_skill="archer-2"),
            RunConfig(target_kind="serial", target="127.0.0.1:5565", mode="replay", upgrade="hero", hero_slot="12", gems="30", levels="10", boss_skill="hero-5", boss_altar_skill=True),
            RunConfig(upgrade="tower", gems="60", ads=False, preview=False),
            RunConfig(emulator="ldplayer", target_kind="index", target="2", mode="skip10", humanize=False),
            RunConfig(boss_skills="hero-1,hero-5,archer-2,smith", disabled_skills="hero-3,archer-1", auto_replay_on_loss=True),
        ]
        for config in cases:
            with self.subTest(config=config), patch.object(sys, "argv", ["autoplay.py", *config.arguments()]), \
                    patch.object(autoplay, "resolve_target", return_value=target), \
                    patch.object(autoplay, "lock_journal", side_effect=lambda *args: nullcontext()), \
                    patch.object(autoplay, "play") as play:
                autoplay.main()
                arguments = play.call_args.args[0]
                self.assertEqual(arguments.tap, not config.preview)
                self.assertEqual(arguments.mode, config.mode)
                self.assertEqual(arguments.auto_replay_on_loss, config.auto_replay_on_loss)
                self.assertEqual(arguments.boss_skill, config.boss_skill or None)
                self.assertEqual(arguments.boss_altar_skill, config.boss_altar_skill)
                self.assertEqual(arguments.boss_skills or [], config.boss_skills.split(",") if config.boss_skills else [])
                self.assertEqual(arguments.disabled_skills or [], config.disabled_skills.split(",") if config.disabled_skills else [])
                if config.upgrade == "hero":
                    self.assertEqual((arguments.upgrade_hero, arguments.hero_slot, arguments.upgrade_levels), (30, 12, 10))
                    self.assertIsNone(arguments.upgrade_tower)
                elif config.upgrade == "tower":
                    self.assertEqual(arguments.upgrade_tower, 60)
                    self.assertIsNone(arguments.upgrade_hero)
                    self.assertIsNone(play.call_args.args[3])

    def test_invalid_input_is_rejected_before_launch(self):
        cases = [RunConfig(seconds="-1"), RunConfig(seconds="1.5"), RunConfig(seconds="abc"),
                 RunConfig(upgrade="hero", hero_slot="13"), RunConfig(upgrade="tower", gems="0"),
                 RunConfig(target_kind="index", target="-2"), RunConfig(target_kind="serial", target=""),
                 RunConfig(emulator="ldplayer", target_kind="instance", target="test"),
                 RunConfig(adb=str(ROOT / "missing-adb.exe")), RunConfig(mode="invalid"),
                 RunConfig(boss_skill="hero-10"), RunConfig(boss_skill="archer-3"),
                 RunConfig(boss_skills="hero-1,hero-10"), RunConfig(disabled_skills="archer-3")]
        for config in cases:
            with self.subTest(config=config), self.assertRaises(ValueError):
                config.arguments()

    def test_profiles_round_trip_and_corrupt_settings_recovery(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            first = RunConfig(target_kind="instance", target="Pie64", mode="replay", boss_skill="hero-5", boss_altar_skill=True,
                              boss_skills="hero-1,archer-2", disabled_skills="hero-3,smith")
            second = RunConfig(target_kind="instance", target="Pie64_1", mode="skip30", preview=False, boss_skill="archer-1")
            save_profiles({first.key: first, second.key: second}, second.key, path)
            profiles, last, warning = load_profiles(path)
            self.assertEqual(profiles, {first.key: first, second.key: second})
            self.assertEqual(last, second.key)
            self.assertEqual(warning, "")
            self.assertFalse(path.with_suffix(".tmp").exists())
            for malformed in ("{broken", "[]", '{"profiles": []}'):
                path.write_text(malformed, encoding="utf-8")
                profiles, last, warning = load_profiles(path)
                self.assertEqual(profiles, {})
                self.assertTrue(warning)

    def test_bad_setting_types_do_not_become_live_taps(self):
        config = RunConfig.from_dict({"preview": "false", "seconds": [], "future_option": True})
        self.assertTrue(config.preview)
        self.assertEqual(config.seconds, "0")

    def test_boss_options_cover_engine_slots_and_can_be_disabled_independently(self):
        import autoplay
        self.assertEqual(BOSS_SKILL_SLOTS, autoplay.SKILL_SLOTS)
        for slot in ("", *BOSS_SKILL_SLOTS):
            for altar in (False, True):
                with self.subTest(slot=slot, altar=altar):
                    arguments = RunConfig(boss_skill=slot, boss_altar_skill=altar).arguments()
                    if slot:
                        self.assertEqual(arguments[arguments.index("--boss-skill") + 1], slot)
                    else:
                        self.assertNotIn("--boss-skill", arguments)
                    self.assertIn("--boss-altar-skill" if altar else "--no-boss-altar-skill", arguments)

    def test_old_or_invalid_saved_boss_options_fall_back_to_disabled(self):
        for data in ({"mode": "replay"}, {"boss_skill": "hero-12", "boss_altar_skill": "true"}):
            config = RunConfig.from_dict(data)
            self.assertEqual(config.boss_skill, "")
            self.assertFalse(config.boss_altar_skill)

    def test_saved_skill_lists_preserve_known_selections_and_ignore_invalid_slots(self):
        config = RunConfig.from_dict({"boss_skill": "hero-5", "boss_skills": "hero-1,hero-12,smith",
                                      "disabled_skills": "archer-2,hero-99"})
        self.assertEqual(config.boss_skill, "hero-5")
        self.assertEqual(config.boss_skills, "hero-1,smith")
        self.assertEqual(config.disabled_skills, "archer-2")


class DiscoveryTests(unittest.TestCase):
    def test_bluestacks_discovery_keeps_stable_key_and_does_not_tap(self):
        import emulator
        instance = emulator.BlueStacksInstance("Pie64_1", "Máy phụ", 1, 1, 5565, True)
        window = SimpleNamespace(instance_key="Pie64_1", title="Máy phụ", pid=123)
        with patch.object(emulator, "find_bluestacks_conf", return_value=Path("test.conf")), \
                patch.object(emulator, "parse_bluestacks_conf", return_value=[instance]), \
                patch.object(emulator, "list_bluestacks_windows", return_value=[window]), \
                patch.object(emulator, "adb_run") as adb:
            devices = discover_devices(RunConfig())
        self.assertEqual((devices[0].target, devices[0].state), ("Pie64_1", "Đang mở"))
        adb.assert_not_called()

    def test_ldplayer_discovery_uses_instance_index(self):
        import emulator
        with TemporaryDirectory() as directory:
            console = Path(directory) / "ldconsole.exe"
            console.touch()
            with patch.object(emulator, "run", return_value=b"2,LDPlayer-2,1,2,1,100,101\n3,LDPlayer-3,0,0,0,0,0\n"):
                devices = discover_devices(RunConfig(emulator="ldplayer", ldconsole=str(console)))
            self.assertEqual([(device.kind, device.target, device.state) for device in devices],
                             [("index", "2", "Đang mở"), ("index", "3", "Đã tắt")])


class SessionTests(unittest.TestCase):
    def wait_event(self, events, kind, timeout=12):
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            try:
                event = events.get(timeout=max(0.01, deadline - monotonic()))
            except Empty:
                break
            if event[0] == kind:
                return event
        self.fail(f"No {kind} event within {timeout}s")

    def test_unicode_output_exit_code_and_persistent_log(self):
        with TemporaryDirectory() as directory:
            events = Queue()
            session = RunSession(RunConfig(), events, log_dir=directory,
                                 command=[sys.executable, "-u", "-c", "print('Nhật ký tiếng Việt'); raise SystemExit(3)"])
            self.assertEqual(self.wait_event(events, "log")[2], "Nhật ký tiếng Việt")
            self.assertEqual(self.wait_event(events, "exit")[2], 3)
            self.assertFalse(session.running)
            self.assertIn("Nhật ký tiếng Việt", session.log_path.read_text(encoding="utf-8"))

    def test_tower_activity_is_visible_but_not_saved(self):
        lines = [
            "  0.67s  Tower upgrade triggered at 60 white gems (threshold 30)",
            "  0.67s  TAP show castle layers (380, 457)",
            "  1.75s  TAP open Castle tower (380, 366)",
            "  3.28s  TAP upgrade Tower +10 (10/50, 10 gems) (405, 628)",
            "  4.64s  Tower 10/50 confirmed (level 1290, 50 white gems)",
            "  5.12s  TAP close Tower panel (994, 160)",
            "  5.76s  TAP close Castles menu (1247, 76)",
            "  6.76s  TAP restore hero slots (550, 90)",
            "  8.19s  TAP start next Battle (1191, 648)",
        ]
        with TemporaryDirectory() as directory:
            events = Queue()
            script = f"print(*{lines!r}, sep='\\n')"
            session = RunSession(RunConfig(upgrade="tower"), events, log_dir=directory,
                                 command=[sys.executable, "-u", "-c", script])
            for line in lines:
                self.assertEqual(self.wait_event(events, "log")[2], line)
            self.assertEqual(self.wait_event(events, "exit")[2], 0)
            self.assertEqual(session.log_path.read_text(encoding="utf-8").splitlines(), lines[-1:])

    def test_stop_channel_is_idempotent_and_worker_exits(self):
        with TemporaryDirectory() as directory:
            events = Queue()
            session = RunSession(RunConfig(), events, log_dir=directory,
                                 command=[sys.executable, "-u", "-c", "import sys; print('READY', flush=True); print(sys.stdin.readline().strip())"])
            self.wait_event(events, "log")
            session.stop()
            session.stop()
            self.assertEqual(self.wait_event(events, "exit")[2], 0)
            self.assertIn("STOP", session.log_path.read_text(encoding="utf-8"))
            self.assertFalse(session.running)

    def test_stalled_worker_is_force_stopped(self):
        with TemporaryDirectory() as directory:
            events = Queue()
            session = RunSession(RunConfig(), events, log_dir=directory,
                                 command=[sys.executable, "-u", "-c", "import time; print('READY', flush=True); time.sleep(60)"])
            self.wait_event(events, "log")
            session.stop(grace=0.1)
            self.wait_event(events, "exit")
            self.assertFalse(session.running)

    def test_real_worker_can_be_stopped_during_video_preview(self):
        # Exercise the actual wrapper/CLI and Ctrl+C cleanup on a local video.
        # No emulator is resolved and no taps are sent.
        with TemporaryDirectory() as directory:
            events = Queue()
            session = RunSession(RunConfig(), events, log_dir=directory,
                                 command=[sys.executable, "-u", str(ROOT / "desktop_worker.py"),
                                          "--video", str(ROOT / "video2.mp4"), "--no-ads"])
            try:
                self.wait_event(events, "log")
                session.stop()
                self.assertEqual(self.wait_event(events, "exit")[2], 0)
            finally:
                if session.process.poll() is None:
                    session.process.kill()
                    session.process.wait(timeout=3)


if __name__ == "__main__":
    unittest.main()
