from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, patch

from desktop_backend import RunConfig
import ldplayer_launcher as launcher


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.console = Path(self.directory.name) / "ldconsole.exe"
        self.console.touch()
        self.console.with_name("adb.exe").touch()
        self.config = RunConfig(emulator="ldplayer", target_kind="index", target="2",
                                ldconsole=str(self.console))

    def test_closed_instance_boots_before_launching_game(self):
        def command(exe, *args, **kwargs):
            return b"2,LDPlayer-2,0,0,0,-1,-1\n" if args == ("list2",) else b""

        with patch.object(launcher, "run", side_effect=command) as run, \
                patch.object(launcher, "adb_run", side_effect=[b"0", b"1", b"package:/data/app/game.apk\n"]) as adb, \
                patch.object(launcher, "foreground_window", return_value=(launcher.GAME_PACKAGE, "game")), \
                patch.object(Event, "wait", return_value=False):
            self.assertEqual(launcher.open_ldplayer_game(self.config, Mock()), 2)
        self.assertEqual([call.args[1:] for call in run.call_args_list], [
            ("list2",), ("launch", "--index", 2),
            ("runapp", "--index", 2, "--packagename", launcher.GAME_PACKAGE),
        ])
        self.assertTrue(all(call.args[1] == "emulator-5558" for call in adb.call_args_list))

    def test_running_instance_is_reused_without_reboot(self):
        with patch.object(launcher, "run", return_value=b"2,LDPlayer-2,1,2,1,100,101\n") as run, \
                patch.object(launcher, "adb_run", side_effect=[b"1", b"package:/game.apk"]), \
                patch.object(launcher, "foreground_window", return_value=(launcher.GAME_PACKAGE, "game")):
            self.assertEqual(launcher.open_ldplayer_game(self.config, Mock()), 2)
        self.assertEqual([call.args[1] for call in run.call_args_list], ["list2", "runapp"])

    def test_missing_game_is_reported_without_launching_app(self):
        with patch.object(launcher, "run", return_value=b"2,name,1,2,1,100,101\n") as run, \
                patch.object(launcher, "adb_run", side_effect=[b"1", b""]), \
                self.assertRaisesRegex(RuntimeError, "chưa được cài"):
            launcher.open_ldplayer_game(self.config, Mock())
        self.assertEqual(run.call_count, 1)

    def test_missing_instance_is_not_launched(self):
        with patch.object(launcher, "run", return_value=b"0,name,0,0,0,-1,-1\n") as run, \
                self.assertRaisesRegex(ValueError, "instance 2"):
            launcher.open_ldplayer_game(self.config, Mock())
        self.assertEqual(run.call_count, 1)

    def test_cancel_during_boot_prevents_game_launch(self):
        cancel = Event()

        def waiting(*args, **kwargs):
            cancel.set()
            raise subprocess.TimeoutExpired("adb", 5)

        with patch.object(launcher, "run", return_value=b"2,name,0,0,0,-1,-1\n") as run, \
                patch.object(launcher, "adb_run", side_effect=waiting):
            self.assertIsNone(launcher.open_ldplayer_game(self.config, Mock(), cancel=cancel))
        self.assertEqual([call.args[1] for call in run.call_args_list], ["list2", "launch"])

    def test_unresponsive_boot_has_bounded_wait(self):
        with patch.object(launcher, "run", return_value=b"2,name,1,2,1,100,101\n"), \
                patch.object(launcher, "adb_run") as adb, \
                self.assertRaisesRegex(RuntimeError, "chưa sẵn sàng"):
            launcher.open_ldplayer_game(self.config, Mock(), boot_timeout=0)
        adb.assert_not_called()

    def test_game_must_reach_foreground_before_success(self):
        with patch.object(launcher, "run", return_value=b"2,name,1,2,1,100,101\n"), \
                patch.object(launcher, "adb_run", side_effect=[b"1", b"package:/game.apk"]), \
                patch.object(launcher, "foreground_window") as foreground, \
                self.assertRaisesRegex(RuntimeError, "chưa thấy cửa sổ game"):
            launcher.open_ldplayer_game(self.config, Mock(), game_timeout=0)
        foreground.assert_not_called()

    def test_target_selection_is_unambiguous(self):
        self.assertEqual(launcher.ldplayer_index(RunConfig(emulator="ldplayer")), 0)
        self.assertEqual(launcher.ldplayer_index(RunConfig(emulator="ldplayer", target_kind="serial", target="emulator-5558")), 2)
        for config in (RunConfig(), RunConfig(emulator="ldplayer", target_kind="index", target="-1"),
                       RunConfig(emulator="ldplayer", target_kind="serial", target="127.0.0.1:5555"),
                       RunConfig(emulator="ldplayer", target_kind="serial", target="emulator-5555")):
            with self.subTest(config=config), self.assertRaises(ValueError):
                launcher.ldplayer_index(config)


if __name__ == "__main__":
    unittest.main()
