"""Where things are on disk, and child processes that cannot outlive their task."""

import os
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]


MODEL_DIR = HOME / "models"


LLAMA = Path(os.getenv("LLAMA_SERVER", HOME / "tools" / "llama" / "llama-server.exe"))
PROJECTS = Path(os.getenv("SUB_PROJECTS", HOME / "projects"))


OUTPUT = HOME / "output"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def claim(folder):
    """Hold a folder for this process. None when another running copy already has it."""
    folder.mkdir(parents=True, exist_ok=True)
    handle = (folder / ".lock").open("a")
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


@contextmanager
def child(args, cancel, **kw):
    if cancel.is_set():
        raise InterruptedError
    process = subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
        **kw,
    )
    done = threading.Event()

    def stop():
        while not done.wait(0.2):
            if cancel.is_set():
                process.kill()
                return

    guard = threading.Thread(target=stop, daemon=True)
    guard.start()
    try:
        yield process
    finally:
        done.set()
        guard.join()
        if process.poll() is None:
            process.kill()
        process.wait()
        if process.stdout:
            process.stdout.close()
