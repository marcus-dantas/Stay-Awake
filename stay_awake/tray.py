"""Optional system-tray GUI (requires the ``[gui]`` extra: pystray + pillow)."""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from stay_awake.config import Settings, effective_stop_time
from stay_awake.keeper import AwakeSession, KeeperStopped

log = logging.getLogger("stay_awake")

_ACTIVE_COLOUR = (76, 175, 80, 255)    # green
_PAUSED_COLOUR = (158, 158, 158, 255)  # grey
_POLL_SECONDS = 1.0


def _icon_image(active: bool) -> Any:
    from PIL import Image, ImageDraw

    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse(
        (8, 8, size - 8, size - 8),
        fill=_ACTIVE_COLOUR if active else _PAUSED_COLOUR,
    )
    return image


class _Worker:
    """Runs the awake session on a background thread.

    Pausing fully releases the keep-awake session — both the native power
    assertion and the input nudges — so a paused tray genuinely lets the
    machine sleep; resuming re-acquires it. It also honours the session's
    ``--duration``/``--until`` stop time, closing the tray when reached.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._paused = threading.Event()
        self._stop = threading.Event()
        self._finished = threading.Event()
        self._on_finished: Callable[[], None] | None = None
        self._thread = threading.Thread(target=self._run, name="stay-awake", daemon=True)

    def set_finish_callback(self, callback: Callable[[], None]) -> None:
        self._on_finished = callback

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)

    @property
    def active(self) -> bool:
        return not self._paused.is_set()

    def toggle_pause(self) -> None:
        if self._paused.is_set():
            self._paused.clear()
        else:
            self._paused.set()

    def _expired(self, stop_at: datetime | None) -> bool:
        return stop_at is not None and datetime.now() >= stop_at

    def _run(self) -> None:
        interval_s = self._settings.interval_min * 60
        stop_at = effective_stop_time(self._settings)
        try:
            while not self._stop.is_set() and not self._expired(stop_at):
                if self._paused.is_set():
                    # Hold no session while paused: the machine is free to sleep.
                    self._stop.wait(0.5)
                    continue
                with AwakeSession(self._settings.method, self._settings.jitter) as session:
                    if self._settings.method == "power" and not session.power_active:
                        # Nothing else keeps the machine awake — close the tray
                        # rather than sit "Active" doing nothing (mirrors the CLI).
                        log.error("Could not keep the system awake; closing.")
                        break
                    elapsed = 0.0
                    while not self._stop.is_set() and not self._paused.is_set():
                        if self._expired(stop_at):
                            break
                        if self._stop.wait(_POLL_SECONDS):
                            break
                        # The user may have paused during the wait above; honour
                        # it before nudging so Pause never lets one more through.
                        if self._paused.is_set():
                            break
                        elapsed += _POLL_SECONDS
                        if elapsed >= interval_s:
                            elapsed = 0.0
                            session.tick()
                            log.info("nudge @ %s", time.strftime("%H:%M:%S"))
        except KeeperStopped as exc:
            log.info("%s", exc)
        finally:
            self._finish()

    def _finish(self) -> None:
        if self._finished.is_set():
            return
        self._finished.set()
        # Only close the tray ourselves if we stopped of our own accord
        # (deadline / fail-safe); a user-initiated Quit closes the icon directly.
        if not self._stop.is_set() and self._on_finished is not None:
            self._on_finished()


def run(settings: Settings) -> int:
    try:
        import pystray
    except ImportError:
        log.error(
            "Tray mode needs the GUI extra. Install it with: "
            "pip install 'stay-awake[gui]'"
        )
        return 1

    worker = _Worker(settings)

    def status_text(_item: Any) -> str:
        return "Status: Active" if worker.active else "Status: Paused"

    def toggle_text(_item: Any) -> str:
        return "Pause" if worker.active else "Resume"

    def on_toggle(icon: Any, _item: Any) -> None:
        worker.toggle_pause()
        icon.icon = _icon_image(worker.active)
        icon.update_menu()

    def on_quit(icon: Any, _item: Any) -> None:
        worker.stop()
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(status_text, None, enabled=False),
        pystray.MenuItem(toggle_text, on_toggle),
        pystray.MenuItem("Quit", on_quit),
    )
    icon = pystray.Icon("stay-awake", _icon_image(True), "Stay-Awake", menu)
    worker.set_finish_callback(icon.stop)

    def _on_ready(running_icon: Any) -> None:
        # Start the worker only once the tray loop is running, so a fast
        # self-termination (power activation failure, an already-expired
        # deadline) calls icon.stop() while the loop is live rather than
        # before it starts — otherwise stop() is a no-op and run() hangs open.
        running_icon.visible = True
        worker.start()

    icon.run(setup=_on_ready)
    return 0
