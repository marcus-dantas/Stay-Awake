"""Deprecated entry point kept for backward compatibility.

Prefer the installed console command ``stay-awake`` or ``python -m stay_awake``.
This shim lets the historical ``python src/awake.py`` invocation keep working.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Make the sibling ``stay_awake`` package importable when run as a loose script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from stay_awake.cli import main  # noqa: E402

raise SystemExit(main())
