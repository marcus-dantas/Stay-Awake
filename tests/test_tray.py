"""Tests for the tray worker's lifecycle, without pystray or a display."""
from __future__ import annotations

import sys
import threading
import types
from typing import Any

import pytest

import stay_awake.tray as tray
from stay_awake.config import Settings


class _FakeSession:
    """Stand-in for AwakeSession that records nothing and never touches the OS."""

    power_active = True

    def __init__(self, *_args: Any, **_kwargs: Any) -> None:
        pass

    def __enter__(self) -> _FakeSession:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None

    def tick(self) -> None:
        pass


class _InactivePowerSession(_FakeSession):
    """Simulates wakepy failing to activate the native assertion."""

    power_active = False


@pytest.fixture(autouse=True)
def _fast_fake_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tray, "AwakeSession", _FakeSession)
    monkeypatch.setattr(tray, "_POLL_SECONDS", 0.02)


def test_worker_honours_deadline_and_closes_tray() -> None:
    settings = Settings(method="power", interval_min=60, duration_s=0.1)
    worker = tray._Worker(settings)
    finished: list[bool] = []
    worker.set_finish_callback(lambda: finished.append(True))

    worker._run()  # synchronous; returns once the deadline passes

    assert finished == [True]


def test_worker_manual_stop_does_not_close_tray_twice() -> None:
    settings = Settings(method="power", interval_min=60)  # no deadline
    worker = tray._Worker(settings)
    called: list[bool] = []
    worker.set_finish_callback(lambda: called.append(True))

    worker._stop.set()  # simulate a user-initiated Quit
    worker._run()

    # Quit closes the icon directly, so the worker must NOT invoke the callback.
    assert called == []


def test_worker_power_activation_failure_closes_tray(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tray, "AwakeSession", _InactivePowerSession)
    settings = Settings(method="power", interval_min=60)  # no deadline: would loop forever
    worker = tray._Worker(settings)
    finished: list[bool] = []
    worker.set_finish_callback(lambda: finished.append(True))

    worker._run()  # must return promptly because the native assertion is inactive

    assert finished == [True]


def test_pause_during_poll_wait_suppresses_nudge(monkeypatch: pytest.MonkeyPatch) -> None:
    # Pausing mid-wait must prevent the pending nudge — Pause fully suspends
    # keeping-awake (README). Driven deterministically via a controlled wait.
    ticks: list[int] = []

    class _CountingSession(_FakeSession):
        def tick(self) -> None:
            ticks.append(1)

    monkeypatch.setattr(tray, "AwakeSession", _CountingSession)
    monkeypatch.setattr(tray, "_POLL_SECONDS", 1.0)
    # interval_s == _POLL_SECONDS, so a single elapsed poll would otherwise nudge.
    settings = Settings(method="input", interval_min=1.0 / 60)
    worker = tray._Worker(settings)
    worker.set_finish_callback(lambda: None)

    calls = {"n": 0}

    def fake_wait(timeout: float | None = None) -> bool:
        calls["n"] += 1
        if calls["n"] == 1:
            worker._paused.set()  # user pauses DURING the first poll wait
            return False          # ...but stop was not requested
        worker._stop.set()        # end the loop on the next wait
        return True

    monkeypatch.setattr(worker._stop, "wait", fake_wait)

    worker._run()  # deterministic: fake_wait drives the whole sequence

    assert ticks == []  # the old ordering would record exactly one nudge here


class _FakeIcon:
    """Fake pystray Icon whose run() records ordering and blocks until stopped."""

    def __init__(self, order: list[str]) -> None:
        self._order = order
        self.visible = False
        self._stopped = threading.Event()

    def run(self, setup: Any = None) -> None:
        self._order.append("run")
        if setup is not None:
            # Real pystray invokes setup in a thread once the loop is running.
            threading.Thread(target=setup, args=(self,), daemon=True).start()
        self._stopped.wait(timeout=5.0)  # simulate the blocking event loop
        self._order.append("run-return")

    def stop(self) -> None:
        self._stopped.set()

    def update_menu(self) -> None:
        pass


def test_run_starts_worker_only_after_loop_is_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The worker must be started AFTER the tray loop begins, so that a fast
    # self-termination (inactive power) calls icon.stop() on a live loop.
    # Ordering is race-free here: _Worker.start() is synchronous, and run()
    # records "run" before it can spawn the setup that starts the worker.
    order: list[str] = []

    fake_pystray = types.ModuleType("pystray")
    fake_pystray.Icon = lambda *_a, **_k: _FakeIcon(order)  # type: ignore[attr-defined]
    fake_pystray.Menu = lambda *items: items                # type: ignore[attr-defined]
    fake_pystray.MenuItem = lambda *a, **k: a               # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pystray", fake_pystray)

    original_start = tray._Worker.start

    def spy_start(self: tray._Worker) -> None:
        order.append("worker-start")
        original_start(self)

    monkeypatch.setattr(tray._Worker, "start", spy_start)
    monkeypatch.setattr(tray, "AwakeSession", _InactivePowerSession)
    monkeypatch.setattr(tray, "_POLL_SECONDS", 0.02)

    rc = tray.run(Settings(method="power", interval_min=60))

    assert rc == 0
    # Fails on the old start-before-run ordering; passes with run(setup=...).
    assert order.index("run") < order.index("worker-start")
    assert order[-1] == "run-return"  # loop actually stopped -> tray closed
