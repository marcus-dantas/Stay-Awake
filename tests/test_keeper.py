"""Tests for the keep-awake mechanisms, with pyautogui/wakepy mocked out."""
from __future__ import annotations

import sys
import types
from typing import Any

import pytest

from stay_awake import keeper


class FakePyAutoGui:
    """Minimal stand-in recording the calls nudge() makes."""

    FailSafeException = type("FailSafeException", (Exception,), {})

    def __init__(self) -> None:
        self.calls: list[tuple[Any, ...]] = []
        self._pos = (100, 200)

    def position(self) -> tuple[int, int]:
        return self._pos

    def moveRel(self, x: int, y: int, duration: float = 0) -> None:
        self.calls.append(("moveRel", x, y))

    def moveTo(self, x: int, y: int, duration: float = 0) -> None:
        self.calls.append(("moveTo", x, y))

    def press(self, key: str) -> None:
        self.calls.append(("press", key))


def _install_fake_wakepy(monkeypatch: pytest.MonkeyPatch, active: bool = True) -> dict[str, bool]:
    entered = {"entered": False}

    class FakeMode:
        def __enter__(self) -> Any:
            entered["entered"] = True
            return types.SimpleNamespace(active=active)

        def __exit__(self, *exc: object) -> bool:
            return False

    module = types.ModuleType("wakepy")
    module.keep = types.SimpleNamespace(presenting=lambda on_fail="warn": FakeMode())  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "wakepy", module)
    return entered


def test_nudge_returns_to_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakePyAutoGui()
    monkeypatch.setattr(keeper, "_pyautogui", lambda: fake)

    keeper.nudge(3)

    assert ("moveRel", 3, 0) in fake.calls
    assert ("moveTo", 100, 200) in fake.calls  # exact original position
    assert ("press", "shift") in fake.calls
    # The final cursor position must be the origin, not the offset point.
    assert fake.calls[-1] == ("press", "shift")
    assert fake.calls[-2] == ("moveTo", 100, 200)


def test_nudge_failsafe_becomes_keeperstopped(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakePyAutoGui()

    def boom(*_a: object, **_k: object) -> None:
        raise fake.FailSafeException()

    monkeypatch.setattr(fake, "moveRel", boom)
    monkeypatch.setattr(keeper, "_pyautogui", lambda: fake)

    with pytest.raises(keeper.KeeperStopped):
        keeper.nudge()


def test_power_method_activates_wakepy_without_nudging(monkeypatch: pytest.MonkeyPatch) -> None:
    entered = _install_fake_wakepy(monkeypatch)
    nudged: list[int] = []
    monkeypatch.setattr(keeper, "nudge", lambda *_a, **_k: nudged.append(1))

    with keeper.AwakeSession("power") as session:
        session.tick()

    assert entered["entered"] is True
    assert nudged == []


def test_input_method_nudges_without_wakepy(monkeypatch: pytest.MonkeyPatch) -> None:
    # Make importing wakepy fail, proving the input path never touches it.
    monkeypatch.setitem(sys.modules, "wakepy", None)
    nudged: list[int] = []
    monkeypatch.setattr(keeper, "nudge", lambda *_a, **_k: nudged.append(1))

    with keeper.AwakeSession("input") as session:
        session.tick()

    assert nudged == [1]


def test_both_method_does_both(monkeypatch: pytest.MonkeyPatch) -> None:
    entered = _install_fake_wakepy(monkeypatch)
    nudged: list[int] = []
    monkeypatch.setattr(keeper, "nudge", lambda *_a, **_k: nudged.append(1))

    with keeper.AwakeSession("both") as session:
        session.tick()

    assert entered["entered"] is True
    assert nudged == [1]


def test_power_active_flag_true(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_wakepy(monkeypatch, active=True)
    with keeper.AwakeSession("power") as session:
        assert session.power_active is True


def test_power_active_flag_false(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_fake_wakepy(monkeypatch, active=False)
    with keeper.AwakeSession("power") as session:
        assert session.power_active is False
