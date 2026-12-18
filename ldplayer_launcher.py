"""Open one LDPlayer instance and Grow Castle without starting autoplay."""

from pathlib import Path
import re
import subprocess
from threading import Event
from time import monotonic

from emulator import adb_run, foreground_window, is_ad_activity, resolve_target, run


GAME_PACKAGE = "com.raongames.growcastle"


def ldplayer_index(config):
    if config.emulator != "ldplayer":
        raise ValueError("Hãy chọn LDPlayer 9 trước khi mở game.")
    if config.target_kind == "auto":
        return 0
    if config.target_kind == "index":
        return config._number(config.target, "Chỉ số giả lập", minimum=0)
    if config.target_kind == "serial":
        match = re.fullmatch(r"emulator-(\d+)", config.target.strip())
        if match:
            port = int(match.group(1))
            if port >= 5554 and (port - 5554) % 2 == 0:
                return (port - 5554) // 2
    raise ValueError("Để mở LDPlayer, hãy chọn Chỉ số instance hoặc serial dạng emulator-5554. "
                     "Tự chọn cửa sổ sẽ mở instance 0.")


def open_ldplayer_game(config, report, *, cancel=None, boot_timeout=180, game_timeout=120):
    """Return the selected index on success, or None if closing cancelled the work."""
    cancel = cancel if cancel is not None else Event()
    index = ldplayer_index(config)
    target = resolve_target(emulator="ldplayer", index=index,
                            adb=Path(config.adb.strip()) if config.adb.strip() else None,
                            ldconsole=Path(config.ldconsole.strip()) if config.ldconsole.strip() else None)
    for path, label in ((target.ldconsole, "ldconsole.exe"), (target.adb, "ADB")):
        if path is None or not Path(path).is_file():
            raise FileNotFoundError(f"Không tìm thấy {label}: {path}. Hãy chọn tệp trong Kết nối nâng cao.")
    if cancel.is_set():
        return None
    listing = run(target.ldconsole, "list2", timeout=8).decode(errors="replace")
    row = next((line.split(",") for line in listing.splitlines()
                if line.split(",", 1)[0].strip() == str(index)), None)
    if row is None or len(row) < 5:
        raise ValueError(f"Không tìm thấy LDPlayer instance {index}. Hãy quét và chọn lại giả lập.")
    if cancel.is_set():
        return None
    if row[4].strip() != "1":
        report(f"Đang mở LDPlayer instance {index}…")
        run(target.ldconsole, "launch", "--index", index, timeout=15)
    else:
        report(f"LDPlayer instance {index} đang mở.")
    report("Đang chờ Android và ADB sẵn sàng…")
    deadline = monotonic() + boot_timeout
    while not cancel.is_set():
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise RuntimeError("LDPlayer chưa sẵn sàng sau 180 giây. Kiểm tra ADB local connection rồi thử lại.")
        try:
            ready = adb_run(target.adb, target.serial, "shell", "getprop", "sys.boot_completed",
                            timeout=min(5, remaining)).strip() == b"1"
        except (OSError, subprocess.SubprocessError):
            ready = False
        if ready:
            break
        cancel.wait(min(1, max(0, deadline - monotonic())))
    if cancel.is_set():
        return None
    installed = adb_run(target.adb, target.serial, "shell", "pm", "path", GAME_PACKAGE, timeout=8)
    if not installed.strip().startswith(b"package:"):
        raise RuntimeError(f"Grow Castle chưa được cài trên LDPlayer instance {index}. "
                           "Hãy cài game trên instance này rồi thử lại.")
    if cancel.is_set():
        return None
    report(f"Đang mở Grow Castle trên instance {index}…")
    run(target.ldconsole, "runapp", "--index", index, "--packagename", GAME_PACKAGE, timeout=15)
    deadline = monotonic() + game_timeout
    while not cancel.is_set():
        if monotonic() >= deadline:
            raise RuntimeError("Đã gửi lệnh mở Grow Castle nhưng chưa thấy cửa sổ game sau 120 giây.")
        try:
            package, activity = foreground_window(target.adb, target.serial)
            if package == GAME_PACKAGE and activity and not is_ad_activity(activity):
                if cancel.is_set():
                    return None
                report(f"Đã mở Grow Castle trên LDPlayer instance {index}.")
                return index
        except (OSError, subprocess.SubprocessError):
            pass
        cancel.wait(min(1, max(0, deadline - monotonic())))
    return None
