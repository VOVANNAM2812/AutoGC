"""Timing tests for live ADB frame capture."""

from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
import struct
import unittest
from unittest.mock import Mock, call, patch

from PIL import Image

import autoplay
from emulator import EmulatorTarget, ScreenshotFailure


class CaptureTimingTests(unittest.TestCase):
    @staticmethod
    def png_frame():
        buffer = BytesIO()
        Image.new("RGB", (16, 9)).save(buffer, format="PNG")
        return buffer.getvalue()

    def test_bad_screenshots_are_discarded_and_success_resets_streak(self):
        png = self.png_frame()
        # Include a broken IDAT with the final chunk intact to exercise lazy decoding.
        bad = [b"", b"invalid", png[:-1], png[:41] + png[-12:]]
        report = Mock()
        with patch.object(autoplay, "sleep"), \
                patch.object(autoplay, "adb_run", side_effect=(bad + [png]) * 2) as adb:
            frames = autoplay.adb_frames("adb", "device", 0, report=report)
            self.addCleanup(frames.close)
            for _ in range(2):
                self.assertEqual(next(frames)[1].size, (16, 9))
        self.assertEqual(adb.call_count, 10)
        self.assertEqual(report.call_count, 8)
        for entry, count in zip(report.call_args_list, [1, 2, 3, 4] * 2):
            self.assertIn(f"({count}/5)", entry.args[1])

    def test_retry_discards_old_focus_and_refreshes_capture_time(self):
        png = self.png_frame()
        worker = Mock()
        with patch.object(autoplay, "monotonic", side_effect=[10, 11, 11.5, 12]), \
                patch.object(autoplay, "sleep"), \
                patch.object(autoplay, "capture_raw_screen", return_value=None), \
                patch.object(autoplay, "adb_run", side_effect=[png, png[:-8], png]):
            frames = autoplay.adb_frames("adb", "device", 0, start=10, fast_battle=lambda: True,
                                         focus_worker=worker)
            self.addCleanup(frames.close)
            next(frames)  # Raw probe failed. Next frame uses PNG directly.
            worker.reset_mock()
            elapsed, _, focus = next(frames)
            self.assertEqual(elapsed, 2)
            worker.submit.return_value.cancel.assert_called_once()
            self.assertIsNone(focus)

    def test_transport_error_is_not_counted_as_corrupt_png(self):
        with patch.object(autoplay, "adb_run", side_effect=OSError("transport failed")) as adb:
            with self.assertRaisesRegex(OSError, "transport failed"):
                next(autoplay.adb_frames("adb", "device", 0))
            adb.assert_called_once()

    def test_fifth_invalid_image_stops_recapture_before_sixth(self):
        with patch.object(autoplay, "adb_run", return_value=self.png_frame()[:-20]) as adb:
            with self.assertRaisesRegex(ScreenshotFailure, "5/5"):
                next(autoplay.adb_frames("adb", "device", 0))
            self.assertEqual(adb.call_count, 5)

    def test_target_interval_accounts_for_time_already_spent(self):
        png = self.png_frame()
        for humanize in (False, True):
            for spent, expected in ((0.05, 0.13), (0.25, 0)):
                with self.subTest(humanize=humanize, spent=spent), \
                        patch.object(autoplay, "monotonic", side_effect=[10.0, 10.0, 10.0 + spent, 10.3]), \
                        patch.object(autoplay, "sleep") as sleep, \
                        patch.object(autoplay, "adb_run", return_value=png) as adb:
                    frames = autoplay.adb_frames("adb", "device", 0, humanize=humanize)
                    first = next(frames)
                    second = next(frames)
                    frames.close()
                    self.assertEqual(first[0], 0)
                    self.assertAlmostEqual(second[0], 0.3)
                    self.assertEqual(adb.call_count, 2)
                    self.assertAlmostEqual(sleep.call_args.args[0], expected)

    def test_screenshot_interval_applies_to_battle_and_home(self):
        png = self.png_frame()
        for in_battle in (False, True):
            with self.subTest(in_battle=in_battle), \
                    patch.object(autoplay, "monotonic", side_effect=[10.0, 10.05, 10.3]), \
                    patch.object(autoplay, "sleep") as sleep, \
                    patch.object(autoplay, "adb_run", return_value=png), \
                    patch.object(autoplay, "capture_raw_screen", return_value=Image.new("RGB", (16, 9))):
                frames = autoplay.adb_frames(
                    "adb", "device", 0, start=10.0, fast_battle=lambda: in_battle,
                    screenshot_interval=0.30,
                )
                self.addCleanup(frames.close)
                next(frames)
                next(frames)
                self.assertAlmostEqual(sleep.call_args.args[0], 0.25)

    def test_cli_stream_defaults_and_explicit_overrides(self):
        cases = (
            ("ldplayer", (), False),
            ("ldplayer", ("--battle-stream",), True),
            ("bluestacks", (), True),
            ("bluestacks", ("--no-battle-stream",), False),
        )
        for emulator, flags, expected in cases:
            target = EmulatorTarget(emulator=emulator, adb=Path("adb"), serial="device",
                                    instance="test", display_name="test")
            argv = ["autoplay.py", "--emulator", emulator, "--tap", *flags]
            with self.subTest(emulator=emulator, flags=flags), \
                    patch("sys.argv", argv), \
                    patch.object(autoplay, "resolve_target", return_value=target), \
                    patch.object(autoplay, "ensure_adb_connected", return_value=target.serial), \
                    patch.object(autoplay, "lock_journal", side_effect=lambda *_: nullcontext()), \
                    patch.object(autoplay, "Vision"), \
                    patch.object(autoplay, "adb_frames", return_value=iter(())) as capture, \
                    patch("builtins.print"):
                autoplay.main()
                kwargs = capture.call_args.kwargs
                self.assertEqual(kwargs["battle_capture"].available, expected)
                if emulator == "ldplayer" and not expected:
                    self.assertEqual(kwargs["screenshot_interval"], 0.30)

    def test_raw_capture_reads_android_headers_and_discards_alpha(self):
        pixel = bytes((1, 23, 45, 67))
        for extended_header in (b"", b"\0" * 4):
            with self.subTest(header_length=12 + len(extended_header)), \
                    patch.object(autoplay, "adb_run", return_value=struct.pack("<III", 16, 9, 1)
                                 + extended_header + pixel * 16 * 9):
                screen = autoplay.capture_raw_screen("adb", "device")
                self.assertEqual(screen.size, (16, 9))
                self.assertEqual(screen.getpixel((5, 4)), (1, 23, 45))

    def test_battle_capture_falls_back_to_png_with_fast_timing(self):
        png = self.png_frame()
        focus_worker = Mock()
        focus = focus_worker.submit.return_value
        with patch.object(autoplay, "monotonic", side_effect=[10.0, 10.0, 10.05, 10.15]), \
                patch.object(autoplay, "sleep") as sleep, \
                patch.object(autoplay, "adb_run", side_effect=[b"unsupported", png, png]) as adb:
            frames = autoplay.adb_frames("adb", "device", 0, fast_battle=lambda: True,
                                          focus_worker=focus_worker)
            _, first_image, first_focus = next(frames)
            _, second_image, second_focus = next(frames)
            self.assertEqual(first_image.size, (16, 9))
            self.assertEqual(second_image.size, (16, 9))
            self.assertIsNone(first_focus)
            self.assertIs(second_focus, focus)
            focus.cancel.assert_called_once()
            frames.close()
            self.assertEqual(adb.call_args_list, [
                call("adb", "device", "exec-out", "screencap", timeout=2),
                call("adb", "device", "exec-out", "screencap", "-p"),
                call("adb", "device", "exec-out", "screencap", "-p"),
            ])
            self.assertAlmostEqual(sleep.call_args.args[0], 0.1)

    def test_battle_stream_uses_native_size_and_closes_when_battle_ends(self):
        png = self.png_frame()
        battle_capture = autoplay.BattleCapture()
        stream_frame = Image.new("RGB", (16, 9), "green")
        with patch.object(autoplay, "sleep"), \
                patch.object(autoplay, "adb_run", return_value=png) as adb, \
                patch.object(autoplay, "BattleFrameStream") as stream, \
                patch.object(autoplay, "capture_raw_screen") as raw:
            stream.return_value.next_frame.return_value = (20.25, stream_frame)
            frames = autoplay.adb_frames(
                "adb", "device", 0, start=20.0, battle_capture=battle_capture,
                fast_battle=Mock(side_effect=[False, True, False]),
            )
            self.addCleanup(frames.close)
            self.addCleanup(battle_capture.close)
            next(frames)
            self.assertEqual(next(frames), (0.25, stream_frame, None))
            next(frames)
            stream.assert_called_once_with("adb", "device", (16, 9))
            stream.return_value.close.assert_called_once()
            raw.assert_not_called()
            self.assertEqual(adb.call_count, 2)

    def test_unsupported_battle_stream_falls_back_once_for_the_session(self):
        png = self.png_frame()
        battle_capture = autoplay.BattleCapture()
        raw_frame = Image.new("RGB", (16, 9), "green")
        with patch.object(autoplay, "sleep"), \
                patch.object(autoplay, "adb_run", return_value=png), \
                patch.object(autoplay, "BattleFrameStream") as stream, \
                patch.object(autoplay, "capture_raw_screen", return_value=raw_frame):
            stream.return_value.next_frame.return_value = None
            frames = autoplay.adb_frames(
                "adb", "device", 0, battle_capture=battle_capture,
                fast_battle=Mock(side_effect=[False, True, True]),
            )
            self.addCleanup(frames.close)
            self.addCleanup(battle_capture.close)
            next(frames)
            self.assertIs(next(frames)[1], raw_frame)
            self.assertIs(next(frames)[1], raw_frame)
            stream.assert_called_once()
            stream.return_value.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
