"""The heart of the corrector: proposals in, safe edits out. Standard library only."""

from .align import align
from .choice import by_ear
from .guards import judge_all
from .protect import protected_spans
from .render import compose, render, to_corrected

__all__ = ["align", "by_ear", "compose", "judge_all", "protected_spans", "render", "to_corrected"]
