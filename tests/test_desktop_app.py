"""Tk integration checks. Windows are withdrawn; no emulator operations run."""

from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from desktop_app import DesktopApp
from desktop_backend import Device, RunConfig


class DesktopAppTests(unittest.TestCase):
    def setUp(self):
        self.load = patch("desktop_app.load_profiles", return_value=({}, "", ""))
        self.save = patch("desktop_app.save_profiles")
        self.load.start()
        self.save.start()
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = DesktopApp(self.root)
        # Tests drive scan results themselves, rather than touching emulators.
        self.app.scanning = True

    def tearDown(self):
        for callback in self.root.tk.call("after", "info"):
            self.root.after_cancel(callback)
        self.root.destroy()
        self.load.stop()
        self.save.stop()

    def test_instance_switch_remembers_each_configuration(self):
        first = Device("Máy chính", "instance", "Pie64", "Đang mở")
        second = Device("Máy phụ", "instance", "Pie64_1", "Đang mở")
        for row, device in (("first", first), ("second", second)):
            self.app.devices[row] = device
            self.app.device_tree.insert("", "end", iid=row, text=device.name)
        self.app.device_tree.selection_set("first")
        self.app._select_device()
        self.app.variables["mode"].set("replay")
        self.app.variables["gems"].set("80")
        self.app.auto_replay_check.invoke()
        self.app.skill_boss_checks["hero-5"].invoke()
        self.app.skill_boss_checks["archer-1"].invoke()
        self.app.skill_enabled_checks["hero-9"].invoke()
        self.app.boss_altar_check.invoke()
        self.app.device_tree.selection_set("second")
        self.app._select_device()
        self.assertEqual(self.app.variables["mode"].get(), "wave")
        self.assertFalse(self.app.variables["auto_replay_on_loss"].get())
        self.assertFalse(any(variable.get() for variable in self.app.skill_boss.values()))
        self.assertTrue(self.app.skill_enabled["hero-9"].get())
        self.assertFalse(self.app.variables["boss_altar_skill"].get())
        self.app.variables["mode"].set("skip20")
        self.app.device_tree.selection_set("first")
        self.app._select_device()
        self.assertEqual(self.app.variables["mode"].get(), "replay")
        self.assertEqual(self.app.variables["gems"].get(), "80")
        self.assertTrue(self.app._config().auto_replay_on_loss)
        self.assertEqual(self.app._config().boss_skills, "hero-5,archer-1")
        self.assertEqual(self.app._config().disabled_skills, "hero-9")
        self.assertTrue(self.app._config().boss_altar_skill)
        self.assertTrue(self.app.variables["preview"].get())

    def test_boss_controls_can_enable_altar_without_reserving_skill(self):
        self.app.boss_altar_check.invoke()
        arguments = self.app._config().arguments()
        self.assertIn("--boss-altar-skill", arguments)
        self.assertNotIn("--boss-skill", arguments)
        self.app.skill_boss_checks["archer-1"].invoke()
        self.assertEqual(self.app._config().boss_skills, "archer-1")
        self.app.skill_boss_checks["archer-1"].invoke()
        self.assertNotIn("--boss-skills", self.app._config().arguments())

    def test_multiple_boss_checkboxes_and_disabled_skill_are_independent(self):
        for slot in ("hero-1", "hero-5", "archer-2", "smith"):
            self.app.skill_boss_checks[slot].invoke()
        self.app.skill_enabled_checks["hero-5"].invoke()
        self.assertTrue(self.app.skill_boss_checks["hero-5"].instate(["disabled"]))
        config = self.app._config()
        self.assertEqual(set(config.boss_skills.split(",")), {"hero-1", "hero-5", "archer-2", "smith"})
        self.assertEqual(config.disabled_skills, "hero-5")
        self.app.skill_enabled_checks["hero-5"].invoke()
        self.assertFalse(self.app.skill_boss_checks["hero-5"].instate(["disabled"]))
        self.assertTrue(self.app.skill_boss["hero-5"].get())

    def test_dragon_page_keeps_its_own_boss_only_choices(self):
        self.app.dragon_boss_checks["hero-4"].invoke()
        self.app.dragon_boss_checks["hero-5"].invoke()
        self.app.dragon_skill_checks["hero-5"].invoke()
        self.assertTrue(self.app.dragon_boss_checks["hero-5"].instate(["disabled"]))
        config = self.app._config()
        self.assertEqual((config.dragon_boss_skills, config.dragon_disabled_skills), ("hero-4,hero-5", "hero-5"))
        self.assertEqual((config.boss_skills, config.disabled_skills), ("", ""))
        self.app._load(RunConfig())
        self.assertFalse(self.app.dragon_skill_boss["hero-4"].get())
        self.app._load(config)
        self.assertTrue(self.app.dragon_skill_boss["hero-4"].get())

    def test_old_single_boss_selection_loads_as_checkbox_and_can_be_cleared(self):
        self.app._load(RunConfig(boss_skill="hero-8"))
        self.assertTrue(self.app.skill_boss["hero-8"].get())
        self.app.skill_boss_checks["hero-8"].invoke()
        config = self.app._config()
        self.assertEqual(config.boss_skill, "")
        self.assertEqual(config.boss_skills, "")
        self.assertNotIn("--boss-skill", config.arguments())

    def test_manual_selection_still_opens_connection_tab(self):
        self.app._manual()
        self.assertEqual(self.app.notebook.select(), str(self.app.connection_tab))

    def test_upgrade_controls_follow_the_selected_operation(self):
        self.app.upgrade_choice.set("Nâng Hero")
        self.app._upgrade_changed()
        self.assertFalse(self.app.slot_input.instate(["disabled"]))
        self.app.upgrade_choice.set("Nâng Tháp")
        self.app._upgrade_changed()
        self.assertTrue(self.app.slot_input.instate(["disabled"]))
        self.assertFalse(self.app.gems_input.instate(["disabled"]))
        self.app.upgrade_choice.set("Không nâng cấp")
        self.app._upgrade_changed()
        self.assertTrue(self.app.gems_input.instate(["disabled"]))

    def test_invalid_configuration_cannot_spawn_worker(self):
        self.app.variables["seconds"].set("invalid")
        with patch("desktop_app.RunSession") as worker, patch("desktop_app.messagebox.showerror") as error:
            self.app.start()
        worker.assert_not_called()
        error.assert_called_once()

    def test_start_buttons_choose_the_task_and_become_stop(self):
        class FakeSession:
            def __init__(self, config, events):
                self.config, self.key, self.running, self.stopping = config, config.key, True, False
                self.process, self.log_path, self.started = Mock(pid=len(started) + 1), Path("x.log"), 0
                started.append(self)

            def stop(self):
                self.stopping = True

        started = []
        self.app._load(RunConfig(mode="skip30"))
        buttons = {"skip30": self.app.start_button, "dragon": self.app.dragon_button,
                   "dungeon": self.app.dungeon_button}
        with patch("desktop_app.RunSession", FakeSession):
            for mode, other in (("dragon", "skip30"), ("skip30", "dungeon"), ("dungeon", "dragon")):
                buttons[mode].invoke()
                self.assertEqual(started[-1].config.mode, mode)
                self.assertEqual(self.app.variables["mode"].get(), "skip30")
                self.assertEqual(buttons[mode].cget("text"), "Dừng")
                self.assertEqual(str(buttons[mode].cget("style")), "Stop.TButton")
                self.assertTrue(buttons[other].instate(["disabled"]))
                buttons[mode].invoke()
                self.assertTrue(started[-1].stopping)
                self.assertTrue(buttons[mode].instate(["disabled"]))
                started[-1].running = False
                self.app._tick()
                self.assertFalse(buttons[mode].instate(["disabled"]))
                self.assertTrue(buttons[mode].cget("text").startswith("Bắt đầu"))
                self.assertFalse(buttons[other].instate(["disabled"]))
        self.assertEqual(len(started), 3)
        # The second "round 1" follows an LDPlayer recovery inside the same session.
        for line in (" 12.89s  Dragon round 1 finished", " 20.00s  Dragon round 2 finished",
                     " 25.10s  Salvaged item 1/10", " 26.00s  Salvage finished: 1/10 item(s) (x)",
                     "300.00s  Dragon round 1 finished"):
            self.app.events.put(("log", started[0], line))
        self.app.events.put(("log", started[2], "  9.00s  Dungeon round 1 finished"))
        self.app._tick()
        tree = self.app.session_tree
        self.assertEqual([tree.set("1", name) for name in ("rounds", "salvaged")], [3, 1])
        self.assertEqual([tree.set("2", name) for name in ("rounds", "salvaged")], ["–", "–"])
        self.assertEqual([tree.set("3", name) for name in ("rounds", "salvaged")], [1, "–"])

    def test_empty_discovery_updates_status_and_keeps_selection(self):
        self.app._load(RunConfig(target_kind="instance", target="Pie64_1"))
        self.app.events.put(("devices", "bluestacks", []))
        self.app._tick()
        self.assertEqual(self.app.variables["target"].get(), "Pie64_1")
        self.assertIn("Chưa thấy giả lập", self.app.status.get())
        self.assertFalse(self.app.scanning)

    def test_launch_button_only_available_for_ldplayer(self):
        self.app._tick()
        self.assertTrue(self.app.launch_button.instate(["disabled"]))
        self.app._load(RunConfig(emulator="ldplayer", target_kind="index", target="2"))
        self.app._tick()
        self.assertFalse(self.app.launch_button.instate(["disabled"]))

    def test_launch_game_runs_in_background_without_starting_auto(self):
        self.app._load(RunConfig(emulator="ldplayer", target_kind="index", target="2"))
        self.app._tick()
        with patch("desktop_app.Thread") as thread, patch("desktop_app.open_ldplayer_game", return_value=2) as launch, \
                patch("desktop_app.RunSession") as auto:
            thread.return_value.start.side_effect = lambda: thread.call_args.kwargs["target"]()
            self.app.launch_button.invoke()
            self.assertTrue(self.app.launching)
            self.app._tick()
        self.assertEqual(launch.call_args.args[0].target, "2")
        self.assertFalse(self.app.launching)
        auto.assert_not_called()

    def test_launch_failure_restores_button_and_reports_error(self):
        self.app._load(RunConfig(emulator="ldplayer"))
        self.app.launching = True
        self.app.events.put(("launch_error", self.app._config(), "Chưa cài game"))
        with patch("desktop_app.messagebox.showerror") as error:
            self.app._tick()
        self.assertFalse(self.app.launching)
        self.assertFalse(self.app.launch_button.instate(["disabled"]))
        error.assert_called_once()

    def test_activity_logs_are_separated_and_follow_device_switch(self):
        from pathlib import Path
        from types import SimpleNamespace

        self.app._load(RunConfig(emulator="ldplayer"))
        self.assertTrue(self.app.log_filter.get())
        first_dev = Device("LDPlayer 0", "index", "0", "Đang mở")
        second_dev = Device("LDPlayer 1", "index", "1", "Đang mở")
        for row, device in (("d0", first_dev), ("d1", second_dev)):
            self.app.devices[row] = device
            self.app.device_tree.insert("", "end", iid=row, text=device.name)
        s0 = SimpleNamespace(
            config=RunConfig(emulator="ldplayer", target_kind="index", target="0"),
            key="ldplayer|index|0",
            process=SimpleNamespace(pid=101),
            running=True,
            stopping=False,
            started=0.0,
            log_path=Path("s0.log"),
        )
        s1 = SimpleNamespace(
            config=RunConfig(emulator="ldplayer", target_kind="index", target="1"),
            key="ldplayer|index|1",
            process=SimpleNamespace(pid=202),
            running=True,
            stopping=False,
            started=0.0,
            log_path=Path("s1.log"),
        )
        for s in (s0, s1):
            self.app.sessions[s.process.pid] = s
            row = str(s.process.pid)
            self.app.rows[row] = s
            self.app.session_tree.insert("", "end", iid=row, values=(s.config.target, "Đánh Wave", "Đang chạy", "00:00:00"))
        self.app._log("unique-line-zero", s0)
        self.app._log("unique-line-one", s1)
        self.app.device_tree.selection_set("d0")
        self.app._select_device()
        text_0 = self.app.log_text.get("1.0", "end")
        self.assertIn("unique-line-zero", text_0)
        self.assertNotIn("unique-line-one", text_0)
        self.assertIn("0", self.app.log_heading.get())

        self.app.device_tree.selection_set("d1")
        self.app._select_device()
        text_1 = self.app.log_text.get("1.0", "end")
        self.assertIn("unique-line-one", text_1)
        self.assertNotIn("unique-line-zero", text_1)
        self.assertIn("1", self.app.log_heading.get())

        # Busy logs from session 0 must not evict session 1's buffer.
        for i in range(2600):
            self.app._log(f"spam-{i}", s0)
        self.assertIn("unique-line-one", self.app.log_text.get("1.0", "end"))

        self.app._log("recent-line-one", s1)
        self.app.log_filter.set(False)
        self.app._render_log()
        combined = self.app.log_text.get("1.0", "end")
        self.assertIn("recent-line-one", combined)
        self.assertIn("spam-2599", combined)

    def test_selecting_idle_device_clears_previous_session_logs(self):
        from pathlib import Path
        from types import SimpleNamespace

        self.app._load(RunConfig(emulator="ldplayer"))
        first_dev = Device("LDPlayer 0", "index", "0", "Đang mở")
        idle_dev = Device("LDPlayer 1", "index", "1", "Đang mở")
        for row, device in (("d0", first_dev), ("d1", idle_dev)):
            self.app.devices[row] = device
            self.app.device_tree.insert("", "end", iid=row, text=device.name)
        s0 = SimpleNamespace(
            config=RunConfig(emulator="ldplayer", target_kind="index", target="0"),
            key="ldplayer|index|0",
            process=SimpleNamespace(pid=101),
            running=True,
            stopping=False,
            started=0.0,
            log_path=Path("s0.log"),
        )
        self.app.sessions[101] = s0
        self.app.rows["101"] = s0
        self.app.session_tree.insert("", "end", iid="101", values=("0", "Đánh Wave", "Đang chạy", "00:00:00"))
        self.app._log("only-in-zero", s0)
        self.app.device_tree.selection_set("d0")
        self.app._select_device()
        self.assertIn("only-in-zero", self.app.log_text.get("1.0", "end"))

        self.app.device_tree.selection_set("d1")
        self.app._select_device()
        self.assertEqual(self.app.session_tree.selection(), ())
        self.assertNotIn("only-in-zero", self.app.log_text.get("1.0", "end"))


if __name__ == "__main__":
    unittest.main()
