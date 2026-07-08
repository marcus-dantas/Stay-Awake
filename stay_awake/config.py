"""Layered configuration for Stay-Awake.

Precedence, highest first: command-line flags > environment variables
(``STAY_AWAKE_*``) > config file (TOML) > built-in defaults.
"""
from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from stay_awake.duration import parse_duration, parse_until

VALID_METHODS = ("power", "input", "both")

DEFAULT_INTERVAL_MIN = 3.0
DEFAULT_METHOD = "both"
DEFAULT_JITTER = 2

ENV_PREFIX = "STAY_AWAKE_"

# Friendly config keys recognised across every source.
_KEYS = ("interval", "method", "jitter", "duration", "until", "quiet", "verbose", "tray")

# Sentinel meaning "resolve the OS default config path"; ``None`` means "no file".
_USE_DEFAULT_PATH: Any = object()


@dataclass(frozen=True)
class Settings:
    """Fully resolved runtime settings."""

    interval_min: float = DEFAULT_INTERVAL_MIN
    method: str = DEFAULT_METHOD
    jitter: int = DEFAULT_JITTER
    duration_s: float | None = None
    until: datetime | None = None
    quiet: bool = False
    verbose: bool = False
    tray: bool = False


def config_path() -> Path:
    """Return the OS-appropriate config file path (which may not exist)."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "stay-awake" / "config.toml"


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _coerce(key: str, value: Any) -> tuple[str, Any]:
    """Map a friendly key and raw value to a ``(Settings field, typed value)`` pair."""
    if key == "interval":
        return "interval_min", float(value)
    if key == "method":
        method = str(value).strip().lower()
        if method not in VALID_METHODS:
            raise ValueError(
                f"invalid method {value!r}; choose from {', '.join(VALID_METHODS)}"
            )
        return "method", method
    if key == "jitter":
        return "jitter", int(value)
    if key == "duration":
        return "duration_s", parse_duration(str(value))
    if key == "until":
        return "until", parse_until(str(value))
    if key in ("quiet", "verbose", "tray"):
        return key, _as_bool(value)
    raise KeyError(f"unknown setting {key!r}")


def _collect(raw: Mapping[str, Any]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for key in _KEYS:
        if raw.get(key) is not None:
            field, typed = _coerce(key, raw[key])
            fields[field] = typed
    return fields


def _from_file(path: Path | None) -> dict[str, Any]:
    if path is None or not path.exists():
        return {}
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    return _collect(data)


def _from_env(environ: Mapping[str, str]) -> dict[str, Any]:
    raw = {key: environ[ENV_PREFIX + key.upper()]
           for key in _KEYS
           if ENV_PREFIX + key.upper() in environ}
    return _collect(raw)


def load_settings(
    cli: Mapping[str, Any],
    *,
    path: Path | None = _USE_DEFAULT_PATH,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Merge every configuration source into a single :class:`Settings`."""
    if path is _USE_DEFAULT_PATH:
        path = config_path()
    environ = os.environ if environ is None else environ

    merged: dict[str, Any] = {}
    merged.update(_from_file(path))
    merged.update(_from_env(environ))
    merged.update(_collect(cli))

    settings = Settings(**merged)
    if settings.interval_min <= 0:
        settings = replace(settings, interval_min=DEFAULT_INTERVAL_MIN)
    return settings


def effective_stop_time(settings: Settings) -> datetime | None:
    """Earliest wall-clock stop time from ``--duration``/``--until``, or ``None``.

    When both are given the sooner one wins, so callers can rely on a single
    authoritative stop time for both the run loop and any status message.
    """
    stops: list[datetime] = []
    if settings.duration_s is not None:
        stops.append(datetime.now() + timedelta(seconds=settings.duration_s))
    if settings.until is not None:
        stops.append(settings.until)
    return min(stops) if stops else None
