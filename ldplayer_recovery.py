"""Restart one LDPlayer instance and reopen Grow Castle after a stalled session."""

from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile
from time import monotonic, sleep

from emulator import ScreenshotFailure, _ldplayer_tcp_serial, adb_run, foreground_window, is_ad_activity, run


GAME_PACKAGE = "com.raongames.growcastle"
AD_TIMEOUT = 100.0
INACTIVITY_TIMEOUT = 100.0
_LDCONSOLE_LOCK_WAIT = 20.0


class LDPlayerRestartRequired(RuntimeError):
    """The live session must discard its state and restart the selected instance."""


def is_ldplayer_failure(target, error):
    """Only emulator/ADB failures qualify; configuration and purchase errors do not."""
    if target is None or target.emulator != "ldplayer":
        return False
    if isinstance(error, (LDPlayerRestartRequired, ScreenshotFailure)):
        return True
    if isinstance(error, (subprocess.TimeoutExpired, subprocess.CalledProcessError)):
        command = error.cmd
        return (isinstance(command, (list, tuple)) and bool(command)
                and str(command[0]).casefold() == str(target.adb).casefold())
    if isinstance(error, RuntimeError):
        message = str(error)
        candidates = [target.serial]
        tcp_alias = _ldplayer_tcp_serial(target.serial)
        if tcp_alias is not None:
            candidates.append(tcp_alias)
        for serial in candidates:
            if (message == f"ADB device {serial} is unavailable."
                    or message.startswith(f"ADB device {serial} is unavailable. ")
                    or (message.startswith(f"ADB device {serial} (")
                        and " is unavailable." in message)):
                return True
    return False


def check_ad_timeout(player, elapsed):
    if player.ad is not None and elapsed - player.ad_since >= AD_TIMEOUT:
        raise LDPlayerRestartRequired(f"Ad did not return to the game within {AD_TIMEOUT:.0f}s")


def check_inactivity_timeout(player, elapsed, last_activity, *, pause_inactivity=False):
    check_ad_timeout(player, elapsed)
    if not pause_inactivity and elapsed - last_activity >= INACTIVITY_TIMEOUT:
        raise LDPlayerRestartRequired(f"No action on LDPlayer for {INACTIVITY_TIMEOUT:.0f}s")


@contextmanager
def _ldconsole_lock(ldconsole, *, deadline=None, wait_timeout=_LDCONSOLE_LOCK_WAIT):
    digest = sha256(str(ldconsole).casefold().encode()).hexdigest()[:16]
    lock_path = Path(tempfile.gettempdir()) / f"autogc-ldconsole-{digest}.lock"
    limit = monotonic() + wait_timeout
    if deadline is not None:
        limit = min(limit, deadline)
    handle = lock_path.open("a+b")
    acquired = False
    try:
        while True:
            handle.seek(0)
            try:
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                acquired = True
                break
            except ImportError:
                import fcntl

                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except OSError:
                    pass
            except OSError:
                pass
            if monotonic() >= limit:
                raise RuntimeError("LDPlayer console is busy with another instance")
            sleep(min(0.2, max(0.0, limit - monotonic())))
        yield
    finally:
        if acquired:
            try:
                handle.seek(0)
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            except ImportError:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        handle.close()


def _run_ldconsole(target, *arguments, timeout=15, deadline=None):
    with _ldconsole_lock(target.ldconsole, deadline=deadline):
        return run(target.ldconsole, *arguments, timeout=timeout)


def _instance_pids(target, *, deadline=None):
    output = _run_ldconsole(target, "list2", timeout=5, deadline=deadline).decode(errors="replace")
    output = output.lstrip("\ufeff")
    for line in output.splitlines():
        columns = line.split(",")
        if columns[0].strip() == str(target.index):
            # Unexpected fields (including an unescaped comma in a name) must
            # never be interpreted as process IDs for force termination.
            if len(columns) not in (7, 10) or columns[4].strip() not in {"0", "1"}:
                raise RuntimeError(f"Unrecognized LDPlayer list2 row for instance {target.index}")
            pids = []
            for value in columns[5:7]:
                stripped = value.strip()
                try:
                    pid = int(stripped)
                except ValueError as exc:
                    raise RuntimeError(
                        f"Unrecognized LDPlayer list2 PID for instance {target.index}"
                    ) from exc
                if pid > 0:
                    pids.append(pid)
            return tuple(pids)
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
        return _run_ldconsole(target, name, "--index", target.index, timeout=15, deadline=deadline)

    if not active():
        return False
    report(f"LDPlayer recovery: stopping instance {target.index}")
    try:
        command("quit")
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        report(f"LDPlayer recovery: quit did not complete: {exc}")

    stop_deadline = monotonic() + 15
    forced = False
    last_list_error = None
    while active():
        try:
            pids = _instance_pids(target, deadline=deadline)
            last_list_error = None
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            if str(exc) != last_list_error:
                report(f"LDPlayer recovery: waiting for instance {target.index} status: {exc}")
                last_list_error = str(exc)
            if monotonic() >= stop_deadline:
                raise
            pause()
            continue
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
            try:
                _run_ldconsole(target, "runapp", "--index", target.index,
                               "--packagename", GAME_PACKAGE, timeout=15, deadline=deadline)
                next_launch = monotonic() + 15
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                report(f"LDPlayer recovery: runapp failed, retrying: {exc}")
                next_launch = monotonic() + 5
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
