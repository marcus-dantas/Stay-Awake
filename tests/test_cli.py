"""Tests for CLI argument parsing and settings assembly."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from stay_awake.cli import settings_from_args


@pytest.fixture(autouse=True)
def _isolate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ignore any real STAY_AWAKE_* env vars and user config file during tests."""
    for name in list(os.environ):
        if name.startswith("STAY_AWAKE_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("stay_awake.config.config_path", lambda: tmp_path / "absent.toml")


def test_defaults() -> None:
    settings = settings_from_args([])
    assert settings.method == "both"
    assert settings.interval_min == 3.0
    assert settings.tray is False


def test_positional_is_interval_alias() -> None:
    assert settings_from_args(["5"]).interval_min == 5


def test_interval_flag_wins_over_positional() -> None:
    assert settings_from_args(["5", "-i", "2"]).interval_min == 2


def test_method_and_duration() -> None:
    settings = settings_from_args(["-m", "power", "-d", "1h30m"])
    assert settings.method == "power"
    assert settings.duration_s == 5400


def test_invalid_method_exits() -> None:
    with pytest.raises(SystemExit):
        settings_from_args(["-m", "bogus"])


def test_invalid_duration_exits() -> None:
    # A bad value must become a clean usage error, not an uncaught traceback.
    with pytest.raises(SystemExit):
        settings_from_args(["-d", "bogus"])


def test_dependency_error_suggests_input_when_only_wakepy_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import stay_awake.cli as cli

    real = cli.find_spec
    monkeypatch.setattr(cli, "find_spec", lambda name: None if name == "wakepy" else real(name))

    message = cli._dependency_error("both")
    assert message is not None
    assert "wakepy" in message
    assert "-m input" in message  # pyautogui is present, so offer the input-only path
    # The input method needs only pyautogui (present here), so no error.
    assert cli._dependency_error("input") is None


def test_dependency_error_none_when_all_present(monkeypatch: pytest.MonkeyPatch) -> None:
    import stay_awake.cli as cli

    monkeypatch.setattr(cli, "find_spec", lambda _name: object())
    assert cli._dependency_error("both") is None


def test_version_exits_zero() -> None:
    with pytest.raises(SystemExit) as excinfo:
        settings_from_args(["--version"])
    assert excinfo.value.code == 0
