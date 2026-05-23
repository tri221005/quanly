import os
import sys
import webbrowser
import threading
import time


def get_resource_dir():
    """Return the directory where templates/static live.

    Onefile mode: PyInstaller extracts to a temp folder (sys._MEIPASS).
    Onedir mode:  Data is in _internal/ next to the .exe.
    Dev mode:     Same directory as this script.
    """
    if getattr(sys, 'frozen', False):
        # Onefile: _MEIPASS is the temp extraction folder
        if hasattr(sys, '_MEIPASS'):
            return sys._MEIPASS
        # Onedir: check _internal/
        exe_dir = os.path.dirname(sys.executable)
        internal = os.path.join(exe_dir, "_internal")
        if os.path.isdir(os.path.join(internal, "templates")):
            return internal
        return exe_dir
    return os.path.dirname(os.path.abspath(__file__))


def get_data_dir():
    """Return the directory where quanly.db should be stored.

    Always next to the .exe (or script) so data persists across runs.
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


RESOURCE_DIR = get_resource_dir()
DATA_DIR = get_data_dir()

# Make sure our modules (main.py, database.py) are importable
if RESOURCE_DIR not in sys.path:
    sys.path.insert(0, RESOURCE_DIR)

# Set environment variables so main.py and database.py resolve paths correctly
os.environ["APP_RESOURCE_DIR"] = RESOURCE_DIR  # templates, static
os.environ["APP_DATA_DIR"] = DATA_DIR          # database file

import main  # noqa: E402
import database  # noqa: E402

import uvicorn  # noqa: E402


def open_browser():
    time.sleep(2)
    webbrowser.open("http://127.0.0.1:8000")


if __name__ == "__main__":
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("main:app", host="127.0.0.1", port=8000, log_level="info")
