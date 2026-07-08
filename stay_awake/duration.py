"""Pure parsers for the ``--duration`` and ``--until`` command-line values."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from datetime import time as clock_time

_DURATION_TOKEN = re.compile(r"(\d+(?:\.\d+)?)([smh])")
_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600}


def parse_duration(value: str) -> float:
    """Parse a human duration into seconds.

    Accepts unit-suffixed tokens (``"45s"``, ``"90m"``, ``"2h"``) and
    combinations (``"1h30m"``). A bare number is treated as minutes
    (``"90"`` -> ``5400.0``).

    Raises ``ValueError`` on empty, non-positive or unrecognised input.
    """
    text = value.strip().lower()
    if not text:
        raise ValueError("duration is empty")

    # A bare number means minutes.
    try:
        minutes = float(text)
    except ValueError:
        pass
    else:
        if minutes <= 0:
            raise ValueError(f"duration must be positive: {value!r}")
        return minutes * 60

    total = 0.0
    consumed = 0
    for match in _DURATION_TOKEN.finditer(text):
        amount, unit = match.groups()
        total += float(amount) * _UNIT_SECONDS[unit]
        consumed += len(match.group(0))

    if consumed != len(text) or total <= 0:
        raise ValueError(
            f"invalid duration {value!r}; use forms like '45s', '90m', '2h' or '1h30m'"
        )
    return total


def parse_until(value: str, *, now: datetime | None = None) -> datetime:
    """Parse a clock time (``"17:00"`` or ``"17:00:30"``) into its next occurrence.

    If the time has already passed today, the same time tomorrow is returned.
    Raises ``ValueError`` on malformed input.
    """
    parts = value.strip().split(":")
    if len(parts) not in (2, 3):
        raise ValueError(f"invalid time {value!r}; use HH:MM or HH:MM:SS")
    try:
        numbers = [int(part) for part in parts]
    except ValueError as exc:
        raise ValueError(f"invalid time {value!r}; use HH:MM or HH:MM:SS") from exc

    hour, minute = numbers[0], numbers[1]
    second = numbers[2] if len(numbers) == 3 else 0
    try:
        target_clock = clock_time(hour, minute, second)
    except ValueError as exc:
        raise ValueError(f"invalid time {value!r}: {exc}") from exc

    current = now if now is not None else datetime.now()
    target = current.replace(
        hour=target_clock.hour,
        minute=target_clock.minute,
        second=target_clock.second,
        microsecond=0,
    )
    if target <= current:
        target += timedelta(days=1)
    return target
