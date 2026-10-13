"""The single LanguageTool shared by every worktree in development: http://127.0.0.1:18081.

    python tools/dev_lt.py start | stop | status

`start` does nothing if it already answers. The real java.exe is used on purpose: the `java` on
the PATH is a launcher that leaves the JVM orphaned when it is killed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PORT = 18081
URL = f"http://127.0.0.1:{PORT}"
MAIN = Path(os.environ.get("DYSFR_MAIN", "Z:/Proyectos/Data/DYS-fr"))
ASSETS = Path(os.environ.get("DYSFR_ASSETS", MAIN / "resources"))
JAVA = Path(os.environ.get("DYSFR_JAVA", "C:/Program Files/Java/jdk-25/bin/java.exe"))
STATE = MAIN / "agent-logs" / "dev-board" / "lt"        # outside Git
# Each pipeline takes about 150 MB: four of them ended the server with OutOfMemoryError. Others wait.
CONFIG = "pipelineCaching=true\ncacheSize=0\nmaxPipelinePoolSize=2\npipelineExpireTimeInSeconds=36000\n"


def check(text: str, timeout: float = 30) -> list[dict]:
    data = urllib.parse.urlencode({"language": "fr", "text": text}).encode()
    with urllib.request.urlopen(f"{URL}/v2/check", data, timeout=timeout) as answer:
        return json.load(answer)["matches"]


def alive(timeout: float = 3) -> bool:
    try:
        with urllib.request.urlopen(f"{URL}/v2/languages", timeout=timeout):
            return True
    except OSError:
        return False


def start(wait_s: float = 90) -> None:
    if alive():
        return
    STATE.mkdir(parents=True, exist_ok=True)
    config = STATE / "server.properties"
    config.write_text(CONFIG, encoding="ascii")
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    args = [str(JAVA), "-Xmx448m", "-cp", "languagetool-server.jar", "org.languagetool.server.HTTPServer",
            "--config", str(config), "--port", str(PORT)]
    with open(STATE / "server.log", "ab") as log:
        options = dict(cwd=ASSETS / "languagetool", stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        try:        # outlive the job of the shell that starts it, if that job allows it
            process = subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
        except PermissionError:
            process = subprocess.Popen(args, creationflags=flags, **options)
    end = time.time() + wait_s
    while not alive(1):
        if process.poll() is not None:
            if alive():             # another agent won the race for the port
                return
            sys.exit(f"LanguageTool ended with code {process.returncode}: see {STATE / 'server.log'}")
        if time.time() > end:
            process.kill()
            sys.exit(f"LanguageTool did not answer in {wait_s:.0f} s")
        time.sleep(0.2)
    (STATE / "pid").write_text(str(process.pid), encoding="ascii")
    check("Je sui contant de te voir.")     # the first French check builds the pipeline


def stop() -> None:
    pid = STATE / "pid"
    if pid.is_file():
        number = pid.read_text(encoding="ascii").strip()
        # A PID can be reused: only kill it if it is still a java.exe.
        found = subprocess.run(["tasklist", "/FI", f"PID eq {number}", "/FO", "CSV", "/NH"],
                               capture_output=True, text=True).stdout
        if "java.exe" in found.lower():
            subprocess.run(["taskkill", "/F", "/PID", number], capture_output=True)
        pid.unlink()


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command not in ("start", "stop", "status"):
        sys.exit(__doc__)
    if command != "status":
        {"start": start, "stop": stop}[command]()
    print(f"{URL} {'ready' if alive() else 'stopped'}")


if __name__ == "__main__":
    main()
