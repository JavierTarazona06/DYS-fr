"""Pictures of the real window, with the real engine, for guide.html. Needs a Python with pywebview:

    python docs/guide/shots.py && node docs/guide/build.mjs

It opens DYS-fr with its own data folder, so nobody's settings appear or change. Nothing is downloaded and no
AI runs: the last picture only shows how it is offered on a computer that can run it.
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
os.environ.setdefault("DYSFR_LLAMA", sys.executable)            # the offer only looks whether the file is there
from dysfr.app import window  # noqa: E402
from dysfr.engines.llm import download  # noqa: E402
from dysfr.platform.job import tie_children  # noqa: E402

TEXT = ("Bonjour Madame,\nJe sui malade depui hier soir. Je ne pourai pas venir a l’école demin. "
        "Ma seur Naëlle vous donera le certificat.")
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
download.ram_ok = lambda model: True                            # not how much memory this computer has free right now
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
    time.sleep(0.6)                                  # Minou finishes nodding, and what opened finishes arriving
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
        webview.windows[0].resize(1000, 860)
        until("document.documentElement.dataset.ready")
        until("!/prépare/.test(document.getElementById('status').textContent)")
        (HERE / "img" / "minou.svg").write_text(js("document.getElementById('mascot').innerHTML").replace(
            "<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1), encoding="utf-8")
        js(f"(() => {{ const e = document.getElementById('editor'); e.value = {json.dumps(TEXT)}; e.dispatchEvent(new Event('input')); document.getElementById('correct').focus(); }})()")
        shot("ecrire", ".sheet.input")
        js("document.getElementById('correct').click()")
        until("document.querySelectorAll('.mark').length > 2 && /correction/.test(document.getElementById('status').textContent)")
        print(js("document.getElementById('result').innerText"), js("document.getElementById('status').textContent"), sep="\n")
        shot("corriger")
        js("document.querySelector('.mark.doubt').click()")
        shot("fiche", "#card")
        js("document.getElementById('dismiss').click(); document.getElementById('customize').click()")
        js("for (const id of ['square', 'beret', 'ginger']) document.querySelector(`#wardrobe input[value=${id}]`).click()")
        shot("minou", "#wardrobe")
        js("document.getElementById('cancel-look').click(); document.getElementById('settings').click()")
        shot("reglages", "#comfort")
        until("!document.getElementById('ai').hidden", 5)
        if note := js("document.getElementById('ai-note').textContent"):
            raise RuntimeError(note)
        js("document.getElementById('ai').scrollIntoView({ block: 'center' })")
        shot("ia", "#ai")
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
