"""Settings and personal dictionary on disk.

settings.json and dictionary.txt, inside data_folder(). Only preferences and the single words the person asked
to keep: never a text. The uninstaller deletes these two names when asked to forget everything.
"""
from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, TypeVar

from dysfr.app.paths import data_folder
from dysfr.contracts import DEFAULT_SETTINGS, LEVELS

log = logging.getLogger(__name__)
T = TypeVar("T")

CHOICES = {
    "level": LEVELS,
    "font": ("lexend", "atkinson", "opendyslexic", "system"),
    "theme": ("creme", "clair", "sombre", "contraste"),
    # The same wardrobe as ui/minou.js.
    "pet_glasses": ("none", "round", "square"),
    "pet_hat": ("none", "beret", "magic"),
    "pet_coat": ("violet", "blue", "green", "ginger"),
}
SWITCHES = ("advanced_enabled", "calm")
# The sliders of ui/comfort.js have these same ends.
RANGES = {"font_size": (14, 40), "line_height": (1.2, 3), "letter_spacing": (0, 0.3), "word_spacing": (0, 0.8)}
LONGEST_WORD = 60
# What 0.1 saved, and its own defaults: they say nothing about what the person prefers.
FROM_01 = {"font_size": ("font_size_px", 16), "line_height": ("line_height", 1.6)}


class Store:
    def __init__(self, folder: Path | None = None) -> None:
        folder = folder or data_folder()
        self._settings_file, self._words_file = folder / "settings.json", folder / "dictionary.txt"
        self._lock = threading.Lock()       # pywebview runs every call in its own thread
        self.settings: dict[str, Any] = {**DEFAULT_SETTINGS, **_read_settings(self._settings_file)}
        self.words: list[str] = _tidy(_read(self._words_file).splitlines())
        if not self._settings_file.exists() and (old := _from_01(folder / "config.yaml")):
            self.update(old)

    def update(self, patch: Mapping[str, Any]) -> dict[str, Any]:
        with self._lock:
            settings = {**self.settings, **valid(patch)}
            if settings != self.settings or not self._settings_file.exists():
                self.settings = settings
                _write(self._settings_file, json.dumps(settings, ensure_ascii=False, indent=2))
            return dict(self.settings)

    def add(self, word: str) -> list[str]:
        return self._keep(lambda: [*self.words, word])

    def remove(self, word: str) -> list[str]:
        return self._keep(lambda: [w for w in self.words if w.casefold() != word.strip().casefold()])

    def _keep(self, change: Callable[[], list[str]]) -> list[str]:
        with self._lock:
            words = _tidy(change())
            if words != self.words:
                self.words = words
                _write(self._words_file, "".join(f"{w}\n" for w in words))
            return list(self.words)


def valid(patch: Mapping[str, Any]) -> dict[str, Any]:
    """The part of the patch that makes sense: the file can be edited by hand and the window can be wrong."""
    out: dict[str, Any] = {}
    for key, value in patch.items():
        if key in CHOICES and value in CHOICES[key] or key in SWITCHES and isinstance(value, bool):
            out[key] = value
        elif key == "model_id" and isinstance(value, str) and re.fullmatch(r"[\w.:-]{0,80}", value):
            out[key] = value
        elif key in RANGES and type(value) in (int, float) and math.isfinite(value):
            low, high = RANGES[key]
            out[key] = min(max(value, low), high)
    return out


def _tidy(words: Iterable[str]) -> list[str]:
    """Single words, once each whatever their capitals, in alphabetical order."""
    kept: dict[str, str] = {}
    for word in map(str.strip, words):
        if 0 < len(word) <= LONGEST_WORD and len(word.split()) == 1 and "\ufffd" not in word and any(map(str.isalpha, word)):
            kept.setdefault(word.casefold(), word)
    return sorted(kept.values(), key=str.casefold)


def _read_settings(path: Path) -> dict[str, Any]:
    try:
        saved = json.loads(_read(path) or "{}")
    except ValueError:
        saved = None
    if not isinstance(saved, dict):
        log.warning("%s is damaged: back to the default settings", path.name)
        return {}
    return valid(saved)


def _from_01(path: Path) -> dict[str, Any]:
    """Size and line height chosen in version 0.1. Its file is only read, because 0.1 may still be installed.

    0.1 wrote it with yaml.safe_dump, one key per line, so two numbers do not need a YAML library.
    """
    text, chosen = _read(path), {}
    for key, (name, default) in FROM_01.items():
        found = re.search(rf"^\s+{name}:\s*([\d.]+)\s*$", text, re.M)
        try:
            value = float(found[1]) if found else default
        except ValueError:
            continue
        if value != default:
            chosen[key] = int(value) if value.is_integer() else value
    return chosen


def _read(path: Path) -> str:
    try:
        return _patiently(path.read_bytes).decode("utf-8-sig", errors="replace")
    except FileNotFoundError:
        return ""
    except OSError as error:
        log.warning("%s cannot be read: %s", path.name, type(error).__name__)
        return ""


def _write(path: Path, content: str) -> None:
    """Into a file beside it, down to the disk, and then swapped: a cut at any point leaves the previous one whole.
    When it cannot be saved, the change still counts until the window closes."""
    beside = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(beside, "w", encoding="utf-8", newline="\n") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        _patiently(lambda: os.replace(beside, path))
    except OSError as error:
        log.warning("%s cannot be saved: %s", path.name, type(error).__name__)


def _patiently(action: Callable[[], T], seconds: float = 0.5) -> T:
    """An antivirus or a backup can hold a file for an instant."""
    end = time.monotonic() + seconds
    while True:
        try:
            return action()
        except PermissionError:
            if time.monotonic() > end:
                raise
            time.sleep(0.02)
