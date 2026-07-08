"""Core keep-awake mechanisms: native power inhibition and input nudging.

Heavy, platform-specific dependencies (``pyautogui``, ``wakepy``) are imported
lazily inside functions so that importing this module never requires a display
or the optional GUI stack — importing ``pyautogui`` on a headless host raises.
"""
from __future__ import annotations

import logging
from contextlib import ExitStack
from types import TracebackType
from typing import Any

log = logging.getLogger("stay_awake")

NUDGE_PIXELS = 2
MOVE_DURATION = 0.1  # seconds per leg of the jiggle


class KeeperStopped(Exception):
    """Signals the run loop to stop cleanly (e.g. the fail-safe corner was hit)."""


def _pyautogui() -> Any:
    """Import pyautogui lazily and apply our timing/fail-safe preferences."""
    import pyautogui

    # We control timing with explicit ``duration`` values, so drop the implicit
    # 0.1s pause PyAutoGUI inserts after every call. FAILSAFE is left at its
    # default (True): flinging the cursor into a screen corner stops the tool.
    pyautogui.PAUSE = 0
    return pyautogui


def nudge(pixels: int = NUDGE_PIXELS) -> None:
    """Jiggle the cursor a few pixels, return it to its exact origin, tap shift."""
    pyautogui = _pyautogui()
    try:
        start_x, start_y = pyautogui.position()
        pyautogui.moveRel(pixels, 0, duration=MOVE_DURATION)
        pyautogui.moveTo(start_x, start_y, duration=MOVE_DURATION)
        pyautogui.press("shift")
    except pyautogui.FailSafeException as exc:  # cursor parked in a corner
        raise KeeperStopped("Fail-safe corner triggered — stopping.") from exc


class AwakeSession:
    """Hold a native power-inhibition assertion; ``tick()`` performs input nudges.

    ``method`` is one of ``"power"``, ``"input"`` or ``"both"``.
    """

    def __init__(self, method: str, jitter: int = NUDGE_PIXELS) -> None:
        self.method = method
        self.jitter = jitter
        self.power_active = False
        self._stack = ExitStack()

    def __enter__(self) -> AwakeSession:
        if self.method in ("power", "both"):
            from wakepy import keep

            # on_fail="pass": we inspect mode.active and emit our own tidy
            # message rather than let wakepy print a verbose ActivationWarning.
            mode = self._stack.enter_context(keep.presenting(on_fail="pass"))
            self.power_active = bool(mode.active)
            if not mode.active:
                # For "both" the input nudge is a genuine fallback; for "power"
                # there is nothing else to fall back on — the caller must decide.
                if self.method == "both":
                    log.warning(
                        "Native keep-awake could not activate; "
                        "falling back to input nudges only."
                    )
                else:
                    log.error("Native keep-awake could not activate.")
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._stack.close()

    def tick(self) -> None:
        if self.method in ("input", "both"):
            nudge(self.jitter)
