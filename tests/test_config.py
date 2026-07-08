"""Tests for configuration layering and coercion."""
from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from stay_awake.config import (
    DEFAULT_INTERVAL_MIN,
    Settings,
    effective_stop_time,
    load_settings,
)


def test_defaults() -> None:
    settings = load_settings({}, path=None, environ={})
    assert settings.interval_min == DEFAULT_INTERVAL_MIN
    assert settings.method == "both"
    assert settings.duration_s is None
    assert settings.until is None


def test_env_overrides_defaults() -> None:
    settings = load_settings(
        {},
        path=None,
        environ={"STAY_AWAKE_INTERVAL": "7", "STAY_AWAKE_METHOD": "power"},
    )
    assert settings.interval_min == 7
    assert settings.method == "power"


def test_cli_overrides_env() -> None:
    settings = load_settings(
        {"interval": 2}, path=None, environ={"STAY_AWAKE_INTERVAL": "7"}
    )
    assert settings.interval_min == 2


def test_file_read_and_overridden(tmp_path: Path) -> None:
    cfg = tmp_path / "config.toml"
    cfg.write_text('interval = 10\nmethod = "input"\njitter = 5\n')

    from_file = load_settings({}, path=cfg, environ={})
    assert (from_file.interval_min, from_file.method, from_file.jitter) == (10, "input", 5)

    # Env beats file; CLI beats both.
    env_wins = load_settings({}, path=cfg, environ={"STAY_AWAKE_INTERVAL": "4"})
    assert env_wins.interval_min == 4 and env_wins.method == "input"

    cli_wins = load_settings(
        {"interval": 1}, path=cfg, environ={"STAY_AWAKE_INTERVAL": "4"}
    )
    assert cli_wins.interval_min == 1


def test_duration_and_until_parsed() -> None:
    settings = load_settings(
        {"duration": "90m", "until": "23:59"}, path=None, environ={}
    )
    assert settings.duration_s == 5400
    assert isinstance(settings.until, datetime)


def test_nonpositive_interval_falls_back() -> None:
    settings = load_settings({"interval": 0}, path=None, environ={})
    assert settings.interval_min == DEFAULT_INTERVAL_MIN


def test_invalid_method_raises() -> None:
    with pytest.raises(ValueError):
        load_settings({"method": "sideways"}, path=None, environ={})


def test_bool_env_coercion() -> None:
    settings = load_settings({}, path=None, environ={"STAY_AWAKE_QUIET": "true"})
    assert settings.quiet is True


def test_effective_stop_time_none() -> None:
    assert effective_stop_time(Settings()) is None


def test_effective_stop_time_picks_earliest() -> None:
    soon = datetime.now() + timedelta(minutes=1)
    # duration resolves to ~1h from now; the nearer 'until' should win.
    settings = Settings(duration_s=3600, until=soon)
    assert effective_stop_time(settings) == soon
