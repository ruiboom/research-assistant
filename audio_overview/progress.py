"""
ProgressReporter: thin wrapper for emitting pipeline status to the UI.

Think of it as a stage manager calling out cues during a live production —
each stage in the pipeline calls report() and the UI handles the display.
"""

from typing import Callable, Optional


class ProgressReporter:
    """
    Emits (message, percentage) tuples to a callback function.

    The callback is injected at construction time, so the same pipeline
    logic works with a terminal spinner, a websocket, or a React state setter.
    """

    def __init__(self, callback: Optional[Callable[[str, int], None]] = None):
        # Default to printing to stdout if no callback provided
        self._callback = callback or (lambda msg, pct: print(f"[{pct:3d}%] {msg}"))

    def report(self, message: str, percentage: int) -> None:
        """Emit a progress update. percentage should be 0–100."""
        self._callback(message, max(0, min(100, percentage)))
