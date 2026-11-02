"""What the window can call: the same names as BRIDGE_CALLS in ui/contracts.js."""
from __future__ import annotations

from typing import Any, Mapping

from dysfr.app.service import Service
from dysfr.app.settings import Store


class Api:
    """pywebview publishes every public method, so anything else here starts with an underscore."""

    def __init__(self, service: Service, store: Store) -> None:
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
