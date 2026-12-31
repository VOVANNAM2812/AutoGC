"""Configuration, discovery and process ownership for the desktop controller."""

from dataclasses import asdict, dataclass
from datetime import datetime
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
from threading import Thread
from time import monotonic


ROOT = Path(__file__).resolve().parent
SETTINGS = ROOT / "desktop_settings.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BOSS_SKILL_SLOTS = tuple(f"archer-{index}" for index in range(1, 3)) + tuple(
    f"hero-{index}" for index in range(1, 10))
CONFIGURABLE_SKILL_SLOTS = ("smith", *BOSS_SKILL_SLOTS)
PLAY_MODES = ("wave", "replay", "skip10", "skip20", "skip30", "dragon", "dungeon")
DRAGON_NAMES = ("green", "black", "red", "sin", "legendary", "bone", "ancient")
DUNGEON_NAMES = ("beginner", "intermediate", "expert")


def skill_slots(value):
    """Read the comma/space separated selection stored in each desktop profile."""
    return tuple(dict.fromkeys(value.replace(",", " ").split()))


@dataclass
class RunConfig:
    emulator: str = "bluestacks"
    target_kind: str = "auto"
    target: str = ""
    mode: str = "wave"
    auto_replay_on_loss: bool = False
    preview: bool = True
    seconds: str = "0"
    ads: bool = True
    captcha: bool = True
    humanize: bool = True
    boss_skill: str = ""
    boss_skills: str = ""
    disabled_skills: str = ""
    boss_altar_skill: bool = False
    dragon: str = "legendary"
    dungeon: str = "beginner"
    dragon_boss_skills: str = ""
    dragon_disabled_skills: str = ""
    dragon_altar_skill: bool = False
    salvage_every: str = "10"
    salvage_count: str = "10"
    salvage_purple: bool = False
    upgrade: str = "none"
    hero_slot: str = "3"
    gems: str = "50"
    levels: str = ""
    adb: str = ""
    conf: str = ""
    ldconsole: str = ""

    @property
    def key(self):
        # A port may change after reboot; discovered BlueStacks use their stable key.
        return f"{self.emulator}|{self.target_kind}|{self.target.strip().casefold()}"

    def arguments(self):
        if self.emulator not in ("bluestacks", "ldplayer"):
            raise ValueError("Loại giả lập không hợp lệ.")
        if self.target_kind not in ("auto", "instance", "index", "serial"):
            raise ValueError("Cách chọn giả lập không hợp lệ.")
        if self.mode not in PLAY_MODES:
            raise ValueError("Chế độ chạy không hợp lệ.")
        seconds = self._number(self.seconds, "Thời gian chạy", minimum=0)
        args = ["--emulator", self.emulator, "--mode", self.mode, "--seconds", str(seconds)]
        args.append("--auto-replay-on-loss" if self.auto_replay_on_loss else "--no-auto-replay-on-loss")
        if self.target_kind != "auto":
            value = self.target.strip()
            if not value:
                raise ValueError("Hãy nhập tên, chỉ số hoặc serial của giả lập.")
            if self.target_kind == "index":
                value = str(self._number(value, "Chỉ số giả lập", minimum=0))
            if self.emulator == "ldplayer" and self.target_kind == "instance":
                raise ValueError("LDPlayer cần chọn theo chỉ số hoặc serial ADB.")
            args.extend([f"--{self.target_kind}", value])
        if not self.preview:
            args.append("--tap")
        for name, enabled in (("ads", self.ads), ("auto-captcha", self.captcha), ("humanize", self.humanize)):
            args.append(f"--{'' if enabled else 'no-'}{name}")
        dragon = self.mode in ("dragon", "dungeon")
        if self.mode == "dungeon":
            if self.dungeon not in DUNGEON_NAMES:
                raise ValueError("Loại dungeon không hợp lệ.")
            args.extend(["--dungeon", self.dungeon])
        elif dragon:
            if self.dragon not in DRAGON_NAMES:
                raise ValueError("Loại rồng không hợp lệ.")
            args.extend(["--dragon", self.dragon,
                         "--salvage-every", str(self._number(self.salvage_every, "Số lượt giữa mỗi lần rã", minimum=0)),
                         "--salvage-count", str(self._number(self.salvage_count, "Số đồ rã mỗi lần", minimum=1))])
            if self.salvage_purple:
                args.append("--salvage-purple")
        if self.boss_skill not in ("", *BOSS_SKILL_SLOTS):
            raise ValueError("Skill dành cho Boss phải là archer-1, archer-2 hoặc hero-1 đến hero-9.")
        if self.boss_skill and not dragon:
            args.extend(["--boss-skill", self.boss_skill])
        # Dragon and dungeon runs share their own skill page; the wave/Boss choices stay untouched.
        for name, value, label in (("boss_skills", self.dragon_boss_skills if dragon
                                    else self.boss_skills, "Skill chỉ dùng khi Boss"),
                                   ("disabled_skills", self.dragon_disabled_skills if dragon
                                    else self.disabled_skills, "Skill không dùng")):
            selected = skill_slots(value)
            if any(slot not in CONFIGURABLE_SKILL_SLOTS for slot in selected):
                raise ValueError(f"{label} phải là smith, archer-1/2 hoặc hero-1 đến hero-9.")
            if selected:
                args.extend([f"--{name.replace('_', '-')}", *selected])
        altar = self.dragon_altar_skill if dragon else self.boss_altar_skill
        args.append("--boss-altar-skill" if altar else "--no-boss-altar-skill")
        if self.upgrade not in ("none", "hero", "tower"):
            raise ValueError("Kiểu nâng cấp không hợp lệ.")
        if self.upgrade != "none":
            gems = self._number(self.gems, "Ngưỡng kim cương", minimum=1)
            args.extend([f"--upgrade-{self.upgrade}", str(gems)])
            if self.upgrade == "hero":
                slot = self._number(self.hero_slot, "Ô Hero", minimum=1, maximum=12)
                args.extend(["--hero-slot", str(slot)])
            if self.levels.strip():
                args.extend(["--upgrade-levels", str(self._number(self.levels, "Số cấp nâng", minimum=1))])
        for name in ("adb", "conf", "ldconsole"):
            value = getattr(self, name).strip()
            if value:
                if not Path(value).is_file():
                    raise ValueError(f"Không tìm thấy tệp {name}: {value}")
                args.extend([f"--{name}", value])
        return args

    @staticmethod
    def _number(value, label, *, minimum, maximum=None):
        try:
            number = int(str(value).strip())
        except ValueError:
            raise ValueError(f"{label} phải là số nguyên.") from None
        if number < minimum or (maximum is not None and number > maximum):
            constraint = f"từ {minimum} đến {maximum}" if maximum is not None else f">= {minimum}"
            raise ValueError(f"{label} phải {constraint}.")
        return number

    @classmethod
    def from_dict(cls, data):
        defaults = asdict(cls())
        # Ignore unknown fields and reject malformed values from older/manual settings.
        values = {name: value for name, value in data.items()
                  if name in defaults and type(value) is type(defaults[name])}
        for name, choices in (("emulator", ("bluestacks", "ldplayer")),
                              ("target_kind", ("auto", "instance", "index", "serial")),
                              ("mode", PLAY_MODES),
                              ("dragon", DRAGON_NAMES),
                              ("dungeon", DUNGEON_NAMES),
                              ("upgrade", ("none", "hero", "tower")),
                              ("boss_skill", ("", *BOSS_SKILL_SLOTS))):
            if values.get(name, defaults[name]) not in choices:
                values.pop(name, None)
        for name in ("boss_skills", "disabled_skills", "dragon_boss_skills", "dragon_disabled_skills"):
            values[name] = ",".join(slot for slot in skill_slots(values.get(name, ""))
                                    if slot in CONFIGURABLE_SKILL_SLOTS)
        return cls(**values)


def load_profiles(path=SETTINGS):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
            raise ValueError("Cấu trúc cấu hình không hợp lệ")
        profiles = {key: RunConfig.from_dict(value) for key, value in data["profiles"].items()
                    if isinstance(value, dict)}
        last = data.get("last", "")
        return profiles, last if isinstance(last, str) else "", ""
    except FileNotFoundError:
        return {}, "", ""
    except (OSError, ValueError, TypeError) as exc:
        return {}, "", f"Không đọc được cấu hình đã lưu: {exc}"


def save_profiles(profiles, last, path=SETTINGS):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"version": 1, "last": last,
                                     "profiles": {key: asdict(value) for key, value in profiles.items()}},
                                    ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


@dataclass(frozen=True)
class Device:
    name: str
    kind: str
    target: str
    state: str


def discover_devices(config):
    """Read emulator configuration/windows only; never connect or send input."""
    import emulator

    if config.emulator == "ldplayer":
        console = Path(config.ldconsole) if config.ldconsole.strip() else emulator._DEFAULT_LDCONSOLE
        if not console.is_file():
            raise FileNotFoundError("Chưa tìm thấy ldconsole.exe. Hãy chọn tệp trong mục Kết nối nâng cao.")
        output = emulator.run(console, "list2").decode(errors="replace")
        devices = []
        for line in output.splitlines():
            columns = line.split(",")
            if len(columns) >= 5 and columns[0].isdigit():
                devices.append(Device(columns[1], "index", columns[0],
                                      "Đang mở" if columns[4] == "1" else "Đã tắt"))
        return devices

    adb = Path(config.adb) if config.adb.strip() else None
    conf = emulator.find_bluestacks_conf(Path(config.conf) if config.conf.strip() else None, adb)
    windows = emulator.list_bluestacks_windows()
    instances = emulator.parse_bluestacks_conf(conf, [w.instance_key for w in windows if w.instance_key]) if conf else []
    if instances:
        windows = emulator.list_bluestacks_windows(instances)
    devices = []
    known = set()
    for instance in instances:
        window = next((w for w in windows if w.instance_key == instance.key
                       or w.title.casefold() == instance.display_name.casefold()), None)
        if window:
            known.add(window.pid)
        state = "Đang mở" if window else "Đã tắt"
        if not instance.adb_enabled:
            state += " · ADB tắt"
        devices.append(Device(instance.display_name, "instance", instance.key, state))
    for window in windows:
        if window.pid not in known:
            devices.append(Device(window.title, "instance", window.instance_key or window.title, "Đang mở"))
    return devices


def python_executable():
    executable = Path(sys.executable)
    # pythonw has no standard streams for the GUI, but workers need pipes.
    console = executable.with_name("python.exe")
    return str(console if executable.name.lower() == "pythonw.exe" and console.is_file() else executable)


def _tower_event(line):
    """Identify timestamped tower progress and taps in the worker output."""
    message = line.partition("s  ")[2]
    if message.startswith("Tower "):
        return True
    action = message.removeprefix("TAP ").removeprefix("PREVIEW ")
    return action.startswith(("upgrade Tower ", "show castle layers ", "open Castle tower ",
                              "close Tower panel ", "close Castles menu ", "restore hero slots "))


class RunSession:
    """Own exactly one worker. Threads publish events; only Tk reads/mutates UI."""

    def __init__(self, config, events: Queue, *, command=None, log_dir=None):
        self.config = config
        self.key = config.key
        self.events = events
        self.started = monotonic()
        self.stopping = False
        self.returncode = None
        self._log_failed = False
        arguments = config.arguments()
        log_dir = Path(log_dir) if log_dir is not None else ROOT / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.log_path = log_dir / f"desktop-{stamp}.log"
        self._log = self.log_path.open("w", encoding="utf-8", buffering=1)
        env = os.environ.copy()
        env.update(PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        argv = command or [python_executable(), "-u", str(ROOT / "desktop_worker.py"), *arguments]
        try:
            self.process = subprocess.Popen(argv, cwd=ROOT, env=env, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            text=True, encoding="utf-8", errors="replace",
                                            creationflags=NO_WINDOW)
        except BaseException:
            self._log.close()
            raise
        self._reader = Thread(target=self._read, daemon=True)
        self._reader.start()

    @property
    def running(self):
        # Keep the session occupied until the reader has published its last output.
        return self.returncode is None

    def _read(self):
        try:
            for line in self.process.stdout:
                line = line.rstrip("\r\n")
                try:
                    live_only = self.config.upgrade == "tower" and _tower_event(line)
                    if not self._log_failed and not live_only:
                        self._log.write(line + "\n")
                except OSError as exc:
                    self._log_failed = True
                    self.events.put(("log", self, f"Không ghi được nhật ký: {exc}"))
                self.events.put(("log", self, line))
        finally:
            self.process.stdout.close()
            self.process.wait()
            try:
                self._log.close()
            except OSError:
                pass
            if self.process.stdin:
                self.process.stdin.close()
            self.returncode = self.process.returncode
            self.events.put(("exit", self, self.returncode))

    def stop(self, grace=8):
        if not self.running or self.stopping:
            return
        self.stopping = True
        Thread(target=self._stop, args=(grace,), daemon=True).start()

    def _stop(self, grace):
        try:
            self.process.stdin.write("STOP\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            pass
        try:
            self.process.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            self.events.put(("log", self, "Tác vụ chưa phản hồi; đang kết thúc tiến trình của phiên này."))
            if os.name == "nt":
                # Restrict force-stop to this worker's PID and its own children.
                try:
                    subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                                   capture_output=True, creationflags=NO_WINDOW, timeout=5)
                except (OSError, subprocess.TimeoutExpired) as exc:
                    self.events.put(("log", self, f"Không kết thúc được cây tiến trình: {exc}"))
                    if self.process.poll() is None:
                        self.process.kill()
            else:
                self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
