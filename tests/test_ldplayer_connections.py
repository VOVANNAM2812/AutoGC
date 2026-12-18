"""LDPlayer transports must stay attached to the selected instance."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import autoplay
import emulator


class LDPlayerConnectionsTests(unittest.TestCase):
    def test_second_instance_connects_to_its_own_port_without_touching_first(self):
        with patch.object(emulator, "_adb_state", side_effect=lambda _adb, serial:
                          "device" if serial == "emulator-5554" else ""), \
                patch.object(emulator, "_connect_tcp_adb", return_value=True) as connect:
            self.assertEqual(emulator.ensure_adb_connected(Path("adb.exe"), "emulator-5554"), "emulator-5554")
            self.assertEqual(emulator.ensure_adb_connected(Path("adb.exe"), "emulator-5556"), "127.0.0.1:5557")
        connect.assert_called_once_with(Path("adb.exe"), "127.0.0.1:5557")

    def test_disabled_adb_reports_selected_config_instead_of_using_another_device(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "vms" / "config" / "leidian1.config"
            config.parent.mkdir(parents=True)
            config.write_text('{"basicSettings.adbDebug": 0}', encoding="utf-8")
            with patch.object(emulator, "_adb_state", return_value=""), \
                    patch.object(emulator, "_connect_tcp_adb") as connect, \
                    self.assertRaisesRegex(RuntimeError, "LDPlayer instance 1: ADB is disabled"):
                emulator.ensure_adb_connected(Path(directory) / "adb.exe", "emulator-5556")
            connect.assert_not_called()

    def test_missing_emulator_transport_retries_command_only_on_matching_tcp_port(self):
        error = subprocess.CalledProcessError(1, ["adb.exe"], stderr=b"device 'emulator-5556' not found")
        with patch.object(emulator, "run", side_effect=[error, b"instance-one"]) as run, \
                patch.object(emulator, "_connect_tcp_adb", return_value=True) as connect:
            self.assertEqual(emulator.adb_run(Path("adb.exe"), "emulator-5556", "shell", "getprop"), b"instance-one")
        connect.assert_called_once_with(Path("adb.exe"), "127.0.0.1:5557")
        self.assertEqual(run.call_args.args[1:3], ("-s", "127.0.0.1:5557"))

    def test_tcp_and_emulator_aliases_share_lock_but_different_instances_do_not(self):
        first = emulator.resolve_target(emulator="ldplayer", index=0)
        second = emulator.resolve_target(emulator="ldplayer", index=1)
        second_tcp = emulator.resolve_target(emulator="ldplayer", serial="127.0.0.1:5557")
        self.assertEqual(second_tcp.index, 1)
        self.assertNotEqual(autoplay._device_lock_key(first), autoplay._device_lock_key(second))
        self.assertEqual(autoplay._device_lock_key(second), autoplay._device_lock_key(second_tcp))
        with self.assertRaises(ValueError):
            emulator.resolve_target(emulator="ldplayer", index=0, serial="127.0.0.1:5557")


if __name__ == "__main__":
    unittest.main()
