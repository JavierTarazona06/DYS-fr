"""The heart of the corrector: proposals in, safe edits out. Standard library only."""

from .align import align
from .protect import protected_spans
from .render import compose, render, to_corrected

__all__ = ["align", "compose", "protected_spans", "render", "to_corrected"]
