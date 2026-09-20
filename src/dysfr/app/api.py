"""What the window can call: the same names as BRIDGE_CALLS in ui/contracts.js."""
from __future__ import annotations

from typing import Any, Mapping

from dysfr.app.service import Service
from dysfr.contracts import DEFAULT_SETTINGS


class MemoryStore:
    """Settings and dictionary that last as long as the process, until V3 keeps them on disk."""

    def __init__(self) -> None:
        self.settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
        self.words: list[str] = []

    def update(self, patch: Mapping[str, Any]) -> dict[str, Any]:
        self.settings.update({k: v for k, v in patch.items() if k in DEFAULT_SETTINGS})
        return dict(self.settings)

    def add(self, word: str) -> list[str]:
        if word.strip() and word.strip() not in self.words:
            self.words = sorted([*self.words, word.strip()], key=str.casefold)
        return list(self.words)

    def remove(self, word: str) -> list[str]:
        self.words = [w for w in self.words if w != word]
        return list(self.words)


class Api:
    """pywebview publishes every public method, so anything else here starts with an underscore."""

    def __init__(self, service: Service, store: MemoryStore) -> None:
        self._service, self._store = service, store

    def status(self) -> dict[str, str]:
        return self._service.status()

    def correct(self, request: Mapping[str, Any]) -> dict[str, bool]:
        return self._service.correct(request)

    def cancel(self, request_id: str) -> None:
        self._service.cancel(request_id)

    def settings_get(self) -> dict[str, Any]:
        return dict(self._store.settings)

    def settings_set(self, patch: Mapping[str, Any]) -> dict[str, Any]:
        return self._store.update(patch)

    def dictionary_list(self) -> list[str]:
        return list(self._store.words)

    def dictionary_add(self, word: str) -> list[str]:
        return self._store.add(word)

    def dictionary_remove(self, word: str) -> list[str]:
        return self._store.remove(word)

    def models_status(self) -> list[dict[str, Any]]:
        return []

    def models_download(self, model_id: str) -> dict[str, bool]:
        return {"accepted": False}

    def models_cancel(self) -> None:
        pass
