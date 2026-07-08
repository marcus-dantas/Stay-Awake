"""Tests for the pure duration/until parsers."""
from __future__ import annotations

from datetime import datetime

import pytest

from stay_awake.duration import parse_duration, parse_until


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("45s", 45.0),
        ("90m", 5400.0),
        ("2h", 7200.0),
        ("1h30m", 5400.0),
        ("90", 5400.0),      # bare number == minutes
        ("1.5h", 5400.0),
        ("30M", 1800.0),     # case-insensitive
    ],
)
def test_parse_duration_ok(value: str, expected: float) -> None:
    assert parse_duration(value) == expected


@pytest.mark.parametrize("value", ["", "0", "-5m", "abc", "1h30", "m", "10x", "  "])
def test_parse_duration_bad(value: str) -> None:
    with pytest.raises(ValueError):
        parse_duration(value)


def test_parse_until_future_today() -> None:
    now = datetime(2026, 7, 8, 9, 0, 0)
    assert parse_until("17:00", now=now) == datetime(2026, 7, 8, 17, 0, 0)


def test_parse_until_rolls_to_tomorrow() -> None:
    now = datetime(2026, 7, 8, 18, 0, 0)
    assert parse_until("17:00", now=now) == datetime(2026, 7, 9, 17, 0, 0)


def test_parse_until_with_seconds() -> None:
    now = datetime(2026, 7, 8, 9, 0, 0)
    assert parse_until("17:30:15", now=now) == datetime(2026, 7, 8, 17, 30, 15)


@pytest.mark.parametrize("value", ["25:00", "12:99", "noon", "12", "1:2:3:4"])
def test_parse_until_bad(value: str) -> None:
    with pytest.raises(ValueError):
        parse_until(value)
