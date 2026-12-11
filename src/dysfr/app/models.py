"""The optional AI on the side of the application: which model there is, its download, and whether it is on.

It is off until the person turns it on, and nothing here runs before that. The only connection of DYS-fr to
another computer is the download that the person starts: it asks for one file and says nothing about them.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from dysfr.app.paths import data_folder
from dysfr.contracts import Edit, EngineError
from dysfr.engines.llm.download import Downloader, Model, Progress
from dysfr.engines.llm.proposer import EXAMPLES, LLMProposer
from dysfr.engines.llm.server import LlamaServer, default_binary

#: Chosen in ADR-004. The commit is part of the address: the file cannot change behind our back.
GEMMA = Model(
    id="gemma-4-e2b", label="Gemma 4", filename="gemma-4-E2B-it-Q4_0.gguf",
    url="https://huggingface.co/ggml-org/gemma-4-E2B-it-GGUF/resolve/2a8538c2e2d4687953a86c422c7c623cfd022880/gemma-4-E2B-it-Q4_0.gguf",
    size_bytes=2841481184, sha256="8e30dff3ac4c8434c49a7036fa15564bdbb6044e42bf04550bf1a096ad7e6a52",
    licence="Apache-2.0", ram_bytes=2_200_000_000)      # it uses 1.7 GB: a good part of the file stays on the disk
TIMEOUT_S = 30      # one long sentence on a slow processor; the first correction is already on the screen


class Ai:
    """The second `Proposer` of the pipeline, there only when the person wants it and has the model."""
    name = "llm"

    def __init__(self, settings: Callable[[], Mapping[str, Any]], emit: Callable[[dict], None], *, model: Model = GEMMA,
                 folder: Path | None = None, binary: Path | None = None, server: Callable[..., Any] = LlamaServer) -> None:
        self._settings, self._model, self._binary, self._server = settings, model, binary or default_binary(), server
        self._emit, self._proposer, self._engine, self.on_ready = emit, None, None, lambda: None
        self._downloader = Downloader(folder or data_folder() / "models", self._progress)

    # --- What the service asks -------------------------------------------------------------------

    def state(self) -> str:
        """off: not wanted. unavailable: wanted, but a piece is missing. Otherwise "", and it can start."""
        if not self._settings().get("advanced_enabled"):
            return "off"
        return "" if self._binary.is_file() and self._downloader.installed(self._model) else "unavailable"

    def prepare(self) -> None:
        if self.state():
            raise EngineError("llm: not available")
        if self._proposer is None:
            # The processor only: it is what was measured, and it already answers in time.
            self._engine = self._server(self._downloader.path(self._model), self._binary, gpu=False,
                                        spare_ram=self._model.needs_ram - self._model.size_bytes)
            self._proposer = LLMProposer(self._engine, self._model.id, timeout_s=TIMEOUT_S, examples=EXAMPLES)
        self._proposer.prepare()

    def propose(self, passage: str, protected: Sequence[tuple[int, int]]) -> list[Edit]:
        proposer = self._proposer
        if proposer is None or self.state():
            raise EngineError("llm: not available")
        return proposer.propose(passage, protected)

    def fallen(self) -> bool:
        """After asking it something: no longer there. No memory to come back, too slow, or it broke."""
        return self._engine is not None and not self._engine.running

    def rest(self) -> None:
        """Turned off: give the memory back now."""
        proposer, self._proposer = self._proposer, None
        if proposer is not None:
            proposer.close()

    def close(self) -> None:
        self._downloader.cancel()
        self.rest()

    # --- What the window asks --------------------------------------------------------------------

    def models(self) -> list[dict[str, Any]]:
        """Empty without the program that runs the model: the window then offers nothing."""
        return [self._downloader.info(self._model)] if self._binary.is_file() else []

    def download(self, model_id: str) -> bool:
        return self._binary.is_file() and model_id == self._model.id and self._downloader.start(self._model)

    def cancel(self) -> None:
        self._downloader.cancel()

    def _progress(self, progress: Progress) -> None:
        self._emit(progress.event())
        if progress.state == "done":
            self.on_ready()
