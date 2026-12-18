"""Restart one LDPlayer instance and reopen Grow Castle after a stalled session."""

from pathlib import Path
import subprocess
from time import monotonic, sleep

from emulator import adb_run, foreground_window, is_ad_activity, run


GAME_PACKAGE = "com.raongames.growcastle"
AD_TIMEOUT = 100.0


class LDPlayerRestartRequired(RuntimeError):
    """The live session must discard its state and restart the selected instance."""


def is_ldplayer_failure(target, error):
    """Only emulator/ADB failures qualify; configuration and purchase errors do not."""
    if target is None or target.emulator != "ldplayer":
        return False
    if isinstance(error, LDPlayerRestartRequired):
        return True
    if isinstance(error, (subprocess.TimeoutExpired, subprocess.CalledProcessError)):
        command = error.cmd
        return (isinstance(command, (list, tuple)) and bool(command)
                and str(command[0]).casefold() == str(target.adb).casefold())
    return (isinstance(error, RuntimeError)
            and str(error) == f"ADB device {target.serial} is unavailable.")


def check_ad_timeout(player, elapsed):
    if player.ad is not None and elapsed - player.ad_since >= AD_TIMEOUT:
        raise LDPlayerRestartRequired(f"Ad did not return to the game within {AD_TIMEOUT:.0f}s")


def _instance_pids(target):
    output = run(target.ldconsole, "list2", timeout=5).decode(errors="replace")
    for line in output.splitlines():
        columns = line.split(",")
        if columns[0].strip() == str(target.index):
            # Unexpected fields (including an unescaped comma in a name) must
            # never be interpreted as process IDs for force termination.
            if len(columns) not in (7, 10) or columns[4].strip() not in {"0", "1"}:
                raise RuntimeError(f"Unrecognized LDPlayer list2 row for instance {target.index}")
            return tuple(int(value) for value in columns[5:7] if int(value) > 0)
    # Never assume that an incomplete console response means the instance stopped.
    raise RuntimeError(f"LDPlayer instance {target.index} was not found in list2")


def restart_ldplayer(target, report, *, deadline=None):
    """Return True once Android and the game respond; False when the run expires.

    All commands address the selected index. A frozen instance can require killing
    its own two PIDs from list2; other emulator instances and the ADB server stay up.
    """
    if target.ldconsole is None or not Path(target.ldconsole).is_file():
        raise FileNotFoundError(f"LDPlayer console not found: {target.ldconsole}")

    def active():
        return deadline is None or monotonic() < deadline

    def pause():
        remaining = 1.0 if deadline is None else min(1.0, max(0, deadline - monotonic()))
        sleep(remaining)

    def command(name):
        return run(target.ldconsole, name, "--index", target.index, timeout=15)

    if not active():
        return False
    report(f"LDPlayer recovery: stopping instance {target.index}")
    try:
        command("quit")
    except subprocess.SubprocessError as exc:
        report(f"LDPlayer recovery: quit did not complete: {exc}")

    stop_deadline = monotonic() + 15
    forced = False
    while active():
        pids = _instance_pids(target)
        if not pids:
            break
        if monotonic() >= stop_deadline:
            if forced:
                raise RuntimeError(f"LDPlayer instance {target.index} did not stop after force termination")
            report(f"LDPlayer recovery: force stopping instance {target.index} PIDs {pids}")
            for pid in set(pids):
                try:
                    run("taskkill", "/PID", pid, "/F", timeout=8)
                except subprocess.CalledProcessError:
                    # The other selected PID may already have closed its child.
                    pass
            forced = True
            stop_deadline = monotonic() + 15
        pause()
    if not active():
        return False

    report(f"LDPlayer recovery: launching instance {target.index}; waiting for Android")
    command("launch")
    boot_deadline = monotonic() + 180
    while active():
        try:
            booted = adb_run(target.adb, target.serial, "shell", "getprop",
                             "sys.boot_completed", timeout=5).strip() == b"1"
        except (OSError, subprocess.SubprocessError):
            booted = False
        if booted:
            break
        if monotonic() >= boot_deadline:
            raise RuntimeError("LDPlayer Android did not finish booting within 180s")
        pause()
    if not active():
        return False

    report("LDPlayer recovery: opening Grow Castle")
    game_deadline = monotonic() + 120
    next_launch = float("-inf")
    while active():
        if monotonic() >= next_launch:
            run(target.ldconsole, "runapp", "--index", target.index,
                "--packagename", GAME_PACKAGE, timeout=15)
            next_launch = monotonic() + 15
        try:
            package, activity = foreground_window(target.adb, target.serial)
            if package == GAME_PACKAGE and activity and not is_ad_activity(activity):
                report("LDPlayer recovery: Grow Castle is responding; resuming autoplay")
                return True
        except (OSError, subprocess.SubprocessError):
            pass
        if monotonic() >= game_deadline:
            raise RuntimeError("Grow Castle did not open within 120s")
        pause()
    return False
