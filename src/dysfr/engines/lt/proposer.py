"""LanguageTool as a `Proposer`: the first stage of the product."""
from __future__ import annotations

import unicodedata
from typing import Any, Protocol, Sequence

from dysfr.contracts import Edit, Lexicon
from dysfr.core.protect import is_protected

from .heard import Heard
from .matches import composed, to_edits


class Server(Protocol):
    def start(self) -> None: ...
    def check(self, text: str) -> list[dict[str, Any]]: ...
    def close(self) -> None: ...


class LTProposer:
    name = "lt"

    def __init__(self, server: Server | None = None, lexicon: Lexicon | None = None, order: str = "sound") -> None:
        if server is None:
            from .server import LTServer
            server = LTServer()
        if lexicon is None:
            from .lexicon import load
            lexicon = load()
        self.server, self.lexicon, self.order = server, lexicon, order
        self._heard = Heard(lexicon).like

    def prepare(self) -> None:
        self.server.start()

    def propose(self, passage: str, protected: Sequence[tuple[int, int]]) -> list[Edit]:
        if unicodedata.is_normalized("NFC", passage):
            edits = to_edits(passage, self.server.check(passage), self.lexicon, self.order, self._heard)
        else:
            text, origin = composed(passage)
            edits = [Edit.make(passage, origin[e.start], origin[e.end], e.replacement, kind=e.kind, source=e.source,
                               confidence=e.confidence, alternatives=e.alternatives)
                     for e in to_edits(text, self.server.check(text), self.lexicon, self.order, self._heard)]
        return [e for e in edits if not is_protected(e.start, e.end, protected)]

    def close(self) -> None:
        self.server.close()
