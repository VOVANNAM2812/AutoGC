"""Recovery exercises use fake ADB/console commands; no emulator is restarted."""

from dataclasses import replace
from io import BytesIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import autoplay
import bluestacks_captcha
import emulator
import ldplayer_recovery as recovery


def target(**kwargs):
    return replace(emulator.EmulatorTarget(
        emulator="ldplayer", adb=Path("adb.exe"), serial="emulator-5556",
        index=1, instance="1", display_name="LDPlayer 1", ldconsole=Path("ldconsole.exe"),
    ), **kwargs)


def args(**kwargs):
    values = dict(mode="wave", skip=None, tap=True, video=None, seconds=600,
                  serial="emulator-5556", humanize=False, ads=True, auto_captcha=False,
                  upgrade_hero=None, upgrade_tower=None, upgrade_gems=None, upgrade_levels=None)
    values.update(kwargs)
    return SimpleNamespace(**values)


class RecoveryIntegrationTests(unittest.TestCase):
    def test_screenshot_failure_reaches_recovery_without_extra_window_capture(self):
        device = target()
        with patch.object(bluestacks_captcha, "enable_dpi_awareness"), \
                patch.object(bluestacks_captcha, "ensure_adb_connected", return_value=device.serial), \
                patch.object(bluestacks_captcha, "foreground_activity", return_value="game"), \
                patch.object(bluestacks_captcha, "adb_run", return_value=b"") as capture, \
                patch.object(bluestacks_captcha, "target_window_handle") as window, \
                patch("builtins.print"):
            with self.assertRaises(emulator.ScreenshotFailure) as error:
                bluestacks_captcha.watch_target(device, 15, True, start_screen=Mock())
        self.assertEqual(capture.call_count, 5)
        self.assertTrue(recovery.is_ldplayer_failure(device, error.exception))
        window.assert_not_called()

    def test_five_corrupt_images_restart_selected_instance_reopen_and_resume(self):
        clock = SimpleNamespace(now=0.0)
        stream = BytesIO()
        Image.new("RGB", (16, 9)).save(stream, format="PNG")
        png = stream.getvalue()
        report = Mock()
        foreground = (recovery.GAME_PACKAGE, "game")
        with TemporaryDirectory() as tmp:
            console_path = Path(tmp) / "ldconsole.exe"
            console_path.touch()
            device = target(ldconsole=console_path)
            with patch.object(autoplay, "monotonic", side_effect=lambda: clock.now), \
                    patch.object(autoplay, "sleep", side_effect=lambda _: setattr(clock, "now", 1)), \
                    patch.object(autoplay, "ensure_adb_connected", return_value=device.serial) as connect, \
                    patch.object(autoplay, "adb_run", side_effect=[png[:-15]] * 5 + [png]) as capture, \
                    patch.object(autoplay, "foreground_window", return_value=foreground), \
                    patch.object(autoplay, "Vision") as vision, \
                    patch.object(recovery, "monotonic", side_effect=lambda: clock.now), \
                    patch.object(recovery, "_run_ldconsole", side_effect=[
                        b"", b"1,Selected,0,0,0,-1,-1", b"", b"",
                    ]) as console, \
                    patch.object(recovery, "adb_run", return_value=b"1") as boot, \
                    patch.object(recovery, "foreground_window", return_value=foreground), \
                    patch("builtins.print"):
                vision.return_value.classify.return_value = autoplay.Screen("home")
                autoplay.play(args(seconds=1), device, report, None)
        self.assertEqual(capture.call_count, 6)
        self.assertEqual(connect.call_count, 2)
        self.assertEqual([c.args for c in console.call_args_list], [
            (device, "quit", "--index", 1), (device, "list2"),
            (device, "launch", "--index", 1),
            (device, "runapp", "--index", 1, "--packagename", recovery.GAME_PACKAGE),
        ])
        boot.assert_called_once_with(device.adb, device.serial, "shell", "getprop",
                                     "sys.boot_completed", timeout=5)
        vision.return_value.classify.assert_called_once()
        self.assertTrue(any("5/5" in entry.args[1] for entry in report.call_args_list))

    def test_window_timeout_closes_old_resources_and_resumes_with_same_deadline(self):
        clock = SimpleNamespace(now=10.0)
        frame = Image.new("RGB", (1280, 720))
        focus = Mock()
        focus.result.side_effect = subprocess.TimeoutExpired(
            ["adb.exe", "-s", "emulator-5556", "shell", "dumpsys", "window"], 8,
        )
        shells = [Mock(), Mock()]

        def restart(*_args, **kwargs):
            shells[0].close.assert_called_once()
            self.assertEqual(kwargs["deadline"], 610)
            clock.now = 75.0
            return True

        with patch.object(autoplay, "monotonic", side_effect=lambda: clock.now), \
                patch.object(autoplay, "ensure_adb_connected", return_value="emulator-5556"), \
                patch.object(autoplay, "SkillTapShell", side_effect=shells), \
                patch.object(autoplay, "adb_frames", side_effect=[iter([(0, frame, focus)]), iter(())]) as frames, \
                patch.object(autoplay, "Vision") as vision, \
                patch.object(autoplay, "restart_ldplayer", side_effect=restart) as recover, \
                patch("builtins.print"):
            autoplay.play(args(), target(), Mock(), Path("upgrade.json"))
        recover.assert_called_once()
        self.assertEqual(vision.call_count, 2)
        self.assertEqual([entry.kwargs["start"] for entry in frames.call_args_list], [10.0, 10.0])
        shells[1].close.assert_called_once()

    def test_failure_in_pending_cast_also_recovers(self):
        frame = Image.new("RGB", (1280, 720))
        timeout = subprocess.TimeoutExpired(["adb.exe", "-s", "emulator-5556", "shell"], 8)
        with patch.object(autoplay, "ensure_adb_connected", return_value="emulator-5556"), \
                patch.object(autoplay, "adb_frames", side_effect=[
                    iter([(0, frame, None), (0.5, frame, None)]), iter(()),
                ]), \
                patch.object(autoplay, "foreground_window", return_value=(recovery.GAME_PACKAGE, "game")), \
                patch.object(autoplay, "Vision") as vision, \
                patch.object(autoplay, "_send_cast", side_effect=timeout), \
                patch.object(autoplay, "restart_ldplayer", return_value=True) as recover, \
                patch("builtins.print"):
            vision.return_value.classify.return_value = autoplay.Screen("battle", ready=(2,))
            autoplay.play(args(), target(), Mock(), None)
        recover.assert_called_once()

    def test_ad_timeout_counts_across_ad_screen_changes_and_resumes(self):
        clock = SimpleNamespace(now=10.0)
        frame = Image.new("RGB", (1280, 720))

        def capture(*_args, **_kwargs):
            for elapsed in (0, 99, 100):
                clock.now = 10 + elapsed
                yield elapsed, frame, None
            self.fail("The stalled ad should have triggered recovery")

        captures = iter([capture(), iter(())])
        with patch.object(autoplay, "monotonic", side_effect=lambda: clock.now), \
                patch.object(autoplay, "ensure_adb_connected", return_value="emulator-5556"), \
                patch.object(autoplay, "adb_frames", side_effect=lambda *_a, **_kw: next(captures)), \
                patch.object(autoplay, "foreground_window", return_value=(recovery.GAME_PACKAGE, "game")), \
                patch.object(autoplay, "Vision") as vision, \
                patch.object(autoplay, "restart_ldplayer", return_value=True) as recover, \
                patch.object(autoplay, "human_tap") as tap, \
                patch("builtins.print"):
            vision.return_value.classify.side_effect = [
                autoplay.Screen("ad_playing"), autoplay.Screen("ad_external_overlay"),
                autoplay.Screen("unknown"),
            ]
            autoplay.play(args(), target(), Mock(), None)
        recover.assert_called_once()
        tap.assert_not_called()

    def test_preview_bluestacks_and_purchase_errors_do_not_restart(self):
        timeout = subprocess.TimeoutExpired(["adb.exe", "shell", "dumpsys", "window"], 8)
        for options, device, error in (
            (args(tap=False), target(), timeout),
            (args(), target(emulator="bluestacks"), timeout),
            (args(tap=False), target(), emulator.ScreenshotFailure("5/5")),
            (args(), target(emulator="bluestacks"), emulator.ScreenshotFailure("5/5")),
            (args(), target(), RuntimeError("journal and planned tap disagree")),
        ):
            with self.subTest(options=options, device=device), \
                    patch.object(autoplay, "_play", side_effect=error), \
                    patch.object(autoplay, "restart_ldplayer") as recover:
                with self.assertRaises(type(error)):
                    autoplay.play(options, device, Mock(), None)
                recover.assert_not_called()

    def test_recovery_failure_retries_and_run_deadline_still_stops_session(self):
        clock = SimpleNamespace(now=0.0)

        def sleep(seconds):
            clock.now += seconds

        timeout = subprocess.TimeoutExpired(["adb.exe", "shell"], 8)
        with patch.object(autoplay, "monotonic", side_effect=lambda: clock.now), \
                patch.object(autoplay, "sleep", side_effect=sleep), \
                patch.object(autoplay, "_play", side_effect=timeout) as play, \
                patch.object(autoplay, "restart_ldplayer", side_effect=RuntimeError("boot failed")) as recover:
            autoplay.play(args(seconds=10), target(), Mock(), None)
        self.assertEqual(clock.now, 10)
        self.assertEqual(recover.call_count, 2)
        play.assert_called_once()


class RestartCommandsTests(unittest.TestCase):
    def test_restarts_only_selected_instance_then_waits_for_boot_and_game(self):
        clock = SimpleNamespace(now=0.0)
        listing = iter([
            b"0,Other,1,2,1,900,901\n1,Selected,3,4,1,100,101\n",
            b"0,Other,1,2,1,900,901\n1,Selected,0,0,0,-1,-1\n",
        ])
        events = []

        def console(executable, *command, **_kwargs):
            events.append(command)
            return next(listing) if command == ("list2",) else b""

        def sleep(seconds):
            clock.now += seconds

        with TemporaryDirectory() as directory:
            console_path = Path(directory) / "ldconsole.exe"
            console_path.touch()
            with patch.object(recovery, "run", side_effect=console), \
                    patch.object(recovery, "monotonic", side_effect=lambda: clock.now), \
                    patch.object(recovery, "sleep", side_effect=sleep), \
                    patch.object(recovery, "adb_run", side_effect=[b"0", b"1"]) as adb, \
                    patch.object(recovery, "foreground_window", side_effect=[
                        ("com.android.launcher3", "launcher"), (recovery.GAME_PACKAGE, "game"),
                    ]):
                self.assertTrue(recovery.restart_ldplayer(target(ldconsole=console_path), Mock()))
        self.assertEqual(events, [
            ("quit", "--index", 1), ("list2",), ("list2",),
            ("launch", "--index", 1), ("runapp", "--index", 1, "--packagename", recovery.GAME_PACKAGE),
        ])
        self.assertTrue(all(entry.args[1] == "emulator-5556" for entry in adb.call_args_list))

    def test_frozen_instance_force_kills_only_its_own_pids(self):
        clock = SimpleNamespace(now=0.0)

        def console(executable, *command, **_kwargs):
            if command == ("quit", "--index", 1):
                raise subprocess.TimeoutExpired([str(executable), *command], 15)
            if command == ("list2",):
                if clock.now < 16:
                    return b"0,Other,1,2,1,900,901\n1,Selected,3,4,1,100,101\n"
                return b"1,Selected,0,0,0,-1,-1\n"
            return b""

        with TemporaryDirectory() as directory:
            console_path = Path(directory) / "ldconsole.exe"
            console_path.touch()
            with patch.object(recovery, "run", side_effect=console) as run, \
                    patch.object(recovery, "monotonic", side_effect=lambda: clock.now), \
                    patch.object(recovery, "sleep", side_effect=lambda seconds: setattr(clock, "now", clock.now + seconds)), \
                    patch.object(recovery, "adb_run", return_value=b"1"), \
                    patch.object(recovery, "foreground_window", return_value=(recovery.GAME_PACKAGE, "game")):
                self.assertTrue(recovery.restart_ldplayer(target(ldconsole=console_path), Mock()))
        kills = [entry.args for entry in run.call_args_list if entry.args[0] == "taskkill"]
        self.assertEqual(set(kills), {("taskkill", "/PID", 100, "/F"),
                                     ("taskkill", "/PID", 101, "/F")})

    def test_unrecognized_instance_row_cannot_supply_process_ids(self):
        for listing in (b"1,Selected,invalid\n", b"1,Name,with,comma,10,20,1,100,101\n"):
            with self.subTest(listing=listing), patch.object(recovery, "run", return_value=listing):
                with self.assertRaises(RuntimeError):
                    recovery._instance_pids(target())

    def test_expired_run_does_not_stop_or_launch_emulator(self):
        with TemporaryDirectory() as directory:
            console_path = Path(directory) / "ldconsole.exe"
            console_path.touch()
            with patch.object(recovery, "monotonic", return_value=10), patch.object(recovery, "run") as run:
                self.assertFalse(recovery.restart_ldplayer(target(ldconsole=console_path), Mock(), deadline=9))
        run.assert_not_called()

    def test_game_return_clears_watchdog(self):
        player = autoplay.Player("wave", Mock())
        player.feed(0, autoplay.Screen("ad_playing"))
        recovery.check_ad_timeout(player, 99)
        player.feed(98, autoplay.Screen("home"))
        player.feed(99, autoplay.Screen("home"))
        self.assertIsNone(player.ad)
        recovery.check_ad_timeout(player, 110)

    def test_serial_selects_correct_restart_index_and_rejects_mismatch(self):
        self.assertEqual(emulator.resolve_target(emulator="ldplayer", serial="emulator-5558").index, 2)
        with self.assertRaises(ValueError):
            emulator.resolve_target(emulator="ldplayer", serial="emulator-5558", index=0)

    def test_inactivity_timeout_restarts_when_stuck_without_ad(self):
        clock = SimpleNamespace(now=10.0)
        frame = Image.new("RGB", (1280, 720))

        def capture(*_args, **_kwargs):
            for elapsed in (0, 99, 100):
                clock.now = 10 + elapsed
                yield elapsed, frame, None
            self.fail("The stalled non-ad session should have triggered recovery")

        captures = iter([capture(), iter(())])
        with patch.object(autoplay, "monotonic", side_effect=lambda: clock.now), \
                patch.object(autoplay, "ensure_adb_connected", return_value="emulator-5556"), \
                patch.object(autoplay, "adb_frames", side_effect=lambda *_a, **_kw: next(captures)), \
                patch.object(autoplay, "foreground_window", return_value=(recovery.GAME_PACKAGE, "game")), \
                patch.object(autoplay, "Vision") as vision, \
                patch.object(autoplay, "restart_ldplayer", return_value=True) as recover, \
                patch("builtins.print"):
            vision.return_value.classify.return_value = autoplay.Screen("unknown")
            autoplay.play(args(), target(), Mock(), None)
        recover.assert_called_once()

    def test_manual_captcha_pauses_inactivity_timeout(self):
        player = autoplay.Player("wave", Mock(), auto_captcha=False)
        player.feed(0, autoplay.Screen("captcha"))
        self.assertTrue(player.paused)
        recovery.check_inactivity_timeout(player, 150.0, 0.0, pause_inactivity=True)
        with self.assertRaises(recovery.LDPlayerRestartRequired):
            recovery.check_inactivity_timeout(player, 150.0, 0.0, pause_inactivity=False)

    def test_is_ldplayer_failure_matches_tcp_alias_unavailable_only(self):
        dev = target(serial="emulator-5556")
        self.assertTrue(recovery.is_ldplayer_failure(
            dev, RuntimeError("ADB device 127.0.0.1:5557 is unavailable. Make sure it is running.")
        ))
        self.assertFalse(recovery.is_ldplayer_failure(
            dev, RuntimeError("LDPlayer instance 1: ADB is disabled in leidian1.config.")
        ))
        self.assertFalse(recovery.is_ldplayer_failure(
            dev, RuntimeError("ADB device 127.0.0.1:5555 is unavailable.")
        ))

    def test_transient_list2_and_runapp_errors_retry_during_restart(self):
        clock = SimpleNamespace(now=0.0)
        list_responses = iter([
            b"1,Selected,invalid\n",
            b"1,Selected,0,0,0,-1,-1\n",
        ])
        runapp_calls = {"count": 0}

        def console(executable, *command, **_kwargs):
            if command == ("list2",):
                return next(list_responses)
            if command[:2] == ("runapp", "--index"):
                runapp_calls["count"] += 1
                if runapp_calls["count"] == 1:
                    raise subprocess.TimeoutExpired([str(executable), *command], 15)
            return b""

        with TemporaryDirectory() as directory:
            console_path = Path(directory) / "ldconsole.exe"
            console_path.touch()
            with patch.object(recovery, "run", side_effect=console), \
                    patch.object(recovery, "monotonic", side_effect=lambda: clock.now), \
                    patch.object(recovery, "sleep", side_effect=lambda s: setattr(clock, "now", clock.now + s)), \
                    patch.object(recovery, "adb_run", return_value=b"1"), \
                    patch.object(recovery, "foreground_window", side_effect=lambda *_a: (
                        (recovery.GAME_PACKAGE, "game") if runapp_calls["count"] >= 2
                        else ("com.android.launcher3", "launcher")
                    )):
                self.assertTrue(recovery.restart_ldplayer(target(ldconsole=console_path), Mock()))
        self.assertEqual(runapp_calls["count"], 2)


if __name__ == "__main__":
    unittest.main()
