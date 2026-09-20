"""The same application without a window: one JSON object per line on stdin and stdout.

    -> {"id": 1, "call": "correct", "args": [{"request_id": "r1", "revision": 1, "text": "…", "level": "equilibre"}]}
    <- {"id": 1, "value": {"accepted": true}}        or {"id": 1, "error": "…"}
    <- {"event": {"type": "result", …}}

It ends when stdin closes. For automated tests, also of the installed .exe.
"""
from __future__ import annotations

import json
import sys
import threading

from dysfr.app.build import build


def main() -> int:
    lock = threading.Lock()

    def write(message: dict) -> None:
        with lock:
            sys.stdout.write(json.dumps(message) + "\n")    # ASCII: no code page can break it
            sys.stdout.flush()

    api, service = build(lambda event: write({"event": event}))
    service.start()
    try:
        for line in sys.stdin:
            message: dict = {}
            try:
                message = json.loads(line)
                if message["call"].startswith("_"):
                    raise AttributeError(message["call"])
                value = getattr(api, message["call"])(*message.get("args", []))
                write({"id": message.get("id"), "value": value})
            except Exception as error:
                write({"id": message.get("id"), "error": f"{type(error).__name__}: {error}"})
    finally:
        service.close()
    return 0
