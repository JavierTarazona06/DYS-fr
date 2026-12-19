"""Opens the real window, corrects, undoes one edit and closes. Prints one JSON line.

Run by test_window.py with a Python that has pywebview: the shared .venv does not.
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from dysfr.app import window  # noqa: E402
from dysfr.platform.job import tie_children  # noqa: E402

seen = {}
PEEK = "--peek" in sys.argv         # only look at what the window remembers


def until(expression, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        value = webview.windows[0].evaluate_js(expression)
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError(expression)


def until_true(check, seconds=8):
    end = time.time() + seconds
    while not check():
        if time.time() > end:
            raise TimeoutError(check)
        time.sleep(0.05)


def js(expression):
    return webview.windows[0].evaluate_js(expression)


WRITE = """const editor = document.getElementById('editor');
    const write = (text) => { editor.value = text; editor.dispatchEvent(new Event('input', {bubbles: true})); };"""


def write(text):
    js(f"(() => {{ {WRITE} write({json.dumps(text)}); }})()")


def api_settings():
    """What is on the disk already, not what the page believes."""
    path = Path(os.environ["DYSFR_DATA"]) / "settings.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"pet_coat": None}


SHOWN = "document.getElementById('result').innerText"
STATUS = "document.getElementById('status').innerText"


def tour():
    try:
        while not webview.windows:
            time.sleep(0.02)
        webview.windows[0].events.loaded.wait(20)
        until("document.documentElement.dataset.ready")
        seen["ready_s"] = round(time.perf_counter() - began, 2)
        seen["first"] = js("[window.savedSettings.theme, window.savedSettings.pet_coat]")
        # What Minou wears is read where the person sees it: in its own dialog.
        js("document.getElementById('customize').click()")
        seen["look"] = js("""[document.documentElement.dataset.theme, getComputedStyle(document.body).backgroundColor,
            [...document.querySelectorAll('#wardrobe input:checked')].map((e) => e.value).join(' ')]""")
        js("document.getElementById('cancel-look').click()")
        if PEEK:
            return
        seen["painted_ms"] = until("performance.getEntriesByName('first-contentful-paint')[0]?.startTime")
        # An emoji before every word: the positions only match if the bridge converts them.
        write("👋 Je sui contant. 👋👋 Il fait bau.")
        js("document.getElementById('correct').click()")
        until(f"{SHOWN}.includes('beau') && {SHOWN}")
        seen["corrected"] = js(SHOWN)
        js("document.querySelector('.mark').click()")
        js("document.querySelector('#card .own').click()")
        seen["after_undo"] = until(f"{SHOWN}.includes('sui ') && {SHOWN}")
        # Writing while it corrects cancels: no answer to the old text may arrive.
        js(f"(() => {{ {WRITE} write('Une pome.'); document.getElementById('correct').click(); write('Une pome rouge.'); }})()")
        time.sleep(0.6)
        seen["after_cancel"] = [js(SHOWN), js(STATUS)]
        js("document.getElementById('correct').click()")
        until(f"{SHOWN} === 'Une pomme rouge.'")
        js("window.pywebview.api.settings_set({theme: 'sombre'})")
        js("document.getElementById('customize').click()")
        for value in ("square", "beret", "ginger"):
            js(f"document.querySelector('#wardrobe input[value={value}]').click()")
        js("document.getElementById('save-look').click()")
        until_true(lambda: api_settings()["pet_coat"] == "ginger")
        seen["size"] = [webview.windows[0].width, webview.windows[0].height]
        # A second start while this one is open must bring it back and end by itself.
        user = ctypes.WinDLL("user32")
        handle = webview.windows[0].native.Handle.ToInt32()
        user.ShowWindow(handle, 6)
        until_true(lambda: user.IsIconic(handle))
        second = subprocess.run([sys.executable, "-m", "dysfr"], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, timeout=20)
        seen["second"] = second.returncode
        until_true(lambda: not user.IsIconic(handle))
        seen["restored"] = True
    except Exception as error:
        seen["error"] = repr(error)
    finally:
        seen["closing_at"] = time.perf_counter()
        webview.windows[0].destroy()


began = time.perf_counter()
webview = window._import_webview()
tie_children()
threading.Thread(target=tour, daemon=True).start()
window.open_window()
seen["closed_s"] = round(time.perf_counter() - seen.pop("closing_at"), 2)
print(json.dumps(seen), flush=True)
os._exit(0)
