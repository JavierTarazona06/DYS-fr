"""Opens the real window, corrects, undoes one edit and closes. Prints one JSON line.

Run by test_window.py with a Python that has pywebview: the shared .venv does not.
"""
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
import webview  # noqa: E402

from dysfr.app import window  # noqa: E402
from dysfr.platform.job import tie_children  # noqa: E402

seen = {}


def until(expression, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        value = webview.windows[0].evaluate_js(expression)
        if value:
            return value
        time.sleep(0.05)
    raise TimeoutError(expression)


def tour():
    try:
        while not webview.windows:
            time.sleep(0.02)
        webview.windows[0].events.loaded.wait(20)
        until("document.documentElement.dataset.ready")
        seen["ready_s"] = round(time.perf_counter() - began, 2)
        webview.windows[0].evaluate_js("""
            document.getElementById('editor').value = '👋 Je sui contant. Il fait bau.';
            document.getElementById('correct').click()""")
        shown = "document.getElementById('result').textContent"
        until(f"{shown}.includes('beau') && {shown}")
        webview.windows[0].evaluate_js("document.querySelector('#changes button').click()")
        seen["after_undo"] = webview.windows[0].evaluate_js(shown)
    except Exception as error:
        seen["error"] = repr(error)
    finally:
        webview.windows[0].destroy()


began = time.perf_counter()
tie_children()
threading.Thread(target=tour, daemon=True).start()
window.main()
print(json.dumps(seen), flush=True)
