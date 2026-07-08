"""Command-line interface for Stay-Awake."""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from importlib.util import find_spec
from typing import Any

from stay_awake import __version__
from stay_awake.config import (
    VALID_METHODS,
    Settings,
    effective_stop_time,
    load_settings,
)
from stay_awake.keeper import AwakeSession, KeeperStopped

log = logging.getLogger("stay_awake")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stay-awake",
        description="Keep your machine awake and your status active, on any OS.",
    )
    parser.add_argument(
        "minutes", nargs="?", type=float, default=None,
        help="Minutes between nudges (positional alias for --interval).",
    )
    parser.add_argument(
        "-i", "--interval", type=float, metavar="MIN", default=None,
        help="Minutes between input nudges (default: 3).",
    )
    parser.add_argument(
        "-m", "--method", choices=VALID_METHODS, default=None,
        help="How to stay awake: power (native), input (cursor nudge) or both (default).",
    )
    parser.add_argument(
        "-d", "--duration", metavar="DUR", default=None,
        help="Auto-stop after a duration, e.g. 45s, 90m, 2h, 1h30m.",
    )
    parser.add_argument(
        "--until", metavar="HH:MM", default=None,
        help="Auto-stop at a clock time, e.g. 17:00.",
    )
    parser.add_argument(
        "--jitter", type=int, metavar="PX", default=None,
        help="Cursor nudge distance in pixels (default: 2).",
    )
    parser.add_argument(
        "--tray", action="store_true", default=None,
        help="Run as a system-tray app (needs the [gui] extra).",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", default=None,
        help="Only log warnings and errors.",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", default=None,
        help="Log debug detail.",
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"stay-awake {__version__}",
    )
    return parser


def settings_from_args(argv: list[str]) -> Settings:
    parser = build_parser()
    args = parser.parse_args(argv)
    interval = args.interval if args.interval is not None else args.minutes
    cli_raw: dict[str, Any] = {
        "interval": interval,
        "method": args.method,
        "duration": args.duration,
        "until": args.until,
        "jitter": args.jitter,
        "quiet": args.quiet,
        "verbose": args.verbose,
        "tray": args.tray,
    }
    try:
        return load_settings(cli_raw)
    except ValueError as exc:
        # Turn bad values (from flags, env or config file) into a clean
        # usage error instead of an uncaught traceback.
        parser.error(str(exc))


def configure_logging(settings: Settings) -> None:
    level = logging.INFO
    if settings.quiet:
        level = logging.WARNING
    if settings.verbose:
        level = logging.DEBUG
    logging.basicConfig(level=level, format="%(message)s")
    # wakepy is chatty at INFO/DEBUG; keep its internals out of normal output.
    if not settings.verbose:
        logging.getLogger("wakepy").setLevel(logging.WARNING)


def run_console(settings: Settings) -> int:
    interval_s = settings.interval_min * 60
    stop_at = effective_stop_time(settings)
    deadline: float | None = None
    if stop_at is not None:
        deadline = time.monotonic() + max(0.0, (stop_at - datetime.now()).total_seconds())
    log.info(
        "Stay-Awake: method=%s, nudging every %g min%s. Press Ctrl+C to stop.",
        settings.method,
        settings.interval_min,
        f", until {stop_at:%H:%M}" if stop_at is not None else "",
    )
    reason = "time limit reached"
    try:
        with AwakeSession(settings.method, settings.jitter) as session:
            if settings.method == "power" and not session.power_active:
                # Nothing else keeps the machine awake — don't pretend to work.
                log.error("Could not keep the system awake; exiting.")
                return 1
            while True:
                if deadline is not None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    sleep_for = min(interval_s, remaining)
                else:
                    sleep_for = interval_s
                time.sleep(sleep_for)
                # A partial sleep means we reached the deadline: stop without nudging.
                if deadline is not None and time.monotonic() >= deadline:
                    break
                session.tick()
                log.info("nudge @ %s", datetime.now().strftime("%H:%M:%S"))
    except KeyboardInterrupt:
        reason = "interrupted"
    except KeeperStopped as exc:
        log.info("%s", exc)
        reason = "fail-safe"
    log.info("Stay-Awake stopped (%s).", reason)
    return 0


def _dependency_error(method: str) -> str | None:
    """Return an actionable message if a module the method needs isn't installed.

    Uses ``find_spec`` so it never imports the modules (importing pyautogui on a
    headless host would raise) — it only checks whether they are available.
    """
    have_wakepy = find_spec("wakepy") is not None
    have_pyautogui = find_spec("pyautogui") is not None

    missing: list[str] = []
    if method in ("power", "both") and not have_wakepy:
        missing.append("wakepy")
    if method in ("input", "both") and not have_pyautogui:
        missing.append("pyautogui")
    if not missing:
        return None

    hint = (
        "Install the tool and its dependencies with:  pip install -e .   "
        "(or  pipx install stay-awake)"
    )
    if method == "both" and have_pyautogui and not have_wakepy:
        hint += (
            "\nOr run with  -m input  to use just the cursor nudge "
            "(no native sleep-prevention)."
        )
    return f"Missing dependency: {', '.join(missing)}.\n{hint}"


def main(argv: list[str] | None = None) -> int:
    settings = settings_from_args(sys.argv[1:] if argv is None else argv)
    configure_logging(settings)

    problem = _dependency_error(settings.method)
    if problem is not None:
        log.error("%s", problem)
        return 1

    if settings.tray:
        from stay_awake import tray

        return tray.run(settings)
    return run_console(settings)
