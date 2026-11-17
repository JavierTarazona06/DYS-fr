"""Pictures of the real window, with the real engine, for guide.html. Needs a Python with pywebview:

    python docs/guide/shots.py && node docs/guide/build.mjs

It opens DYS-fr with its own data folder, so nobody's settings appear or change.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
os.environ["DYSFR_DATA"] = tempfile.mkdtemp(prefix="dysfr-guide-")
from dysfr.app import window  # noqa: E402
from dysfr.platform.job import tie_children  # noqa: E402

TEXT = ("Bonjour Madame,\n\nJe sui malade depui hier soir. Je ne pourai pas venir a l’école demin. "
        "Ma seur Naëlle vous donera le certificat du medecin.\n\nMersi beaucoup.")
CDP = r"""
const [port, clip] = [process.argv[1], JSON.parse(process.argv[2])];
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page");
const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((ok) => { socket.onopen = ok; });
socket.send(JSON.stringify({ id: 1, method: "Page.captureScreenshot", params: { format: "png", clip: { ...clip, scale: 2 } } }));
const { data } = await new Promise((ok) => { socket.onmessage = (m) => { const a = JSON.parse(m.data); if (a.id === 1) ok(a.result); }; });
process.stdout.write(data);
socket.close();
"""
PORT = 9377
problems = []


def js(expression):
    return webview.windows[0].evaluate_js(expression)


def until(expression, seconds=60):
    end = time.time() + seconds
    while not js(expression):
        if time.time() > end:
            raise TimeoutError(expression)
        time.sleep(0.1)


def shot(name, selector="html"):
    clip = js(f"""(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect();
        const x = Math.max(0, r.left), y = Math.max(0, r.top);
        return {{ x, y, width: Math.min(innerWidth, r.right) - x, height: Math.min(innerHeight, r.bottom) - y }}; }})()""")
    done = subprocess.run(["node", "--input-type=module", "-e", CDP, str(PORT), json.dumps(clip)], capture_output=True, text=True, check=True)
    (HERE / "img" / f"{name}.png").write_bytes(base64.b64decode(done.stdout))


def tour():
    try:
        while not webview.windows:
            time.sleep(0.02)
        webview.windows[0].events.loaded.wait(20)
        webview.windows[0].resize(1040, 700)
        until("document.documentElement.dataset.ready")
        until("!/prépare/.test(document.getElementById('status').textContent)")
        js(f"(() => {{ const e = document.getElementById('editor'); e.value = {json.dumps(TEXT)}; e.dispatchEvent(new Event('input')); document.getElementById('correct').focus(); }})()")
        time.sleep(0.3)
        shot("ecrire")
        js("document.getElementById('correct').click()")
        until("document.querySelectorAll('.mark').length > 2 && /correction/.test(document.getElementById('status').textContent)")
        time.sleep(0.5)
        print(js("document.getElementById('result').innerText"), js("document.getElementById('status').textContent"), sep="\n")
        shot("corriger")
        js("[...document.querySelectorAll('.mark')].find((m) => !m.classList.contains('doubt')).click()")
        time.sleep(0.3)
        shot("carte", "#card")
        js("document.getElementById('card').hidePopover(); document.getElementById('settings').click()")
        time.sleep(0.4)
        shot("reglages")
    except Exception as error:
        problems.append(repr(error))
    finally:
        webview.windows[0].destroy()


webview = window._import_webview()
webview.settings["REMOTE_DEBUGGING_PORT"] = PORT
tie_children()
threading.Thread(target=tour, daemon=True).start()
window.open_window()
print("\n".join(problems) or "ok", flush=True)
for _ in range(40):                                  # WebView2 lets go of its profile a moment later
    shutil.rmtree(os.environ["DYSFR_DATA"], ignore_errors=True)
    if not os.path.exists(os.environ["DYSFR_DATA"]):
        break
    time.sleep(0.25)
os._exit(bool(problems))
