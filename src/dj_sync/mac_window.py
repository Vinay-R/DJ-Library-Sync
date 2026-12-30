"""Run AppKit on the main thread and keep CLI workers independent of WebKit."""

import ctypes
import threading
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .setup_gui import Server


def run_window(server: "Server", library: Path) -> None:
    native = ctypes.CDLL(str(library))
    close_guard = ctypes.CFUNCTYPE(ctypes.c_int)
    native.DJRunWindow.argtypes = [ctypes.c_char_p, close_guard]
    native.DJRunWindow.restype = None
    native.DJStopWindow.argtypes = []
    native.DJStopWindow.restype = None

    def can_close() -> int:
        # Reserve the lock until exit so no new sync can race a window close.
        return int(server.busy.acquire(blocking=False))

    def serve() -> None:
        try:
            server.serve_forever(poll_interval=0.1)
        finally:
            native.DJStopWindow()

    worker = threading.Thread(target=serve, name="setup-server")
    worker.start()
    try:
        # Keep the per-launch secret in process, out of argv and browser history.
        url = f"{server.url}/#{server.secret}".encode()
        native.DJRunWindow(url, close_guard(can_close))
    finally:
        server.shutdown()
        worker.join()
