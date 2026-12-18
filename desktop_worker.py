"""Run the existing CLI with a private STOP channel for the desktop app."""

import _thread
import signal
import sys
from threading import Thread


def watch_parent():
    # EOF also stops the worker if the controller exits unexpectedly.
    for line in sys.stdin:
        if line.strip() == "STOP":
            break
    _thread.interrupt_main()


def main():
    try:
        signal.signal(signal.SIGINT, signal.default_int_handler)
        # Initialize NumPy/native DLLs before a thread blocks on Windows stdin;
        # their CRT initialization can otherwise wait on that pipe's I/O lock.
        import autoplay
        Thread(target=watch_parent, daemon=True).start()
        print("Đã nạp phần tự động; đang khởi tạo phiên…", flush=True)
        autoplay.main()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
